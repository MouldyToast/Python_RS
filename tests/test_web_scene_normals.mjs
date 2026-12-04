import assert from "node:assert/strict";
import test from "node:test";

import { makeGeometry } from "../web/scene_geometry.js";

function geometry(first, second, { shared, secondLevel = 0 }) {
    const ground = {
        heights: Array(4096).fill(0), colors: Array(4096).fill(null), floorTextures: {}, overlays: {},
    };
    const type = {
        width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0],
        mergeNormals: shared, recolor: {}, retexture: {},
    };
    const mesh = vertices => ({ vertices, faces: [0, 1, 2, 80], materials: {} });
    const placements = [[1, 0, 0, 10, 0, [1]], [2, 1, 0, 10, 0, [2]]];
    const planes = secondLevel
        ? [{ ...ground, locations: placements.slice(0, 1) }, { locations: placements.slice(1) }]
        : [{ ...ground, locations: placements }];
    const result = makeGeometry({
        planes, types: { 1: type, 2: type }, models: { 1: mesh(first), 2: mesh(second) },
    }, 0, new Map(), () => 0);
    return result.geometry.slice(result.terrainEnd);
}

test("adjacent shared-normal scenery smooths the seam within two cache units", () => {
    const first = [64, 0, -64, 64, 0, 64, 0, -64, 0];
    const second = [-64, 2, -64, -64, 2, 64, 0, 0, 0];
    const unshared = geometry(first, second, { shared: false });
    const shared = geometry(first, second, { shared: true });
    const rgb = (vertices, index) => Array.from(vertices.slice(index * 9 + 3, index * 9 + 6));
    assert.notDeepEqual(rgb(unshared, 0), rgb(unshared, 3));
    assert.deepEqual(rgb(shared, 0), rgb(shared, 3));
    assert.deepEqual(rgb(shared, 2), rgb(unshared, 2));
    assert.deepEqual(rgb(shared, 5), rgb(unshared, 5));
});

test("matched internal faces are hidden on the same plane and retained across planes", () => {
    const first = [64, 0, -64, 64, 0, 64, 64, -64, 0];
    const second = [-64, 0, -64, -64, 0, 64, -64, -64, 0];
    assert.equal(geometry(first, second, { shared: false }).length, 54);
    assert.equal(geometry(first, second, { shared: true }).length, 0);
    assert.equal(geometry(first, second, { shared: true, secondLevel: 1 }).length, 27);
});
