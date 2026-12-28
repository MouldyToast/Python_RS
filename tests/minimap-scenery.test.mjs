import assert from "node:assert/strict";
import test from "node:test";
import { MinimapScenery } from "../web/widgets/gl/MinimapScenery.js";
import { MinimapImageRenderer } from "../web/rs/map/MinimapImageRenderer.js";
import { loadInstanceMinimapData, loadMinimapData } from "../web/render/loader/SdMapDataLoader.js";
import { instanceHost, instanceProduct } from "./fixtures/instance.mjs";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { clearInstance, loadInstanceScene } from "../web/render/render/instance.js";
import { Scene } from "../web/rs/scene/Scene.js";
import { SceneBuilder } from "../web/rs/scene/SceneBuilder.js";

const mask = {width: 152, height: 152};
const frame = (width, height, frameWidth, frameHeight, x, y) => ({
    width, height, frameWidth, frameHeight, x, y,
    pixels: new Uint8Array(frameWidth * frameHeight * 4).fill(255),
});
const atlas = [frame(8, 8, 8, 8, 0, 0), frame(9, 8, 7, 5, 1, 2)];
const opaque = surface => surface.pixels.subarray(0, surface.side ** 2).filter(Boolean).length;

test("neighbour copies survive a missing square but cannot resurrect a removed tree", () => {
    const surface = new MinimapScenery();
    const view = {x: 64, z: 64, level: 0};
    const west = {x: 0, z: 0, size: 64, data: Int16Array.of(0, 64, 63, 1, 1, 1)};
    const east = {x: 64, z: 0, size: 64, data: Int16Array.of(0, 0, 63, 1, 1, 1)};
    surface.prepare([west], atlas, view, mask, 2);
    assert.equal(opaque(surface), 16);
    const previous = surface.pixels.slice();
    surface.prepare([east, west], atlas, view, mask, 2);
    assert.deepEqual(surface.pixels, previous);
    assert.equal(surface.rows.get(63).length, 1);
    const removed = {...east, data: new Int16Array()};
    surface.prepare([west, removed], atlas, view, mask, 2);
    assert.equal(opaque(surface), 0);
    surface.prepare([west, {...east, data: Int16Array.of(1, 0, 63, 1, 1, 1)}], atlas, view, mask, 4);
    assert.equal(opaque(surface), 35);
    assert.equal(surface.pixels[84 * 168 + 84], 0);
    assert.ok(surface.pixels[85 * 168 + 84], "trim and odd vertical centring");
    surface.prepare([west, east], atlas, view, mask, 2);
    assert.deepEqual(surface.pixels, previous);
});

test("projected edges control reuse, including negative origins and fractional steps", () => {
    const surface = new MinimapScenery();
    const maps = [{x: 0, z: 0, size: 64, data: Int16Array.of(0, 0, 0, 1, 1, 1)}];
    const view = {x: 0, z: 0, level: 0};
    const prepare = (x, zoom = 2) => surface.prepare(maps, atlas, {...view, x}, mask, zoom);
    assert.ok(prepare(0));
    const pixels = surface.pixels;
    assert.equal(surface.x0, -42);
    assert.equal(opaque(surface), 16);
    assert.equal(prepare(63 / 128), false);
    assert.ok(prepare(0.5));
    assert.ok(prepare(0.5, 2.25));
    assert.equal(surface.pixels, pixels);
    assert.ok(surface.prepare(maps, atlas, {...view, level: 1}, mask, 2.25));
    assert.ok(surface.prepare(maps, atlas, view, {width: 128, height: 130}, 2.25));
    assert.equal(surface.side, 146);
    assert.ok(prepare(42));
    assert.equal(opaque(surface), 12, "oversized frame clips at the left edge");
});

function stateFor(locTypeLoader) {
    return {sceneBuilder: {locTypeLoader}, mapElementTypeLoader: {async init() {}},
        minimapImageRenderer: new MinimapImageRenderer(locTypeLoader)};
}

test("tracked morphs, hidden slots, all four planes and live edits use no terrain raster", async () => {
    const types = [{transforms: [1, 2, -1], transform: vars => types[vars.getVarp(7)]},
        {mapSceneId: 6, sizeX: 1, sizeY: 2}, {mapSceneId: 9, sizeX: 2, sizeY: 1}];
    const state = stateFor({async init() {}, load: id => types[id]});
    const scene = {size: 4, planes: Array.from({length: 4}, () => ({
        locPlacements: [[0, 1, 1, 10, 1], [1, 1, 1, 10, 0], [1, 2, 2, 10, 0], [1, 1, 2, 4, 0]],
        renderFlags: {10: 16},
    }))};
    for (const [value, expected] of [[1, [6, 1, 1, 1, 2, 1]], [2, [9, 1, 1, 2, 1, 1]], [3, []]]) {
        const result = await loadMinimapData(state, {scene, reuseMinimapTerrain: true,
            minimapVars: {varps: {7: value}}}, true);
        assert.deepEqual(result.reads, [[1, 7, value]]);
        assert.equal(result.minimapTerrain, undefined);
        assert.equal(result.minimapLayers.length, 4);
        for (const layer of result.minimapLayers) assert.deepEqual([...layer.sprites], expected);
    }
});

