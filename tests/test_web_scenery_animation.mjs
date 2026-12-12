import assert from "node:assert/strict";
import test from "node:test";

import { makeGeometry } from "../web/render/loader/SdMapDataLoader.js";
import { resolveScenery } from "../web/scene_geometry.js";
import { loadOrdinaryLocTrack } from "../web/render/loader/SdMapDataLoader.js";
import { Dat2CacheLoaderFactory } from "../web/rs/cache/loader/Dat2CacheLoaderFactory.js";
import { LocModelLoader } from "../web/rs/config/loctype/LocModelLoader.js";
import { ModelData, renderMesh } from "../web/rs/model/ModelData.js";

test("scenery worker keeps the placement index when submitting native alpha poses", async t => {
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, -128, 0],
        faces: [0, 1, 2, 0],
        materials: {},
        hasFaceSkins: true,
    };
    const scene = {
        square: [0, 0],
        planes: [{
            heights: Int16Array.from({length: 4096}, (_, tile) => (tile >> 6) >= 6 ? 256 : 0),
            locations: [[1, 1, 1, 10, 0, [1]], [2, 2, 1, 10, 1, [1]], [2, 7, 1, 10, 1, [1]]],
        }],
        models: { 1: mesh },
        types: {
            1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} },
            2: { width: 1, length: 1, resize: [64, 128, 256], offset: [7, 3, -5], recolor: {}, seqId: 478, contourGround: true },
        },
    };
    const rest = makeGeometry(scene, 0, new Map(), () => 0, 1);
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getLocTypeLoader", () => ({
        init: async () => {}, load: () => ({models: {10: [1]}, contourGroundType: 1}),
    }));
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getSeqTypeLoader", () => ({
        get: async () => ({frameIds: [7, 7], frameLengths: [6, 7], frameStep: 2}),
    }));
    t.mock.method(LocModelLoader.prototype, "getModelAnimated", async () => ({
        verticesCount: 3, faceCount: 1, verticesX: [17, 0, 0], verticesY: [1, 0, -128],
        verticesZ: [-35, -128, 0], faceAlphas: Int8Array.of(-128), faceColors: Uint16Array.of(0),
    }));
    let message;
    globalThis.self = { postMessage: result => { message = result; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js");
    await self.onmessage({data: {id: 0, operation: "initCache",
        payload: {cache: {2: {}, 5: {}, 9: {}}, transparentTextureIds: []}}});
    assert.ifError(message.error);
    await self.onmessage({ data: {
        id: 1,
        operation: "load",
        payload: {loader: "scenery-animations", input: {
            scene, level: 0, layers: new Map(), heights: new Map([
                ["0,0", scene],
            ]),
            locations: [1, 2].map(index => ({index, opaqueCount: rest.opaqueEnd, translucentCount: rest.geometry.length})),
        },
    } } });
    assert.ifError(message.error);
    const [animation, repeated] = message.result;
    assert.equal(repeated.geometry, animation.geometry);
    assert.deepEqual(repeated.offset, [5, 0, 0]);
    assert.equal(repeated.groundPlane, 0);
    assert.equal(repeated.bounds.min[1] - animation.bounds.min[1], 2);
    assert.notEqual(repeated.key, animation.key);
    const {vertices, indices, ranges} = animation.geometry;
    assert.deepEqual(ranges, [[[0, 0, 1], [0, 3, 1]], [[12, 3, 1], [24, 0, 1]]]);
    assert.equal(animation.index, 1);
    assert.deepEqual(animation.poseIndices, [0, 0]);
    const i = indices[0] * 3;
    assert.deepEqual([vertices[i] >>> 17, vertices[i+1] & 32767, vertices[i+2] >>> 17],
        [16384 + 2.5*128 + 17, 16384 - 1, 16384 + 1.5*128 - 35]);
    assert.equal((vertices[i+2] >>> 9) & 255, 128);
});

test("ground-level scenery includes a forced flame at its original height", () => {
    const flame = [4192, 1, 1, 10, 0, [2261]];
    const upperScenery = [2, 1, 2, 10, 0, [2261]];
    const scene = {
        planes: [
            { locations: [], heights: Array(4096).fill(0), colors: Array(4096).fill(null), floorTextures: {}, overlays: {} },
            {
                locations: [flame, upperScenery], renderFlags: { 65: 8 },
                heights: Array(4096).fill(240), colors: Array(4096).fill(null), floorTextures: {}, overlays: {},
            },
        ],
        types: { 4192: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, seqId: 475 } },
        models: { 2261: { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 5400], materials: {} } },
    };
    const { plane } = resolveScenery(scene, 0, {});
    assert.deepEqual(plane.locations, [[...flame, 4192, 1]]);
    scene.planes[0] = plane;
    const result = makeGeometry(scene, 0, new Map(), (_x, _z, mapLevel) => mapLevel * 240 / 128, 0);
    assert.equal(result.geometry[1], 240 / 128 - 1.5);
});

