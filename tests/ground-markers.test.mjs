import assert from "node:assert/strict";
import test from "node:test";
import { GroundMarkerPlugin } from "../web/game/plugins/groundmarkers/GroundMarkerPlugin.js";
import { InputManager } from "../web/game/InputManager.js";
import { checkInteractions } from "../web/render/render/interact/check.js";
import { GameState } from "../web/game/login/GameState.js";
import { ClientPluginManager } from "../web/game/plugins/ClientPluginManager.js";
import { ConfigManager } from "../web/runelite/client/config/ConfigManager.js";
import { sceneTileHeight } from "../web/game/scene/SceneGeometry.js";
import { sampleHeightAtExactPlane } from "../web/render/render/terrain/pick.js";
import { Scene } from "../web/rs/scene/Scene.js";
import { createMinimapGeometry } from "../web/game/scene/minimapProjection.js";
import { planWidgetOverlayRedraw, WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";
import { CORE_PLUGINS } from "../web/runelite/client/plugins/index.js";

function fixture() {
    const center = 3200.5;
    const client = {
        stateMachine: {getState: () => GameState.LOGGED_IN},
        renderer: {minimapView: {local: {x: 3200, z: 3200, level: 0}}},
        clientState: {baseX: 3152, baseY: 3152},
        sceneGeometry: {tileHeight: () => 0, worldToScreen: (x, h, y) => [x - 3100, y - 3100]},
        minimapGeometry: createMinimapGeometry({level: 0, x: center, z: center}, {zoom: 1, cos16: 65536, sin16: 0},
            {width: 100, height: 100}, 0, 0, {baseX: 3152, baseY: 3152}),
    };
    const config = new ConfigManager({post() {}});
    config.setConfiguration("groundMarker", "drawOnMinimap", true);
    const plugin = new GroundMarkerPlugin(client, config);
    const plugins = new ClientPluginManager();
    plugins.add(plugin);
    client.clientPlugins = plugins;
    return {client, config, plugin, plugins};
}

test("Ground Markers registers, saves Shift-right-click tiles and draws through both widget overlay layers", async () => {
    assert.ok(CORE_PLUGINS.includes(GroundMarkerPlugin));
    const {client, config, plugin, plugins} = fixture();
    await plugin.start();
    const rows = [{option: "Walk here", tile: {x: 3200, y: 3200, level: 0}}];
    const context = {surface: "world", shiftKey: true};
    assert.equal(plugins.transformMenuEntries(rows, {...context, ctrlKey: true}), rows);
    const menu = () => plugins.transformMenuEntries(rows, context);
    const canvas = new EventTarget();
    const sent = [];
    const socket = {readyState: WebSocket.OPEN, send: packet => sent.push(packet)};
    const inputManager = new InputManager(canvas, client, () => socket, () => true, () => false, () => {});
    let opened;
    const host = {inputManager, screenToRay: () => ({focalPx: 512}), computeTileAt: () => rows[0].tile,
        sceneRaycaster: {raycast: async () => []}, getPlayerRawPlane: () => 0,
        openWorldMenu: entries => {opened = entries;}};
    canvas.dispatchEvent(Object.assign(new Event("contextmenu", {cancelable: true}), {shiftKey: true}));
    await checkInteractions(host);
    assert.equal(opened[0].option, "Mark");
    opened[0].onClick({});
    assert.equal(sent.length, 0);
    assert.equal(menu()[0].option, "Unmark");
    assert.deepEqual(JSON.parse(config.getConfiguration("groundMarker", "region_12850")),
        [{regionId: 12850, regionX: 0, regionY: 0, z: 0, color: "#FFFFFF00"}]);

    const calls = [];
    const renderer = {clip() {}, drawPolyline: (points, width) => calls.push([points, width]), drawPolygon() {}};
    const overlay = new WidgetsOverlay({}, {}, renderer, {}, {}, client);
    const overlays = plugins.widgetOverlays();
    overlays[1].strokes = {renderer, add: (points, color) => calls.push([points, color]), flush() {}};
    const options = {clip: {}, clampOverlayRect: rect => rect};
    overlay.drawWidgetOverlays(overlays, "below", options);
    overlay.drawWidgetOverlays(overlays, "above", options);
    assert.deepEqual(calls, [
        [[[100, 100], [101, 100], [101, 101], [100, 101]], 2],
        [[[48, 52], [48, 48], [52, 48], [52, 52]], 0xffffff00],
    ]);
    const orb = {uid: (160 << 16) | 55};
    assert.deepEqual(plugins.transformMenuEntries([], {surface: "widget", widget: orb}).map(row => row.option),
        ["Export", "Import", "Clear"]);

    menu()[0].onClick();
    assert.equal(plugin.points.length, 0);
    await plugin.stop();
    assert.deepEqual(plugins.widgetOverlays(), []);
});

test("instance marking persists the rotated source tile and reloads its copies", async () => {
    const {client, plugin} = fixture();
    const template = (400 << 14) | (400 << 3) | (1 << 1);
    client.clientState = {baseX: 5000, baseY: 5000, inInstance: true, instanceTemplateChunks: [[[template, template]]]};
    client.renderer.minimapView.local = {x: 5000, z: 5000, level: 0};
    await plugin.start();
    plugin.transformMenuEntries([{option: "Walk here", tile: {x: 5000, y: 5000, level: 0}}],
        {surface: "world", shiftKey: true})[0].onClick();
    assert.deepEqual(plugin.getPoints(12850), [{regionId: 12850, regionX: 7, regionY: 0, z: 0, color: 0xffffff00}]);
    assert.deepEqual(plugin.points.map(point => point.worldPoint), [
        {x: 5000, y: 5000, plane: 0}, {x: 5000, y: 5008, plane: 0},
    ]);
});

test("overlay damage includes previous and new coverage and changes without coverage repaint the HUD", () => {
    const previous = {x: 2, y: 3, w: 4, h: 5};
    const next = {x: 7, y: 8, w: 9, h: 10};
    const overlay = {signature: () => "new", coverage: () => [next]};
    const signatures = new WeakMap([[overlay, "old"]]);
    const rects = new WeakMap([[overlay, [previous]]]);
    const plan = planWidgetOverlayRedraw([overlay], [overlay], signatures, rects, rect => rect);
    assert.deepEqual(plan, {setChanged: false, needsFullRedraw: false, dirtyRects: [previous, next]});
    const unbounded = {signature: () => "changed"};
    assert.equal(planWidgetOverlayRedraw([unbounded], [overlay], signatures, rects, rect => rect).needsFullRedraw, true);
    assert.equal(planWidgetOverlayRedraw([], [overlay], signatures, rects, rect => rect).setChanged, true);
});


test("bridge markers keep the player plane in storage and use the bridge height at every corner", async () => {
    const {client, plugin} = fixture();
    const sampled = [];
    const heightSources = {
        getHeightSamplePlaneForTile: (x, y, plane) => x === 3200 && y === 3200 ? plane + 1 : plane,
        getTileHeightAtPlane(x, y, plane) {
            sampled.push([x, y, plane]);
            return plane * 2;
        },
    };
    client.sceneGeometry.tileHeight = (...args) => sceneTileHeight(heightSources, ...args);
    await plugin.start();
    plugin.transformMenuEntries([{option: "Walk here", tile: {x: 3200, y: 3200, plane: 1}}],
        {surface: "world", shiftKey: true})[0].onClick();
    assert.equal(plugin.getPoints(12850)[0].z, 0);

    const [overlay] = plugin.widgetOverlays();
    overlay.draw({renderer: {drawPolyline() {}, drawPolygon() {}}});
    assert.deepEqual(sampled, [[3200, 3200, 1], [3201, 3200, 1], [3201, 3201, 1], [3200, 3201, 1]]);
});

test("exact-plane sampling keeps native bilinear heights between bridge corners", () => {
    const border = Scene.MAP_SQUARE_BORDER_SIZE;
    const size = Scene.MAP_SQUARE_SIZE + border * 2;
    const data = new Int16Array(size * size * 4);
    const corner = (size + border) * size + border;
    data[corner] = 16;
    data[corner + 1] = 32;
    data[corner + size] = 48;
    data[corner + size + 1] = 64;
    const square = {heightMapTextureData: data, getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200};
    assert.equal(sampleHeightAtExactPlane(square, 3200.5, 3200.5, 1), 2.5);
    assert.equal(sampleHeightAtExactPlane(square, 3201, 3201, 1), 4);
    assert.equal(sampleHeightAtExactPlane(square, 3201, 3201, 0), 0);
});

test("minimap projects each deck corner on its own plane and drops replaced templates and off-scene roots", async () => {
    const {client, plugin} = fixture();
    const template = (400 << 14) | (400 << 3) | (1 << 1);
    const view = {id: 7, baseX: 6400, baseY: 32, sizeX: 8, sizeY: 8, level: 1,
        mapRegions: [12850], templateChunks: [[], [[template]]]};
    client.worldViewManager = {getWorldView: () => view};
    await plugin.start();
    plugin.transformMenuEntries([{option: "Walk here", tile: {x: 6400, y: 32, worldViewId: 7}}],
        {surface: "world", shiftKey: true})[0].onClick();
    assert.equal(plugin.getPoints(12850)[0].regionX, 7);
    const calls = [], renderer = {};
    const overlay = plugin.widgetOverlays()[1];
    overlay.strokes = {renderer, add: points => calls.push(points), flush() {}};
    const deck = {view, level: 1, project: (x, y) => ({x: 3200 + y - 32, z: 3201 - (x - 6400)})};
    const decks = new Map([[7, deck]]);
    client.minimapGeometry = createMinimapGeometry({level: 0, x: 3200.5, z: 3200.5, decks},
        {zoom: 0.5, cos16: 65536, sin16: 0}, {width: 152, height: 152}, 0, 0, {baseX: 3103, baseY: 3152});
    overlay.draw({renderer});
    assert.deepEqual(calls, [[[75, 75], [77, 75], [77, 77], [75, 77]]]);
    deck.hidden = true;
    overlay.draw({renderer});
    assert.equal(calls.length, 1);
    assert.equal(plugin.getPoints(12850).length, 1);
    deck.hidden = false;
    overlay.draw({renderer});
    assert.equal(calls.length, 2);
    assert.deepEqual(calls[1], calls[0]);
    deck.level = 0;
    overlay.draw({renderer});
    deck.level = 1;
    deck.view = {...view, templateChunks: [[], [[-1]]]};
    overlay.draw({renderer});
    decks.clear();
    overlay.draw({renderer});
    assert.equal(calls.length, 2);
    await plugin.stop();
});

test("minimap marker requires all corners strictly inside the zoom-adjusted radius", async () => {
    const {client, plugin} = fixture();
    await plugin.start();
    const overlay = plugin.widgetOverlays()[1];
    const calls = [], renderer = {};
    overlay.strokes = {renderer, add: points => calls.push(points), flush() {}};
    for (const zoom of [2, 4, 8]) {
        const r = 80 / zoom;
        client.minimapGeometry = createMinimapGeometry({level: 0, x: 3200, z: 3200},
            {zoom: zoom / 4, cos16: 65536, sin16: 0}, {width: 152, height: 152}, 0, 0, client.clientState);
        plugin.points = [1, 2].map(n => ({worldPoint: {x: 3200 + r - n, y: 3200, plane: 0}}));
        overlay.draw({renderer});
        assert.equal(calls.length, 1);
        assert.equal(calls.pop()[0][0], 156 - 2 * zoom);
    }
    await plugin.stop();
});
