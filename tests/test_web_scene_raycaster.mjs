import assert from "node:assert/strict";
import { test } from "node:test";
import { SceneRaycaster } from "../web/game/scene/SceneRaycaster.js";

test("scenery picking uses padded face bounds, returns anchors and sorts front-to-back", () => {
    const square = {
        x: 3200, z: 3200,
        locPickVertices: new Float32Array([
            2, -1, 8, 5, -1, 8, 2, 2, 8,
            2, -1, 6, 5, -1, 6, 2, 2, 6,
        ]),
        // The rendered models extend beyond their originating tiles.
        locPickTiles: new Map([
            [32 * 64 + 36, [{id: 42, shape: 10, rotation: 1, level: 0, name: "Anvil",
                min: [2, -1, 8], max: [5, 2, 8], start: 0, count: 9}]],
            [32 * 64 + 38, [{id: 43, shape: 10, rotation: 0, level: 0, name: "Furnace",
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
