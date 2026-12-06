import assert from "node:assert/strict";
import test from "node:test";
import { NpcPoseJob } from "../web/game/worker/NpcPoseJob.js";
import { runWithSparseRetry } from "../web/game/worker/SparseRetry.js";

test("a cancelled scene pass yields its worker to NPC poses", async () => {
    const state = {
        scenePasses: 0,
        actors: new Map([[1, {}]]),
        npcAnimLoader: { loadSequenceFrame: async () => ({}), getFrameGeometry: async () => ({geometry: new Float32Array(3), opaqueEnd: 3}) },
    };
    const job = new NpcPoseJob(state);
    const payload = { actor: 1, type: 2790, indices: [0], frameIds: [42] };
    const controller = new AbortController();
    const build = Promise.withResolvers();
    const pass = runWithSparseRetry(state, () => build.promise, controller.signal);
    assert.deepEqual(await job.load(payload), { busy: true });
    controller.abort();
    build.resolve();
    await assert.rejects(pass, { name: "AbortError" });
    assert.equal(state.scenePasses, 0);
    const [frame] = await job.load(payload);
    assert.equal(frame[0], 0);
});

test("a cold pose loads its frame before the model and waits for textured material layers", async () => {
    const events = [];
    const model = {meshes: [{materials: {0: [8]}}]};
    const job = new NpcPoseJob({
        actors: new Map(),
        async readNpcModel() { events.push("model"); return model; },
        npcAnimLoader: {
            async loadSequenceFrame(id) { events.push("frame"); return {id}; },
            async getFrameGeometry(model, id, skeletalId, loaded) {
                assert.equal(loaded.id, id);
                assert.equal(model.layers.get(8), 2);
                events.push("geometry");
                return {geometry: new Float32Array(27), opaqueEnd: 27};
            },
        },
    });
    const input = {actor: 1, type: 488, indices: [0], frameIds: [42]};
    assert.deepEqual(await job.load({...input, requireUntextured: true}), {needsMaterials: true});
    assert.deepEqual(events, ["frame", "model"]);
    const [[index, geometry]] = await job.load({...input, layers: new Map([[8, 2]])});
    assert.equal(index, 0);
    assert.equal(geometry.length, 27);
    assert.deepEqual(events, ["frame", "model", "frame", "geometry"]);
});
