import assert from "node:assert/strict";
import { test } from "node:test";
import { SceneRaycaster } from "../web/game/scene/SceneRaycaster.js";
import { cameraView } from "../web/camera.js";
import { screenToRay } from "../web/render/render/interact/menu2.js";
import { MapManager } from "../web/game/MapManager.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { SceneBuffer } from "../web/render/buffer/SceneBuffer.js";
import { buildTileLocData, HEIGHT_MAP_SIZE } from "../web/render/loader/SdMapDataLoader.js";

function pickerFor(data, scene) {
    const square = Object.assign(Object.create(WebGLMapSquare.prototype), {
        locIdsAtLocalBuffer: [], locTypeRotsAtLocalBuffer: [],
    }, buildTileLocData(scene), data);
    const mapManager = new MapManager(undefined, {});
    mapManager.visibleMaps.push(square);
    mapManager.visibleMapCount = 1;
    return new SceneRaycaster(mapManager);
}

const options = {basePlane: 0, focalPx: 512};

function sourceScene(levelZeroLocs, ...upperPlanes) {
    return {
        types: {},
        planes: [{locations: levelZeroLocs}, ...Array.from({length: 3}, (_, i) =>
            ({locations: [], ...upperPlanes[i]}))],
    };
}

test("screenToRay projects into world space without moving the renderer camera", () => {
    const view = cameraView({yaw: 0, pitch: 0, distance: 25}, [1, 2, 3], 2);
    const host = {
        canvas: {getBoundingClientRect: () => ({left: 10, top: 20, width: 200, height: 100})},
        interactionView: {view, baseX: 6400, baseZ: 64},
    };
    const [x, y, z] = view.ray(0, 0).eye;
    const expected = [x + 6432, y, z + 96];
    assert.deepEqual(screenToRay(host, 110, 70).eye, expected);
    assert.deepEqual(screenToRay(host, 110, 70).eye, expected);
    assert.deepEqual(view.ray(0, 0).eye, [x, y, z]);
});

test("scenery picking uses padded face bounds, returns anchors and sorts front-to-back", () => {
    const square = {
        x: 3200, z: 3200,
        locPickVertices: new Float32Array([
            2, -1, 8, 5, -1, 8, 2, 2, 8,
            2, -1, 6, 5, -1, 6, 2, 2, 6,
        ]),
        // The rendered models extend beyond their originating tiles.
        locPickTiles: new Map([
            [32 * 64 + 36, [{id: 42, x: 32, z: 36, shape: 10, rotation: 1, level: 0, name: "Anvil",
                min: [2, -1, 8], max: [5, 2, 8], start: 0, count: 9}]],
            [32 * 64 + 38, [{id: 43, x: 32, z: 38, shape: 10, rotation: 0, level: 0, name: "Furnace",
                min: [2, -1, 6], max: [5, 2, 6], start: 9, count: 9}]],
        ]),
    };
    const raycaster = pickerFor(square, sourceScene([[42, 32, 36, 10, 1], [43, 32, 38, 10, 0]]));
    // The ray crosses the bounding rectangles outside both triangles.
    const ray = {eye: [3236.5, 1.5, 3232], direction: [0, 0, 1], near: 0.25, far: 50};
    const hits = raycaster.raycast(ray, options);
    assert.deepEqual(hits.map(({interactId, tileX, tileY, locTypeRot}) => [interactId, tileX, tileY, locTypeRot]),
        [[43, 3232, 3238, 10], [42, 3232, 3236, 74]]);
    assert.deepEqual(raycaster.raycast(ray, {...options, maxHits: 1}), [hits[0]]);
    raycaster.mapManager.visibleMapCount = 0;
    assert.deepEqual(raycaster.raycast(ray, options), []);
    raycaster.mapManager.visibleMapCount = 1;
    assert.deepEqual(raycaster.raycast({...ray, eye: [3240, 1.5, 3232]}, options), []);
});

test("animated loc picks share the displayed legacy frame, skeletal first frame, and rest", () => {
    const frame = x => {
        const geometry = Float32Array.from([
            x, 0, 6, -1, 0, 0, 0, 0, -1,
            x + 1, 0, 6, -1, 0, 0, 0, 0, -1,
            x, 1, 6, -1, 0, 0, 0, 0, -1,
        ]);
        // Alpha faces still contribute to scenery hits.
        return {geometry, opaqueEnd: 0};
    };
    const geometry = SceneBuffer.indexAnimationFrames([frame(2), frame(4), frame(6)]);
    const track = {
        pickLoc: {id: 24970, x: 36, z: 38, level: 0, rotation: 0, shape: 10, name: "Fireplace"},
        pickGeometry: geometry, frames: geometry.ranges, poseIndices: [0, 1],
        offset: [1, 0, 0], groundPlane: 0, bounds: {min: [3, 2, 6], max: [8, 3, 6]},
    };
    const square = {x: 3200, z: 3200, animatedLocTiles: new Map([[36 * 64 + 38, [track]]]),
        heightMapTextureData: new Int16Array(HEIGHT_MAP_SIZE ** 2).fill(32)};
    const picker = pickerFor(square, sourceScene([[24970, 36, 38, 10, 0]]));
    const click = x => picker.raycast({eye: [3232 + x, 2.25, 3232], direction: [0, 0, 1], near: 0.25, far: 50},
        options);
    assert.equal(click(3.2)[0].interactId, 24970);
    track.frame = 1;
    assert.equal(click(3.2).length, 0);
    assert.equal(click(5.2)[0].tileX, 3236);
    track.skeletal = true;
    assert.equal(click(3.2)[0].interactId, 24970);
    assert.equal(click(5.2).length, 0);
    track.frame = -1;
    assert.equal(click(7.2)[0].tileY, 3238);
    assert.equal(click(3.2).length, 0);
});

