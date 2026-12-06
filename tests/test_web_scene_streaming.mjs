import assert from "node:assert/strict";
import { test } from "node:test";
import { sceneUploadQueue } from "../web/scene.js";
import { sceneWorkerPool } from "../web/scene_worker_pool.js";

test("aborting one square sends its cancellation without stopping the worker", async t => {
    const messages = [];
    let worker;
    const originalWorker = globalThis.Worker;
    globalThis.Worker = class {
        constructor() { worker = this; }
        postMessage(message) { messages.push(message); }
        terminate() {}
    };
    t.after(() => {
        if (originalWorker === undefined) delete globalThis.Worker;
        else globalThis.Worker = originalWorker;
    });
    const pool = sceneWorkerPool(new AbortController().signal, 1);
    const controller = new AbortController();
    const stale = pool.request("square", { url: "/first" }, controller.signal);
    controller.abort();
    await assert.rejects(stale, { name: "AbortError" });
    assert.deepEqual(messages[1], { id: messages[0].id, operation: "cancel" });

    const next = pool.request("square", { url: "/next" });
    worker.onmessage({ data: { id: messages[0].id, error: "late reply" } });
    worker.onmessage({ data: { id: messages[2].id, result: "ready" } });
    assert.equal(await next, "ready");
    pool.dispose();
});

test("visible NPC uploads can pass terrain work without starving it", async () => {
    const frames = [];
    const uploads = sceneUploadQueue(callback => frames.push(callback), () => {});
    const order = [];
    const terrain = uploads.next().then(() => order.push("terrain"));
    const npc = uploads.next(true).then(() => order.push("npc"));
    const nextNpc = uploads.next(true).then(() => order.push("next npc"));
    while (frames.length) frames.shift()();
    await Promise.all([terrain, npc, nextNpc]);
    assert.deepEqual(order, ["npc", "terrain", "next npc"]);
});

test("a pose reserves the first available worker when every worker has pending work", async () => {
    const jobs = [];
    let nextWorker = 0;
    const pool = sceneWorkerPool(new AbortController().signal, 3, () => {
        const id = nextWorker++;
        return {
            request(operation) {
                const job = Promise.withResolvers();
                jobs.push({ id, operation, resolve: job.resolve });
                return job.promise;
            },
            dispose() {},
        };
    });

    const terrain = [pool.request("terrain"), pool.request("terrain")];
    const model = pool.request("npc", { actor: 5 });
    const poses = pool.request("npc-poses", { actor: 5 });
    assert.equal(pool.mapWorkerCount, 2);
    assert.deepEqual(jobs.map(({ id, operation }) => [id, operation]), [
        [0, "terrain"], [1, "terrain"], [2, "npc"], [0, "npc-poses"],
    ]);
    jobs[2].resolve();
    jobs[3].resolve();
    await Promise.all([model, poses]);
    jobs[0].resolve();
    jobs[1].resolve();
    await Promise.all(terrain);
    pool.dispose();
});

test("single-worker browsers still build terrain and actors", async () => {
    const jobs = [];
    const pool = sceneWorkerPool(new AbortController().signal, 1, () => ({
        async request(operation) { jobs.push(operation); },
        dispose() {},
    }));
    assert.equal(pool.mapWorkerCount, 1);
    await pool.request("terrain");
    await pool.request("npc", { actor: 7 });
    await pool.request("forget-actor", 7);
    assert.deepEqual(jobs, ["terrain", "npc", "forget-actor"]);
    pool.dispose();
});

test("two poses can run concurrently for one actor while additional poses report busy", async () => {
    const jobs = [];
    const pool = sceneWorkerPool(new AbortController().signal, 4, () => {
        const worker = jobs.length;
        jobs.push([]);
        return { async request(operation) { jobs[worker].push(operation); }, dispose() {} };
    });
    await Promise.all([pool.request("npc", { actor: 1 }), pool.request("npc", { actor: 2 })]);
    const first = pool.request("npc-poses", { actor: 1 });
    const second = pool.request("npc-poses", { actor: 1 });
    assert.deepEqual(await pool.request("npc-poses", {actor: 2}), {busy: true});
    assert.equal(pool.poseConcurrency, 2);
    assert.equal(pool.mapWorkerCount, 2);
    await Promise.all([first, second]);
    assert.deepEqual(jobs, [["npc-poses"], ["npc-poses"], ["npc"], ["npc"]]);
    pool.dispose();
});
