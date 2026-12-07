import assert from "node:assert/strict";
import test from "node:test";
import { actorGeometry } from "../web/scene_geometry.js";

import { NpcModelLoader } from "../web/rs/config/npctype/NpcModelLoader.js";
import { Dat2CacheLoaderFactory } from "../web/rs/cache/loader/Dat2CacheLoaderFactory.js";

async function initCache() {
    await self.onmessage({data: {id: 0, operation: "initCache",
        payload: {cache: {2: {}, 9: {}}, transparentTextureIds: []}}});
}

test("NPC bind, walking poses and action geometry share the scene texture layer and UVs", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const mesh = { vertices, skins: [0, 0, 0], faces: [0, 1, 2, 200], materials: { 0: [17, 0, 1, 2] } };
    const model = { meshes: [mesh], animated: true };
    const requests = [];
    t.mock.method(NpcModelLoader.prototype, "getModel", async type => {
        requests.push(type);
        return model;
    });
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getTextureLoader", () => ({
        getTexture: async id => ({id, rgba: Uint8Array.of(255,255,255,255), scroll: [0,-2]}),
    }));
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getSeqFrameLoader", () => ({
        load: async id => {
            assert.equal(id, 3 * 65536 + 5);
            return {baseId: 1, types: [1], labels: [[0]], transforms: [[0, [12,0,0]]]};
        },
    }));
    let reply;
    globalThis.self = { postMessage: message => { reply = message; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js");
    await initCache();
    async function request(operation, payload) {
        await self.onmessage({ data: operation === "npc-poses"
            ? { id: 1, operation: "loadNpcPose", payload }
            : { id: 1, operation: "load", payload: {loader: operation, input: payload} } });
        assert.equal(reply.error, undefined);
        return reply.result;
    }
    const actor = 42, type = 488, textureSize = 1;
    const action = await request("npc-model", {type, textureSize});
    const layers = new Map([[17, 6]]);
    const reference = actorGeometry(action.meshes, model.scale, undefined, {layers});
    const material = geometry => Array.from(geometry).filter((_, i) => i % 9 >= 6);
    assert.equal(reference[8], 6);
    for (const initialMap of [layers, new Map()]) {
        const bind = await request("npc", {actor, type, textureSize, layers: initialMap});
        assert.deepEqual(bind.textures, action.textures);
        assert.deepEqual(bind.textureScrolls, action.textureScrolls);
        if (!initialMap.size) assert.equal(bind.geometry, undefined);
        const geometry = bind.geometry ?? (await request("npc-geometry", {actor, layers})).geometry;
        assert.deepEqual(geometry, reference);
        for (const evicted of [false, true]) {
            if (evicted) {
                await request("forget-actor", actor);
                await request("npc", {actor, type, textureSize, layers});
            }
            const [[, posed]] = await request("npc-poses", {actor, indices: [0], frameIds: [3 * 65536 + 5]});
            assert.deepEqual(material(posed), material(reference));
            assert.notDeepEqual(posed, reference);
        }
    }
    const before = requests.length;
    for (const other of [101, 102]) {
        // The chosen pose worker has never received either actor's bind job.
        const [[, posed]] = await request("npc-poses", {actor: other, type, layers,
            indices: [0], frameIds: [3 * 65536 + 5]});
        assert.deepEqual(material(posed), material(reference));
    }
    assert.deepEqual(requests.slice(before), [type]);
});

test("the scene allocates a reserved layer followed by SD textures in archive order", async () => {
    const { initTextures } = await import("../web/render/render/textures/setup.js");
    let depth;
    const gl = {
        activeTexture() {}, createTexture() {}, bindTexture() {}, bindSampler() {},
        createSampler() {}, samplerParameteri() {}, getExtension() { return null; },
        texStorage3D(target, mips, format, width, height, layers) { depth = layers; },
    };
    const { textureIdIndexMap } = initTextures(gl, [0, 5, 17, 30], 128);
    assert.deepEqual([...textureIdIndexMap], [[0,1],[5,2],[17,3],[30,4]]);
    assert.equal(depth, 5);
    assert.equal(initTextures(gl, undefined, 128).textureIdIndexMap.size, 0);
    assert.equal(depth, 256);
});

