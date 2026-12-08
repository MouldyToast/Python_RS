import assert from "node:assert/strict";
import { test } from "node:test";
import { SceneRaycaster } from "../web/game/scene/SceneRaycaster.js";
import { SceneBuffer } from "../web/render/buffer/SceneBuffer.js";
import { HEIGHT_MAP_SIZE } from "../web/render/loader/SdMapDataLoader.js";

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
    const raycaster = new SceneRaycaster();
    // The ray crosses the bounding rectangles outside both triangles.
    const ray = {eye: [4.5, 1.5, 0], direction: [0, 0, 1], near: 0.25, far: 50};
    const hits = raycaster.raycast(ray, [square], 3200, 3200, 512);
    assert.deepEqual(hits.map(({interactId, tileX, tileY, locTypeRot}) => [interactId, tileX, tileY, locTypeRot]),
        [[43, 3232, 3238, 10], [42, 3232, 3236, 74]]);
    assert.deepEqual(raycaster.raycast({...ray, eye: [8, 1.5, 0]}, [square], 3200, 3200, 512), []);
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
    const picker = new SceneRaycaster();
    const click = x => picker.raycast({eye: [x, 2.25, 0], direction: [0, 0, 1], near: 0.25, far: 50},
        [square], 3200, 3200, 512);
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
    const picker = new SceneRaycaster();
    const ray = {eye: [-26.75, 2.25, -29], direction: [0, 0, 1], near: 0.25, far: 50};
    assert.deepEqual(picker.raycast(ray, [square], 6400, 64, 512), [{
        t: 3, interactType: 1, interactId: 24970, name: "Fireplace", tileX: 6405, tileY: 66,
        locLevel: 0, locTypeRot: 74,
    }]);
    track.frame = -1;
    assert.deepEqual(picker.raycast(ray, [square], 6400, 64, 512), []);
});
