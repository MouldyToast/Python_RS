import assert from "node:assert/strict";
import test from "node:test";
import { NpcModelLoader } from "../web/rs/config/npctype/NpcModelLoader.js";
import { ModelData } from "../web/rs/model/ModelData.js";

test("NPC parts retry together and share the complete recoloured model", async t => {
    t.mock.method(globalThis, "fetch", async () => ({
        ok: true,
        json: async () => ({ modelIds: [10, 20], recolorFrom: [5, 6], recolorTo: [6, 7],
            retextureFrom: [1], retextureTo: [2] }),
    }));
    const calls = [];
    const loader = new NpcModelLoader({ async getModel(id) {
        calls.push(id);
        if (calls.length === 2) return;
        return Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1, textureFaceCount: 0,
            verticesX: [id, id + 1, id], verticesY: [0, 0, 1], verticesZ: [0, 0, 0],
            indices1: [0], indices2: [1], indices3: [2], faceColors: [5], faceTextures: [1],
        });
    } });
    await assert.rejects(loader.getModel(123), /Incomplete NPC model/);
    const [first, second] = await Promise.all([loader.getModel(123), loader.getModel("123")]);
    assert.equal(first, second);
    assert.deepEqual(calls, [10, 20, 10, 20]);
    assert.deepEqual(first.meshes[0].faces, [0, 1, 2, 7, 3, 4, 5, 7]);
    assert.deepEqual(first.meshes[0].materials[1], [2, 3, 4, 5]);
});

test("model-less NPC definitions skip every archive 7 lookup", async t => {
    const definitions = [undefined, {}, {modelIds: []}, {modelIds: [50311, -1, 50312]},
        {modelIds: [50311, -2]}];
    t.mock.method(globalThis, "fetch", async () => ({
        ok: true, json: async () => definitions.shift(),
    }));
    const loader = new NpcModelLoader({getModel: () => assert.fail("unexpected model lookup")});
    for (const type of [1, 2, 3, 4, 5]) assert.equal(await loader.getModel(type), undefined);
});