test("rotated and repeated instance chunks use destination tiles and unrotated map-scene dimensions", async () => {
    const loader = {async init() {}, load: () => ({sizeX: 2, sizeY: 3, mapSceneId: 25})};
    const builder = new SceneBuilder(null, loader), scene = new Scene(4, 104, 104);
    scene.tileRenderFlags[1][19][19] = 2;
    const data = Uint8Array.of(255, 255, 2, 160, 132, 41, 0, 0);
    for (const [x, rot] of [[16, 1], [80, 1], [8, 3]]) {
        await builder.decodeInstanceLocs(scene, data, 1, x, 16, 2, 0, 0, rot);
    }
    const result = await loadInstanceMinimapData(stateFor(loader), scene,
        {instance: {regionX: 403, regionY: 403}, locUpdate: "loc"});
    assert.deepEqual([result.x, result.z, result.size], [3176, 3176, 104]);
    assert.deepEqual([...result.minimapLayers[0].sprites], [25, 19, 19, 2, 3, 1]);
    assert.deepEqual([...result.minimapLayers[1].sprites], [25, 11, 18, 2, 3, 1, 25, 83, 19, 2, 3, 1]);
});

test("repeated instance walls follow all four template turns and bridge links", async () => {
    const loader = {async init() {}, load: () => ({sizeX: 1, sizeY: 1, isInteractive: 1, mapSceneId: -1})};
    const builder = new SceneBuilder(null, loader), scene = new Scene(4, 104, 104);
    // One shape-2 wall facing north at (2, 3) on template plane 2.
    const data = Uint8Array.of(255, 255, 2, 160, 132, 9, 0, 0);
    for (let turn = 0; turn < 4; turn++) {
        await builder.decodeInstanceLocs(scene, data, 1, 8 + turn * 24, 16, 2, 0, 0, turn);
    }
    scene.tileRenderFlags[1][61][20] = 2;
    const {minimapLayers} = await loadInstanceMinimapData(stateFor(loader), scene,
        {instance: {regionX: 403, regionY: 403}, locUpdate: "door"});
    assert.deepEqual([...minimapLayers[0].walls], [61, 20, 2, 7]);
    assert.deepEqual([...minimapLayers[1].walls], [10, 19, 2, 5, 35, 21, 2, 6, 84, 18, 2, 4]);
    assert.equal(minimapLayers[2].walls.length + minimapLayers[3].walls.length, 0);
});

test("the combined instance keeps its floor for a scenery rebuild and replaces it on a template change", async () => {
    const client = new OsrsClient();
    const renderer = client.worldRenderer = Object.assign(Object.create(WebGLOsrsRenderer.prototype), {
        osrsClient: client, minimapIcons: new Map(), minimapRequests: new WeakMap(),
    });
    client.rehomeNpcs = () => {};
    const reuse = [];
    const host = renderer.instanceHost = instanceHost(async (_, input) => {
        reuse.push(input.reuseMinimapTerrain);
        const minimapMap = {x: 3176, z: 3176, size: 104, source: {planes: []},
            minimapLayers: [{walls: new Uint8Array(), sprites: Int16Array.of(reuse.length, 5, 5, 1, 1, 1)}]};
        if (!input.reuseMinimapTerrain) {
            minimapMap.minimapTerrain = [new Uint32Array(21632)];
            minimapMap.minimapPalette = [client.brightness];
        }
        return {...instanceProduct(), minimapMap};
    }, renderer);
    host.osrsClient = client;
    const template = [];
    await loadInstanceScene(host, template, 403, 403);
    const floor = client.getMinimapFloor(49, 49);
    const previous = host.instanceTerrain.minimapMap;
    renderer.minimapRequests.set(previous, new Map());
    await loadInstanceScene(host, template, 403, 403);
    assert.equal(renderer.minimapRequests.has(previous), false);
    assert.equal(client.getMinimapFloor(49, 49), floor);
    assert.equal(floor.layer.sprites[0], 2);
    await loadInstanceScene(host, [], 403, 403);
    assert.deepEqual(reuse, [false, true, false]);
    assert.notEqual(client.getMinimapFloor(49, 49), floor);
    assert.equal([...client.minimapFloors.values()].includes(floor), false);
    clearInstance(host);
    assert.equal(client.minimapFloors.size, 0);
});