test("instance loc animation uses float frames in the destination map square", () => {
    const track = {
        pickLoc: {id: 24970, x: 5, z: 2, level: 0, rotation: 1, shape: 10, name: "Fireplace"},
        pickGeometry: {vertices: Float32Array.from([
            0, 0, 0, -1, 0, 0, 0, 0, -1,
            1, 0, 0, -1, 0, 0, 0, 0, -1,
            0, 1, 0, -1, 0, 0, 0, 0, -1,
        ])},
        frames: [[[0, 3], [3, 0]]], frame: 0,
        offset: [-27, 2, -26], bounds: {min: [-27, 2, -26], max: [-26, 3, -26]},
    };
    const square = {x: 6400, z: 64, animatedLocTiles: new Map([[5 * 64 + 2, [track]]])};
    const picker = pickerFor(square, sourceScene([[24970, 5, 2, 10, 1]]));
    const ray = {eye: [6405.25, 2.25, 67], direction: [0, 0, 1], near: 0.25, far: 50};
    assert.deepEqual(picker.raycast(ray, options), [{
        t: 3, interactType: 1, interactId: 24970, mapId: 25601, name: "Fireplace", tileX: 6405, tileY: 66,
        locLevel: 0, locTypeRot: 74,
    }]);
    track.frame = -1;
    assert.deepEqual(picker.raycast(ray, options), []);
});

test("scene placement index keeps tile slot order, source rotation, origins and loc zero", () => {
    const scene = sourceScene([
        [7, 4, 9, 10, 1], [0, 4, 9, 22, 0], [2, 4, 9, 8, 2], [1, 4, 9, 2, 3],
        [7, 4, 9, 10, 1],
    ]);
    scene.types[7] = {width: 2, length: 3};
    const picker = pickerFor({}, scene);
    const [square] = picker.mapManager.visibleMaps;
    assert.deepEqual(square.getLocIdsAtLocal(0, 4, 9), [1, 2, 0, 7]);
    assert.deepEqual(square.getLocTypeRotsAtLocal(0, 4, 9), [194, 136, 22, 74]);
    assert.deepEqual(square.getLocIdsAtLocal(0, 6, 10), []);
    assert.equal(square.tilePresenceByLevel[0][10 * 64 + 6], 1);
    assert.deepEqual(square.getLocIdsAtLocal(0, 4, 64), []);
});

test("interaction plane uses the crossed tile, bridge surface and raw player plane", () => {
    const x = 36, z = 38, tile = x * 64 + z;
    const model = (id, level) => ({id, level, x, z, shape: 10, rotation: 0, start: 0, count: 9,
        min: [2, -1, 6.5], max: [5, 2, 6.5]});
    const scene = sourceScene([[0, x, z, 10, 0]],
        {locations: [[1, x, z, 10, 0]], renderFlags: {[tile]: 2}},
        {locations: [[2, x, z, 10, 0]]});
    const picker = pickerFor({
        x: 3200, z: 3200,
        locPickVertices: Float32Array.from([2, -1, 6.5, 5, -1, 6.5, 2, 2, 6.5]),
        locPickTiles: new Map([[tile, [model(0, 0), model(1, 1), model(2, 2)]]]),
    }, scene);
    const [square] = picker.mapManager.visibleMaps;
    const ray = {eye: [3236.5, 1.5, 3238], direction: [0, 0, 1], near: 0.25, far: 0.75};
    assert.equal(square.isBridgeSurface(0, x, z), true);
    assert.deepEqual(square.getLocIdsAtLocal(0, x, z), [1]);
    assert.deepEqual(picker.raycast(ray, options).map(hit => [hit.interactId, hit.locLevel]), [[1, 0]]);
    assert.deepEqual(picker.raycast(ray, {...options, basePlane: 1}).map(hit => [hit.interactId, hit.locLevel]), [[2, 1]]);
    // A bridge flag without a surface at the crossed tile promotes plane zero.
    square.bridgeSurfaceFlags[0][tile] = 0;
    assert.deepEqual(picker.raycast(ray, options).map(hit => [hit.interactId, hit.locLevel]), [[2, 1]]);
    square.bridgeSurfaceFlags[0][tile] = 1;
    square.interactionPlane = 1;
    assert.deepEqual(picker.raycast(ray, options).map(hit => [hit.interactId, hit.locLevel]), [[2, 1]]);
});
