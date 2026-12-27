// Adapted from TSPS map-areas and tsps-client-plugins gpu-plugin tests.
import assert from "node:assert/strict";
import test from "node:test";
import { ClientPluginManager } from "../web/game/plugins/ClientPluginManager.js";
import { GpuConfig, GpuPlugin } from "../web/game/plugins/gpu/GpuPlugin.js";
import { RuneLite } from "../web/runelite/client/RuneLite.js";
import { mapAreaAt, mapSquareInArea, squareVisibility, visibleMapArea } from "../web/render/MapAreas.js";
import rawAreas from "../web/render/mapAreas.json" with {type: "json"};
import { sceneryRangeInArea } from "../web/render/SceneryVisibility.js";
import { drawTerrain, filterSceneryRanges, addLocAlphaDraws } from "../web/render/render/draw2.js";
import { GroundItemMeshes } from "../web/render/render/draw3.js";
import { pickSceneTerrain } from "../web/render/render/terrain/pick.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { parseMapAreas } from "../web/scripts/runelite/import-map-areas.mjs";

const cellar = mapAreaAt(3209, 9616), hideout = mapAreaAt(3165, 9630);
const squareAt = (x, z) => Object.assign(Object.create(WebGLMapSquare.prototype), {x, z});
const altar = squareAt(39 * 64, 75 * 64);
const body = mapAreaAt(altar.x + 20, altar.z + 20);

test("cellar, hideout and overworld use the player's 8×8 chunk", () => {
    assert.ok(cellar > 0 && hideout > 0 && cellar !== hideout);
    assert.equal(mapAreaAt(3199.9, 9620), hideout);
    assert.equal(mapAreaAt(3200, 9620), cellar);
    assert.equal(mapAreaAt(3222, 3218), 0);
    for (let x = 1024; x < 4096; x += 8) {
        for (let y = 2496; y < 4160; y += 8) assert.equal(mapAreaAt(x, y), 0);
    }
    assert.equal(mapSquareInArea(0, 3200, 3200), 1);
    assert.equal(mapSquareInArea(cellar, 3200, 3200), -1);
    assert.equal(mapSquareInArea(cellar, 3200, 9600), 1);
    assert.equal(mapSquareInArea(cellar, 3136, 9600), -1);
    assert.equal(squareVisibility(altar, body), 0);
});

test("all listed squares agree with the ordered rectangles, including unclaimed chunks", () => {
    const ids = new Set();
    for (const [left, bottom, right, top] of rawAreas.flat()) {
        for (let x = left >> 3; x <= right >> 3; x++) {
            for (let y = bottom >> 3; y <= top >> 3; y++) ids.add(x * 256 + y);
        }
    }
    let mixed = 0;
    for (const id of ids) {
        const baseX = (id >> 8) * 64, baseY = (id & 255) * 64;
        const present = new Set();
        for (let x = baseX; x < baseX + 64; x += 8) {
            for (let y = baseY; y < baseY + 64; y += 8) {
                const area = 1 + rawAreas.findIndex(rects => rects.some(([l, b, r, t]) =>
                    l <= x / 8 && x / 8 <= r && b <= y / 8 && y / 8 <= t));
                assert.equal(mapAreaAt(x + 7.99, y + 7.99), area);
                present.add(area);
            }
        }
        if (present.size > 1) mixed++;
        for (let area = 0; area <= rawAreas.length; area++) {
            const expected = present.has(area) ? (present.size === 1 ? 1 : 0) : -1;
            assert.equal(mapSquareInArea(area, baseX, baseY), expected);
        }
    }
    assert.deepEqual([rawAreas.length, rawAreas.flat().length, ids.size, mixed], [99, 112, 148, 9]);
});

test("offline importer handles absolute and relative rectangles and rejects malformed input", () => {
    assert.deepEqual(parseMapAreas("n r 2 3 // square\r\nn m 4 5 c 0 1 C 2 3 5 6 R 1 2 2 3"),
        [[[16,24,23,31]], [[32,41,32,41], [34,43,37,46], [8,16,23,31]]]);
    for (const bad of ["c 0 0", "n C 1 2 0 0", "n m 42", "n ?"]) assert.throws(() => parseMapAreas(bad));
});

