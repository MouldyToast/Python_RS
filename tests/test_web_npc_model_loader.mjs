import assert from "node:assert/strict";
import test from "node:test";
import { NpcModelLoader } from "../web/rs/config/npctype/NpcModelLoader.js";
import { ArchiveNpcTypeLoader } from "../web/rs/config/npctype/NpcTypeLoader.js";
import { ModelData } from "../web/rs/model/ModelData.js";

test("NPC parts retry together and share the complete recoloured model", async () => {
    const types = {renderDefinition: () => ({modelIds: [10, 20], recolorFrom: [5, 6],
        recolorTo: [6, 7], retextureFrom: [1], retextureTo: [2]})};
    const calls = [];
    const loader = new NpcModelLoader({ async getModel(id) {
        calls.push(id);
        if (calls.length === 2) return;
        return Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1, textureFaceCount: 0,
            verticesX: [id, id + 1, id], verticesY: [0, 0, 1], verticesZ: [0, 0, 0],
            indices1: [0], indices2: [1], indices3: [2], faceColors: [5], faceTextures: [1],
        });
    } }, types);
    await assert.rejects(loader.getModel(123), /Incomplete NPC model/);
    const [first, second] = await Promise.all([loader.getModel(123), loader.getModel("123")]);
    assert.equal(first, second);
    assert.deepEqual(calls, [10, 20, 10, 20]);
    assert.deepEqual(first.meshes[0].faces, [0, 1, 2, 7, 3, 4, 5, 7]);
    assert.deepEqual(first.meshes[0].materials[1], [2, 3, 4, 5]);
});

test("model-less NPC definitions skip every archive 7 lookup", async () => {
    const definitions = [undefined, {}, {modelIds: []}, {modelIds: [50311, -1, 50312]},
        {modelIds: [50311, -2]}];
    const loader = new NpcModelLoader({getModel: () => assert.fail("unexpected model lookup")},
        {renderDefinition: () => definitions.shift()});
    for (const type of [1, 2, 3, 4, 5]) assert.equal(await loader.getModel(type), undefined);
});

test("resolved forms retain child geometry and inherit movement only from a related parent", async () => {
    const files = new Map([
        [1, Uint8Array.of(13, 0, 42, 106, 255, 255, 0, 0, 0, 0, 2, 0)],
        [2, Uint8Array.of(118, 255, 255, 0, 0, 0, 3, 0, 0, 1, 0)],
        [3, Uint8Array.of(61, 1, 0, 1, 0, 2, 101, 252, 0)],
        [4, Uint8Array.of(1, 1, 0, 7, 14, 0, 8, 0)],
    ]);
    const loader = new ArchiveNpcTypeLoader({getArchive(group) { assert.equal(group, 9); return files; }});
    const own = await loader.renderDefinition("3");
    assert.equal(own.animated, false);
    assert.deepEqual(own.modelIds, [65538]);
    assert.equal(own.contrast, -20);
    assert.deepEqual(await loader.renderDefinition("3-1"), {...own, animated: true});
    assert.equal(await loader.renderDefinition("3-4"), undefined);
    assert.equal(await loader.renderDefinition("4-1"), undefined);
});

test("resolved model parts merge once across ordinary and inherited movement requests", async () => {
    const parts = [];
    const loader = new NpcModelLoader({async getModel(id) {
        parts.push(id);
        return Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1, textureFaceCount: 0,
            verticesX: [0, 1, 0], verticesY: [0, 0, 1], verticesZ: [0, 0, 0],
            indices1: [0], indices2: [1], indices3: [2], faceColors: [123],
        });
    }}, {renderDefinition: async key => key === "7284-9" ? undefined : ({
        modelIds: [25705], recolorFrom: [], recolorTo: [], retextureFrom: [], retextureTo: [],
        animated: key === "7284-3500",
    })});
    const [inherited, own] = await Promise.all([loader.getModel("7284-3500"), loader.getModel(7284)]);
    assert.equal(inherited.meshes, own.meshes);
    assert.equal(inherited.animated, true);
    assert.equal(own.animated, false);
    assert.equal(await loader.getModel("7284-9"), undefined);
    assert.deepEqual(parts, [25705]);
});
