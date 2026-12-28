import assert from "node:assert/strict";
import test from "node:test";
import { MapManager } from "../web/game/MapManager.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { clearInstance, loadInstanceScene, scheduleInstanceLocUpdate } from "../web/render/render/instance.js";
import { publishMinimapView } from "../web/render/render/minimap.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function world() {
    const client = {clientState: {}, setWorldMenuEntries() {},
        groundItems: {getAllStacks: () => []}, getMinimapImageUrl: () => "floor"};
    client.renderer = Object.assign(Object.create(WebGLOsrsRenderer.prototype), {osrsClient: client, minimapIcons: new Map()});
    return client.renderer;
}

test("static icons stay over the same terrain pixel through movement, turns and square crossings", () => {
    const host = world(), client = host.osrsClient;
    const calls = [];
    const renderer = {clip() {}, setMask() {}, drawQuad(...args) { calls.push(args); }};
    const minimapRenderer = new MinimapRenderer(renderer);
    const textures = {
        getWidgetSpriteMaskById: () => ({width: 128, height: 128, contains: () => true}),
        getTextureFromUrl: url => url,
        peekSpriteById: id => ({texture: id, width: 15, height: 15}),
    };
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
    const square = {x: 3200, z: 3200};
    const squares = new Map([["50,50", square]]);
    host.registerMinimapData(square, {minimapIcons: [[], [{localX: 63, localY: 25, spriteId: 77}]]});
    const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, a + " != " + b);
    for (const zoom of [2, 3.25, 4, 8]) for (const angle of [0, 0.41, Math.PI / 2]) {
        client.minimapZoom = zoom;
        for (let step = 0; step <= 128; step++) {
            calls.length = 0;
            publishMinimapView(host, squares, {x: 3263 + step / 128, z: 3225 + step / 256},
                1, angle, new Map(), {actors: new Map()}, 0, undefined, {hidden: true});
            renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 128, height: 128},
                {client, manager, textures, minimapRenderer, hitRects: [], clip: {x0: 0, y0: 0, x1: 128, y1: 128}});
            const [[floor, left, top, size], [id, x, y, w, h, , , rotation]] = calls;
            assert.deepEqual([floor, id, w, h, rotation], ["floor", 77, 15, 15, 0]);
            // Measure from the actual rotated square, independently of the player's position.
            const dx = (63.5 - 32) * zoom, dy = (32 - 25.5) * zoom;
            close(x + w / 2, left + size / 2 + dx * Math.cos(angle) - dy * Math.sin(angle));
            close(y + h / 2, top + size / 2 + dx * Math.sin(angle) + dy * Math.cos(angle));
            assert.deepEqual(minimapRenderer.clickGeometry.tileAt(x + w / 2, y + h / 2), {x: 3263, y: 3225});
        }
    }
});

test("an omitted floor survives a partial update, an empty one clears and eviction releases the rest", () => {
    const host = world(), manager = new MapManager(null, {releaseMesh() {}});
    const square = {x: 3200, z: 3200, bytes: 0};
    host.setMapManager(manager);
    manager.addMap("50,50", square);
    host.registerMinimapData(square, {minimapIcons: [[1], [2], [3], [4]]});
    host.registerMinimapData(square, {minimapIcons: [[], [5]]});
    assert.equal(host.getMinimapIcons(50, 50), undefined);
    assert.deepEqual(host.getMinimapIcons(50, 50, 1), [5]);
    assert.deepEqual(host.getMinimapIcons(50, 50, 2), [3]);
    manager.removeSquare("50,50", "expiry");
    assert.equal(host.minimapIcons.size, 0);
});

test("instance refresh publishes only combined coordinates and leaving clears them", async () => {
    const renderer = world();
    renderer.minimapRequests = new WeakMap();
    const map = {x: 3176, z: 3176, size: 104, source: {planes: [{colors: [42]}]}, minimapIcons: [[{localX: 25, localY: 26, spriteId: 10}]]};
    const square = {x: 3200, z: 3200, locTracks: [], delete() {}};
    const key = "50,50";
    const host = renderer.instanceHost = {
        renderer, scheduleDraw() {},
        workerPool: {async queueLoad(_, input) {
            const squares = new Map([[key, {hasTemplate: true, planes: []}]]);
            return {squares, minimapMap: input.locUpdate ? {
                source: {planes: [{locPlacements: [[1535, 25, 26, 0, 3]]}]},
                minimapIcons: [[{localX: 25, localY: 26, spriteId: 12}]],
            } : map};
        }},
        installSquare(key, source, current, signal, instance) { instance.meshes.set(key, square); },
        reloadLocGeometry() {},
    };
    await loadInstanceScene(host, [], 403, 403);
    assert.deepEqual(renderer.getMinimapIcons(49, 49), map.minimapIcons[0]);
    await scheduleInstanceLocUpdate(host, new Map([[key, {group: "loc"}]]));
    assert.deepEqual(renderer.getMinimapIcons(49, 49), [{localX: 25, localY: 26, spriteId: 12}]);
    assert.equal(renderer.getMinimapIcons(50, 50), undefined);
    assert.deepEqual(map.source.planes[0], {colors: [42], locPlacements: [[1535, 25, 26, 0, 3]]});
    clearInstance(host);
    assert.equal(renderer.minimapIcons.size, 0);
});