test("live GPU setting defaults on, rereads disabled edits and never clears the scene", async () => {
    let redraws = 0;
    const clientPlugins = new ClientPluginManager();
    const client = {clientPlugins, clientState: {}, stateMachine: {subscribe() {}, getState: () => 0}, worldRenderer: {
        scheduleInteractionFrame() { redraws++; }, clearMaps() { assert.fail("geometry invalidated"); },
    }};
    const rl = new RuneLite(client, true);
    rl.load();
    const {pluginManager, configManager} = rl;
    const host = {osrsClient: client, playerPosUni: [3204, 9620]};
    assert.equal(GpuConfig.items.hideUnrelatedMaps.default, true);
    assert.equal(clientPlugins.gpuSettings(), undefined);
    assert.equal(visibleMapArea(host), cellar);
    await pluginManager.setPluginEnabled(GpuPlugin, true);
    assert.equal(clientPlugins.gpuSettings().hideUnrelatedMaps, true);
    for (const value of [false, true, false]) {
        configManager.setConfigValue(GpuConfig, "hideUnrelatedMaps", value);
        assert.equal(visibleMapArea(host), value ? cellar : undefined);
    }
    await pluginManager.setPluginEnabled(GpuPlugin, false);
    assert.equal(clientPlugins.gpuSettings(), undefined);
    assert.equal(visibleMapArea(host), cellar);
    configManager.setConfigValue(GpuConfig, "hideUnrelatedMaps", true);
    await pluginManager.setPluginEnabled(GpuPlugin, true);
    assert.equal(visibleMapArea(host), cellar);
    assert.ok(redraws >= 6);
    await pluginManager.setPluginEnabled(GpuPlugin, false);
});

test("an attached raycaster follows a crossing, instance entry/exit and render exceptions without reload", () => {
    const clientPlugins = new ClientPluginManager();
    const client = {clientPlugins, setWorldMenuEntries() {}};
    const renderer = Object.assign(Object.create(WebGLOsrsRenderer.prototype), {
        osrsClient: client, playerPosUni: new Float32Array(2),
    });
    renderer.setMapManager({});
    const picker = renderer.sceneRaycaster;
    const area = () => picker.mapAreaProvider();
    renderer.playerPosUni.set([3199.9, 9620]);
    assert.equal(area(), hideout);
    renderer.playerPosUni[0] = 3200;
    assert.equal(area(), cellar);
    renderer.instanceHost = {instance: {}};
    assert.equal(area(), undefined);
    renderer.instanceHost.instance = undefined;
    client.editorRenderDistance = 0;
    assert.equal(area(), undefined);
    delete client.editorRenderDistance;
    clientPlugins.add({gpuSettings: () => ({})});
    assert.equal(area(), cellar);
    clientPlugins.add({hdEnabled: () => true});
    assert.equal(area(), undefined);
    assert.equal(renderer.sceneRaycaster, picker);
    renderer.setMapManager(undefined);
    assert.equal(renderer.sceneRaycaster, undefined);
});

