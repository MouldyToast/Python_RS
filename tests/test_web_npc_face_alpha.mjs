import assert from "node:assert/strict";
import test from "node:test";

test("NPC pose geometry applies animated alpha while retaining other face opacities", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const model = {
        size: 1, animated: true,
        meshes: [{
            vertices, faces: [0, 1, 2, 0, 0, 1, 2, 0],
            faceOpacities: { 0: 64, 1: 192 },
        }],
    };
    const idle = {
        durations: [20, 20], poses: [[vertices], [vertices]],
        faceOpacities: [[{ 0: 255 }], [{ 0: 3 }]],
    };
    t.mock.method(globalThis, "fetch", async url => Response.json(
        url.endsWith("/animations.json") ? { idle } : model,
    ));
    let reply;
    globalThis.self = { postMessage: message => { reply = message; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/scene_worker.js");

    const request = async (operation, payload) => {
        await self.onmessage({ data: { id: 1, operation, payload } });
        return reply.result;
    };
    const opacity = (geometry, face) => 255 - Math.round((geometry[face * 27 + 8] + 1) * 2048);
    const { geometry } = await request("npc", { type: 1, actor: 1 });
    const { tracks } = await request("npc-animations", { type: 1, actor: 1 });
    assert.equal(tracks[0].poseCount, 2);
    const [[, opaque], [, transparent]] = await request("npc-poses", {
        actor: 1, name: "idle", indices: [0, 1],
    });
    assert.equal(opaque.length, geometry.length);
    assert.equal(transparent.length, geometry.length);
    assert.deepEqual([opacity(geometry, 0), opacity(opaque, 0), opacity(transparent, 0)], [64, 255, 3]);
    assert.equal(opacity(opaque, 1), 192);
    assert.equal(opacity(transparent, 1), 192);
});
