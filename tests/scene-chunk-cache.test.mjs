import assert from "node:assert/strict";
import test from "node:test";

import { SceneBuffer } from "../web/render/buffer/SceneBuffer.js";
import { SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import { SceneChunkCache } from "../web/render/loader/SceneChunkCache.js";
import { makeGeometry } from "../web/scene_geometry.js";

const type = {width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {}};
const model = {vertices: [0, 0, 0, 128, 0, 0, 0, -128, 128], faces: [0, 1, 2, 5400],
    materials: {0: [3, 0, 1, 2]}};

function buildInput(positions = [[1, 1, 1], [2, 2, 1], [2, 9, 1], [1, 17, 1]]) {
    const planes = Array.from({length: 4}, () => ({heights: new Int16Array(4096), locations: []}));
    planes[0].locations = positions.map(([id, x, z]) => [id, x, z, 10, 0, [id]]);
    const scene = {square: [50, 50], planes,
        types: {1: type, 2: {...type, seqId: 478}},
        models: {1: model, 2: {...model, faceOpacities: {0: 128}}}};
    return {scene, level: 0, layers: new Map([[3, 1]]), heights: new Map(), locUpdate: "loc"};
}

function assertGeometry(input, actual) {
    const expected = makeGeometry(input.scene, 0, input.layers,
        (x, z, level) => input.scene.planes[level].heights[Math.min(63, x) * 64 + Math.min(63, z)] / 128,
        null, null, undefined, false, {includeTerrain: false, locGroup: "loc"});
    for (const key of ["geometry", "opaqueEnd", "bounds", "sceneryRanges", "animatedLocations", "translucentLocations"]) {
        assert.deepEqual(actual[key], expected[key], key);
    }
}

test("ordinary loc-only builds keep unchanged chunks and rebase alpha and animation ranges", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer, "toFragment");
    const initial = buildInput();
    const cold = loader.buildGeometry(initial);
    assertGeometry(initial, cold);
    assert.equal(pack.mock.callCount(), 3);
    structuredClone(cold.geometry, {transfer: [cold.geometry.buffer]});
    assertGeometry(initial, loader.buildGeometry(initial));
    assert.equal(pack.mock.callCount(), 3, "an unchanged square packs zero chunks");

    const changed = buildInput([[2, 2, 1], [2, 9, 1], [1, 17, 1]]);
    const rebuilt = loader.buildGeometry(changed);
    assertGeometry(changed, rebuilt);
    assert.equal(pack.mock.callCount(), 4, "felling one tree packs only its 8×8 chunk");
    assert.equal(rebuilt.animatedLocations[1].index, 1, "a reused fragment refers to its current placement index");

    const movedTexture = {...changed, layers: new Map([[3, 2]])};
    assertGeometry(movedTexture, loader.buildGeometry(movedTexture));
    assert.equal(pack.mock.callCount(), 7, "a changed texture slot invalidates each chunk");
});

test("model changes invalidate one chunk and instance builds leave the cache untouched", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer, "toFragment");
    const input = buildInput([[1, 1, 1], [2, 9, 1], [2, 17, 1]]);
    loader.buildGeometry(input);
    input.scene.models[1] = {...model, faces: [0, 1, 2, 7112]};
    assertGeometry(input, loader.buildGeometry(input));
    assert.equal(pack.mock.callCount(), 4);
    assertGeometry(input, loader.buildGeometry({...input, instance: true}));
    assert.equal(pack.mock.callCount(), 4);
});

test("chunk cache keeps the latest squares within its square and byte limits", () => {
    const cache = new SceneChunkCache(2, 70);
    const chunks = length => new Map([[0, {signature: "abc", fragment: {byteLength: length}}]]);
    cache.store(1, chunks(22));
    cache.store(2, chunks(22));
    cache.store(1, chunks(22));
    cache.store(3, chunks(22));
    assert.equal(cache.chunksOf(2), undefined);
    assert.ok(cache.chunksOf(1));
    cache.store(3, chunks(65));
    assert.equal(cache.chunksOf(3), undefined);
    assert.ok(cache.chunksOf(1));
    cache.clear();
    assert.equal(cache.chunksOf(1), undefined);
});

test("normal merging across a chunk edge invalidates the affected neighbor fragment", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer, "toFragment");
    const input = buildInput([[1, 7, 1], [2, 8, 1], [3, 17, 1]]);
    input.scene.types = {1: {...type, mergeNormals: true}, 2: {...type, mergeNormals: true}, 3: type};
    input.scene.models = {
        1: {vertices: [64, 0, -64, 64, 0, 64, 64, -64, 0], faces: [0, 1, 2, 80], materials: {}},
        2: {vertices: [-64, 0, -64, -64, 0, 64, -64, -64, 0], faces: [0, 1, 2, 80], materials: {}},
        3: model,
    };
    const initial = loader.buildGeometry(input);
    assert.equal(initial.geometry.length, 27, "the shared internal faces are hidden");
    input.scene.planes[0].locations.splice(1, 1);
    const updated = loader.buildGeometry(input);
    assertGeometry(input, updated);
    assert.equal(updated.geometry.length, 54);
    assert.equal(pack.mock.callCount(), 4, "the surviving face repacks, the distant chunk is reused");
});

test("scenery filters by placement bounds and never redraws a resident animation's rest mesh", async () => {
    const {filterSceneryRanges} = await import("../web/render/render/draw2.js");
    const {sceneryRangeVisible} = await import("../web/render/SceneryVisibility.js");
    const loader = new SdMapDataLoader();
    const mesh = loader.buildGeometry(buildInput([[1,1,1], [1,2,1], [1,3,1], [1,4,1], [1,40,1], [2,41,1]]));
    const square = {x: 3200, z: 3200};
    const visible = range => sceneryRangeVisible(range, square, {x: 3201, y: 3201}, 25, () => true);
    assert.equal(mesh.sceneryRanges.length, 5);
    assert.equal(visible(mesh.translucentLocations[0]), false);
    assert.equal(visible({}), true);
    mesh.opaqueRanges = [[0,54], [81,54]];
    assert.deepEqual(filterSceneryRanges(mesh, visible), [[0,54], [81,27]]);
    assert.deepEqual(filterSceneryRanges(mesh, () => false), []);
});
