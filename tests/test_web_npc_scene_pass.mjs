import assert from "node:assert/strict";
import test from "node:test";
import { NpcPoseJob } from "../web/game/worker/NpcPoseJob.js";
import { runWithSparseRetry } from "../web/game/worker/SparseRetry.js";

test("a cancelled scene pass yields its worker to NPC poses", async () => {
    const state = {
        scenePasses: 0,
        actors: new Map([[1, {}]]),
        npcAnimLoader: { getFrameGeometry: async () => new Float32Array(3) },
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