test("a forced sequence matches the placed multiloc slot before resolving the drawn form", () => {
    const scene = {
        square: [50, 50],
        planes: [{locations: [
            [24970, 5, 21, 10, 0, [], {77: [2261]}],
            [24970, 5, 21, 10, 1, [], {77: [2261]}],
        ]}],
        types: {24970: {multiloc: {varbit: 17, varp: null, variants: [77], fallback: null}}},
    };
    const override = {x: 3205, y: 3221, level: 0, shape: 10, rotation: 0, locId: 24970, seqId: -1};
    const {plane} = resolveScenery(scene, 0, {}, [override]);
    assert.deepEqual(plane.locations, [
        [77, 5, 21, 10, 0, [2261], 24970, 0, -1],
        [77, 5, 21, 10, 1, [2261], 24970, 0],
    ]);
    assert.equal(scene.planes[0].locations[0].length, 7);
});

test("roof scenery emits both windings for the culled scenery pass", () => {
    const scene = {
        planes: [{ locations: [[1, 1, 1, 12, 0, [1]], [1, 1, 1, 10, 0, [1]]] }],
        models: { 1: { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 5400], materials: {} } },
        types: { 1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} } },
    };
    const roof = makeGeometry(scene, 0, new Map(), () => 0, 0).geometry;
    const scenery = makeGeometry(scene, 0, new Map(), () => 0, 1).geometry;
    assert.equal(scenery.length, 27);
    assert.deepEqual(roof.slice(0, 27), scenery);
    assert.deepEqual(roof.slice(27), new Float32Array([
        ...scenery.slice(18, 27), ...scenery.slice(9, 18), ...scenery.slice(0, 9),
    ]));
});

test("mirrored scenery reverses winding and keeps UVs on their original vertices", () => {
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128],
        faces: [0, 1, 2, 5400],
        materials: { 0: [3, 0, 1, 2] },
    };
    const type = { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {} };
    const scene = { planes: [{ locations: [[1, 31, 31, 10, 0, [1]]] }], models: { 1: mesh }, types: { 1: type } };
    const layers = new Map([[3, 0]]);
    const regular = makeGeometry(scene, 0, layers, () => 0, 0).geometry;
    type.mirror = true;
    const mirrored = makeGeometry(scene, 0, layers, () => 0, 0).geometry;
    for (let vertex = 0; vertex < 3; vertex++) {
        const start = vertex * 9;
        const original = (2 - vertex) * 9;
        assert.deepEqual(Array.from(mirrored.slice(start, start + 3)),
            [regular[original], regular[original + 1], -1 - regular[original + 2]]);
        assert.deepEqual(mirrored.slice(start + 6, start + 9), regular.slice(original + 6, original + 9));
    }
});

test("native mirrored animation submits the lit model's UVs in rendered face order", async () => {
    function createModel() {
        return Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1,
            verticesX: Int32Array.of(0, 128, 0), verticesY: Int32Array.of(0, 0, 0),
            verticesZ: Int32Array.of(0, 0, 128),
            indices1: Int32Array.of(0), indices2: Int32Array.of(1), indices3: Int32Array.of(2),
            faceTextures: Int16Array.of(3), faceColors: Uint16Array.of(5400),
        });
    }
    const type = {id: 1, models: {10: [1]}, isRotated: true};
    const loader = new LocModelLoader({getModel: async () => createModel()}, {
        seqTypeLoader: {get: async () => ({frameIds: [0], frameLengths: [1], frameStep: 1})},
        seqFrameLoader: {load: async () => undefined},
    });
    const builder = {locTypeLoader: {init: async () => {}, load: () => type}, locModelLoader: loader};
    const scene = {
        planes: [{locations: []}],
        models: {1: renderMesh(createModel())},
        types: {1: {width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0],
            recolor: {}, retexture: {}, mirror: true, seqId: 1}},
    };
    for (let rotation = 0; rotation < 4; rotation++) {
        scene.planes[0].locations[0] = [1, 31, 31, 10, rotation, [1]];
        const track = await loadOrdinaryLocTrack(builder, 1, 10, rotation, 1, true);
        const poses = new Map([[rotation, {
            oriented: true, prepared: true, vertices: track.poses[0], faceUvs: track.faceUvs,
        }]]);
        const {geometry} = makeGeometry(scene, 0, new Map([[3, 0]]), () => 0, 0, poses);
        assert.deepEqual([6, 15, 24].flatMap(i => [geometry[i], geometry[i + 1]]),
            [0, 0, 1, 0, 0, 1]);
    }
});
