import assert from "node:assert/strict";
import test from "node:test";

import { makeGeometry, resolveScenery } from "../web/scene_geometry.js";

test("scenery worker keeps the placement index when decoding packed skeletal alpha poses", async t => {
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, -128, 0],
        faces: [0, 1, 2, 0],
        materials: {},
        hasFaceSkins: true,
    };
    const scene = {
        square: [0, 0],
        planes: [{
            locations: [[1, 1, 1, 10, 0, [1]], [2, 2, 1, 10, 1, [1]]],
        }],
        models: { 1: mesh },
        types: {
            1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} },
            2: { width: 1, length: 1, resize: [64, 128, 256], offset: [7, 3, -5], recolor: {}, seqId: 478 },
        },
    };
    const rest = makeGeometry(scene, 0, new Map(), () => 0, 1);
    const packed = Buffer.alloc(mesh.vertices.length * 4);
    [35, 1, 17, 128, 0, 0, 0, -128, 0].forEach((value, index) => packed.writeFloatLE(value, index * 4));
    const track = {
        seqId: 478,
        modelIds: [1],
        durations: [120, 140],
        poses: [[packed.toString("base64")]],
        poseEncoding: "f32le",
        poseSpace: "scenery-bind",
        poseIndices: [0, 0],
        faceOpacities: [[{ 0: 128 }]],
        loopStart: 0,
        looping: true,
    };
    t.mock.method(globalThis, "fetch", async url => {
        assert.equal(url, "/scene/loc/2/10/animations.json?orientation=1");
        return Response.json(track);
    });
    let message;
    globalThis.self = { postMessage: result => { message = result; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/scene_worker.js");
    await self.onmessage({ data: {
        id: 1,
        operation: "scenery-animations",
        payload: {
            scene, level: 0, layers: new Map(), heights: new Map([
                ["0,0", { planes: [{ heights: Array(4096).fill(0) }] }],
            ]),
            locations: [{ index: 1, opaqueCount: rest.opaqueEnd, translucentCount: rest.geometry.length }],
        },
    } });
    const [animation] = message.result;
    assert.equal(animation.index, 1);
    assert.deepEqual(animation.poseIndices, [0, 0]);
    assert.equal(animation.frames.length, 1);
    assert.deepEqual(Array.from(animation.frames[0].slice(0, 3)), [2.5 + 17 / 128 - 32, -1.5 - 1 / 128, 1.5 - 35 / 128 - 32]);
    assert.equal(Math.round((animation.frames[0][8] + 1) * 2048), 255 - 128);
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

test("TSPS table profile assigns carpet and wood layers to cache-coloured faces", () => {
    const scene = {
        planes: [{ locations: [[24279, 31, 31, 10, 0, [1]]] }],
        types: { 24279: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, mirror: true } },
        models: {
            1: {
                vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128],
                faces: [0, 1, 2, (38 << 10) | 61, 0, 1, 2, (9 << 10) | 60],
                materials: {},
            },
        },
    };
    const { geometry } = makeGeometry(scene, 0, new Map(), () => 0, 0);
    assert.equal(Math.floor(geometry[8]), -2);
    assert.equal(Math.floor(geometry[35]), -3);
    assert.ok(geometry.every(Number.isFinite));
    assert.notDeepEqual(geometry.slice(6, 8), geometry.slice(33, 35));
});
