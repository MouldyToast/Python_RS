import assert from "node:assert/strict";
import test from "node:test";
import { NpcModelLoader } from "../web/rs/config/npctype/NpcModelLoader.js";
import { Dat2CacheLoaderFactory } from "../web/rs/cache/loader/Dat2CacheLoaderFactory.js";

test("NPC pose geometry applies animated alpha while retaining other face opacities", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const model = {
        size: 1, animated: true,
        meshes: [{
            vertices, materials: {}, faces: [0, 1, 2, 0, 0, 1, 2, 0],
            faceSkins: [0, 1], faceAlphas: [192, 64], faceOpacities: { 0: 64, 1: 192 },
        }],
    };
    t.mock.method(NpcModelLoader.prototype, "getModel", async () => model);
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getSeqFrameLoader", () => ({
        load: async id => ({baseId: 1, types: [5], labels: [[0]], transforms: [[0, [id === 0 ? -24 : 8, 0, 0]]]}),
    }));
    let reply;
    globalThis.self = { postMessage: message => { reply = message; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js");

    await self.onmessage({data: {id: 0, operation: "initCache",
        payload: {cache: {2: {}, 9: {}}, transparentTextureIds: []}}});
    assert.ifError(reply.error);

    const request = async (operation, payload) => {
        await self.onmessage({ data: operation === "npc-poses"
            ? { id: 1, operation: "loadNpcPose", payload }
            : { id: 1, operation: "load", payload: {loader: operation, input: payload} } });
        assert.ifError(reply.error);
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