test("split terrain, opaque and alpha commands keep LOD, coalescing, roof and contained-batch rules", () => {
    const map = squareAt(altar.x, altar.z);
    const point = {x: map.x + 20, y: map.z + 20};
    const ranges = [16, 0, 24, 32].map((z, i) => ({
        chunk: [16, z], offset: 24 * i, elements: 6, center: [0, 0, 0], native: i,
    }));
    map.drawRanges = ranges;
    const gl = {drawElements: (_, count, type, offset) => calls.push([offset, count])};
    const calls = [];
    drawTerrain(gl, map, point, 90, () => true, 88, 3, undefined, body);
    assert.deepEqual(calls, [[0, 6], [48, 12]]);
    const tiers = {full: ranges, lod: ranges.map(r => ({...r, native: r.native + 10})), ungrouped: []};
    const geometry = {sceneryDrawRanges: tiers, sceneryDrawRangesAlpha: tiers};
    const culling = {map, point, lodDistance: 8, area: body};
    const contained = () => 1;
    const visible = () => assert.fail("contained batches already passed frustum culling");
    assert.deepEqual(filterSceneryRanges(geometry, visible, contained, culling), [0, 2, 13]);
    const alpha = [];
    addLocAlphaDraws(geometry, new Float32Array(16), 0, 0, alpha, visible, contained, culling);
    assert.deepEqual(alpha.map(d => d.nativeCommand), [13, 0, 2]);
    assert.deepEqual(filterSceneryRanges(geometry, visible, contained, {...culling, area: 0}), [11]);
    assert.deepEqual(filterSceneryRanges(geometry, visible, contained, {...culling, area: undefined}), [0, 2, 11, 13]);
    ranges[2].planeCullLevel = 2;
    assert.deepEqual(filterSceneryRanges(geometry, visible, contained, {...culling, roofPlaneLimit: 1}), [0, 13]);
    const bounds = {min: [-16, 0, -32], max: [-12, 1, -28]};
    assert.equal(sceneryRangeInArea({bounds}, map, body), false);
    assert.equal(sceneryRangeInArea({bounds, chunk: [16, 16]}, map, body), true);
    assert.equal(sceneryRangeInArea({}, map, body), true);
});

test("switching areas keeps item meshes resident and shows both passes of eligible stacks only", () => {
    const meshes = new GroundItemMeshes({worker: {queueLoad() { assert.fail("unexpected worker job"); }}});
    const mesh = {opaqueEnd: 27, count: 54};
    meshes.models.set("995:1", {mesh});
    const stacks = [2, 16].map(y => ({itemId: 995, quantity: 1, tile: {x: altar.x + 8, y: altar.z + y, level: 0}}));
    meshes.updateGroundItemMeshes(stacks, new Map());
    const seen = [];
    const draw = (model, stack) => {
        assert.equal(model, mesh);
        seen.push(stack.tile.y - altar.z);
    };
    meshes.rebuildGroundItemsForMap(altar, 0);
    assert.deepEqual(seen, []);
    meshes.rebuildGroundItemsForMap(altar, 0, draw, body);
    meshes.rebuildGroundItemsForMap(altar, 0, draw, 0);
    meshes.rebuildGroundItemsForMap(altar, 0, draw);
    assert.deepEqual(seen, [16, 2, 2, 16]);
    const deck = Object.assign(squareAt(3136, 9600), {worldViewId: 0});
    assert.equal(squareVisibility(deck, cellar), 1);
    meshes.updateGroundItemMeshes([{...stacks[0], worldViewId: 0, tile: {x: 3197, y: 9620, level: 1}}], new Map());
    meshes.rebuildGroundItemsForMap(deck, 0, draw);
    assert.equal(seen.at(-1), 9620 - altar.z);
});

test("hidden terrain cannot win a click or roof hover in either picker, even before a visible tile", () => {
    const map = squareAt(altar.x, altar.z);
    const host = {mapManager: {visibleMaps: [map], visibleMapCount: 1}, sceneRaycaster: {}};
    const ray = {eye: [map.x + 16.2, 2.2, map.z + 5], direction: [0, -1, 1], near: 0, far: 10};
    const triangles = [[7, 0], [8, -1]].flatMap(([z,h]) => [-16,h,z-32, -15,h,z-32, -16,h,z-31]);
    map.floor = Float32Array.from(triangles.flatMap((v,i) => i % 3 === 2 ? [v,0,0,0,0,0,0] : [v]));
    map.drawRanges = [{offset: 0, elements: 6}];
    for (const indexed of [false, true]) {
        if (indexed) {
            map.terrainPickVertices = Float32Array.from(triangles);
            map.terrainPickPlanes = new Uint8Array(2);
            map.terrainPickTileOffsets = Uint32Array.from({length: 4097}, (_, i) =>
                Number(i > 7 * 64 + 16) + Number(i > 8 * 64 + 16));
        }
        for (const area of [undefined, 0, body, cellar]) {
            host.sceneRaycaster.mapAreaProvider = () => area;
            for (const uncut of [false, true]) {
                assert.equal(pickSceneTerrain(host, ray, uncut)?.tileY,
                    area === cellar ? undefined : map.z + (area === body ? 8 : 7));
            }
        }
    }
});
