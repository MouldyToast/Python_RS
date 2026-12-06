import assert from "node:assert/strict";
import test from "node:test";

test("NPC pose geometry applies animated alpha while retaining other face opacities", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const model = {
        size: 1, animated: true,
        meshes: [{
            vertices, faces: [0, 1, 2, 0, 0, 1, 2, 0],
            faceSkins: [0, 1], faceAlphas: [192, 64], faceOpacities: { 0: 64, 1: 192 },
        }],
    };
    const archive = { bases: { 1: [[5], [[0]]] }, frames: {
        0: [1, [[0, [-24, 0, 0]]]], 1: [1, [[0, [8, 0, 0]]]],
    } };
    t.mock.method(globalThis, "fetch", async url => Response.json(url.includes("/frames/") ? archive : model));
    let reply;
    globalThis.self = { postMessage: message => { reply = message; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js");

    const request = async (operation, payload) => {
        await self.onmessage({ data: operation === "npc-poses"
            ? { id: 1, operation: "loadNpcPose", payload }
            : { id: 1, operation: "load", payload: {loader: operation, input: payload} } });
        return reply.result;
    };
    const opacity = (geometry, face) => 255 - Math.round((geometry[face * 27 + 8] + 1) * 2048);
    const { geometry } = await request("npc", { type: 1, actor: 1 });
    const [[, opaque], [, transparent]] = await request("npc-poses", {
        actor: 1, frameIds: [0, 1], indices: [0, 1],
    });
    assert.equal(opaque.length, geometry.length);
    assert.equal(transparent.length, geometry.length);
    assert.deepEqual([opacity(geometry, 0), opacity(opaque, 0), opacity(transparent, 0)], [64, 255, 3]);
    assert.equal(opacity(opaque, 1), 192);
    assert.equal(opacity(transparent, 1), 192);
});
