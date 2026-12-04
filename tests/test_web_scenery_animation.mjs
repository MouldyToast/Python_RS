import assert from "node:assert/strict";
import test from "node:test";

import { makeGeometry } from "../web/scene_geometry.js";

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
            locations: [[1, 1, 1, 10, 0, [1]], [2, 2, 1, 10, 0, [1]]],
        }],
        models: { 1: mesh },
        types: {
            1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} },
            2: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, seqId: 478 },
        },
    };
    const rest = makeGeometry(scene, 0, new Map(), () => 0, 1);
    const packed = Buffer.alloc(mesh.vertices.length * 4);
    mesh.vertices.forEach((value, index) => packed.writeFloatLE(value, index * 4));
    const track = {
        seqId: 478,
        modelIds: [1],
        durations: [120, 140],
        poses: [[packed.toString("base64")]],
        poseEncoding: "f32le",
        poseIndices: [0, 0],
        faceOpacities: [[{ 0: 128 }]],
        loopStart: 0,
        looping: true,
    };
    t.mock.method(globalThis, "fetch", async url => {
        assert.equal(url, "/scene/loc/2/10/animations.json");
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
    assert.equal(animation.frames[0][0], rest.geometry[0]);
    assert.equal(Math.round((animation.frames[0][8] + 1) * 2048), 255 - 128);
});
