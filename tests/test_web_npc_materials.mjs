import assert from "node:assert/strict";
import test from "node:test";
import { actorGeometry } from "../web/scene_geometry.js";

test("NPC bind, walking poses and action geometry share the scene texture layer and UVs", async t => {
    const vertices = [0, 0, 0, 128, 0, 0, 0, -128, 0];
    const mesh = { vertices, faces: [0, 1, 2, 200], materials: { 0: [17, 0, 1, 2] } };
    const model = { meshes: [mesh], animated: true, textures: { 17: "/////w==" }, textureScrolls: { 17: [0, -2] } };
    const walk = { durations: [20], poses: [[vertices.map(v => v * 2)]] };
    t.mock.method(globalThis, "fetch", async url => Response.json(url.endsWith("/animations.json") ? { walk } : model));
    let reply;
    globalThis.self = { postMessage: message => { reply = message; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/scene_worker.js");
    async function request(operation, payload) {
        await self.onmessage({ data: {id: 1, operation, payload} });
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
        const geometry = bind.geometry ?? await request("npc-geometry", {actor, layers});
        assert.deepEqual(geometry, reference);
        for (const evicted of [false, true]) {
            if (evicted) await request("forget-actor", actor);
            await request("npc-animations", {actor, type, layers});
            const [[, posed]] = await request("npc-poses", {actor, name: "walk", indices: [0]});
            assert.deepEqual(material(posed), material(reference));
            assert.notDeepEqual(posed, reference);
        }
    }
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