test("populated terrain returns static opaque and alpha ranges and isolates failed types", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const mesh = { vertices, faces: [0, 1, 2, 100, 2, 1, 0, 200], faceOpacities: { 0: 128 } };
    t.mock.method(NpcModelLoader.prototype, "getModel", async type => {
        if (type === 1) throw new Error("group unavailable");
        return {meshes: [{...mesh, materials: {}}], size: 1};
    });
    let message;
    globalThis.self = { postMessage: reply => { message = reply; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js?populated");
    await initCache();
    const plane = { heights: Array(4096).fill(0), colors: Array(4096).fill(null),
        floorTextures: {}, overlays: {}, renderFlags: {}, locations: [] };
    const payload = { scene: { square: [50, 50], planes: [plane] }, level: 0, layers: new Map(),
        heights: new Map(), textures: [], textureSize: 1, scrollingLayers: new Set(), npcTypes: [1, 2] };
    await self.onmessage({ data: { id: 1, operation: "load", payload: {loader: "terrain", input: payload} } });
    assert.equal(message.error, undefined);
    const models = message.result.npcModels;
    assert.equal(models.get(1).error, "group unavailable");
    const { geometry, opaqueEnd } = models.get(2);
    const original = actorGeometry([mesh]);
    assert.equal(opaqueEnd, 27);
    assert.deepEqual(geometry.slice(0, opaqueEnd), original.slice(27));
    assert.deepEqual(geometry.slice(opaqueEnd), original.slice(0, 27));
    // The live worker receives compact observer snapshots, including removals.
    await self.onmessage({data: {id: 2, operation: "setNpcInstances", payload: [
        {id: 17, type: 2, level: 0, x: 3201, z: 3201},
    ]}});
    await self.onmessage({data: {id: 3, operation: "load", payload: {loader: "terrain", input: payload}}});
    assert.deepEqual(message.result.npcModels.get(1), {skipped: true});
    assert.equal(message.result.npcModels.get(2).opaqueEnd, 27);
    await self.onmessage({data: {id: 4, operation: "setNpcInstances", payload: []}});
    await self.onmessage({data: {id: 5, operation: "load", payload: {loader: "terrain", input: payload}}});
    assert.deepEqual(message.result.npcModels.get(2), {skipped: true});

});

test("NPC alpha draws sort original face priorities, include texture alpha and preserve ties", async () => {
    const {buildNpcGeometry} = await import("../web/render/buffer/SceneBuffer.js");
    const mesh = {
        vertices: [], faces: [], facePriorities: [9, 2, 8, 7, 8, 0],
        faceOpacities: {0: 128, 3: 128, 4: 128, 5: 0},
        materials: {1: [17, 3, 4, 5], 2: [18, 6, 7, 8]},
    };
    for (let i = 0; i < 6; i++) {
        mesh.vertices.push(i * 128, 0, 0, i * 128, -128, 0, i * 128, 0, 128);
        mesh.faces.push(i * 3, i * 3 + 1, i * 3 + 2, 100);
    }
    const layers = new Map([[17, 1], [18, 2]]);
    const pose = {...mesh, faceOpacities: {...mesh.faceOpacities, 1: 64}};
    for (const [sample, end, expected] of [
        [mesh, 27, [1, 3, 2, 4, 0]], [pose, 0, [1, 3, 2, 4, 0]],
    ]) {
        const {geometry, opaqueEnd} = buildNpcGeometry([sample], undefined, {layers, restMeshes: [mesh]}, new Set([18]));
        assert.equal(opaqueEnd, end);
        assert.deepEqual(Array.from(geometry).filter((_, i) => i % 27 === 0), expected);
    }
});
