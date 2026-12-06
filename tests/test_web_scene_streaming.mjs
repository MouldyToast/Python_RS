import assert from "node:assert/strict";
import { test } from "node:test";
import { sceneUploadQueue } from "../web/scene.js";
import { createSceneStreaming, loadMap } from "../web/scene_streaming.js";
import { sceneWorkerPool } from "../web/scene_worker_pool.js";

test("a new map window aborts obsolete downloads and installs the latest window", async () => {
    const staleRequests = [];
    const installed = [];
    const lastInstall = Promise.withResolvers();
    const finishing = Promise.withResolvers();
    const streaming = createSceneStreaming({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        readSquare(mx, mz, required, signal) {
            if (mx < 60) {
                staleRequests.push(signal);
                return new Promise((resolve, reject) => {
                    signal.addEventListener("abort", () => reject(signal.reason), { once: true });
                });
            }
            return Promise.resolve({ square: [mx, mz] });
        },
        async installSquare(key) {
            installed.push(key);
            if (installed.length === 9) {
                lastInstall.resolve();
                await finishing.promise;
            }
        },
        releaseMesh() {},
        onDraw() {},
    });

    streaming.streamWindow({ x: 51 * 64, z: 50 * 64 });
    assert.ok(staleRequests.length);
    streaming.streamWindow({ x: 65 * 64 + 32, z: 65 * 64 + 32 });
    let ready = false;
    const windowReady = streaming.initialWindowReady.then(() => { ready = true; });
    await lastInstall.promise;
    assert.equal(ready, false);
    finishing.resolve();
    await windowReady;
    assert.ok(staleRequests.every(signal => signal.aborted));
    assert.equal(installed[0], "65,65");
    assert.equal(installed.length, 9);
    streaming.dispose();
});

test("near squares finish login while farther squares are still downloading", async () => {
    const near = new Set(["49,49", "49,50", "50,49", "50,50"]);
    const reads = [];
    const installed = new Set();
    const far = Promise.withResolvers();
    const farInstalled = Promise.withResolvers();
    const streaming = createSceneStreaming({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare(mx, mz) {
            const key = `${mx},${mz}`;
            reads.push(key);
            if (!near.has(key)) await far.promise;
            return { square: [mx, mz] };
        },
        installSquare(key) { installed.add(key); },
        releaseMesh() {},
        onDraw() { if (installed.size === 9) farInstalled.resolve(); },
    });

    streaming.streamWindow({ x: 50 * 64 + 8, z: 50 * 64 + 8 });
    assert.equal(await streaming.initialWindowReady, true);
    assert.deepEqual(installed, near);
    assert.deepEqual(new Set(reads.slice(0, 3)), new Set(["49,49", "49,50", "50,49"]));
    far.resolve();
    await farInstalled.promise;
    assert.equal(installed.size, 9);
    streaming.dispose();
});

test("a failed player square build cannot report the starting terrain ready", async t => {
    t.mock.method(console, "warn", () => {});
    const streaming = createSceneStreaming({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare() {},
        async installSquare() { throw new Error("Could not build terrain"); },
        releaseMesh() {},
        onDraw() {},
    });
    streaming.streamWindow({ x: 50 * 64, z: 50 * 64 });
    assert.equal(await streaming.initialWindowReady, false);
    streaming.dispose();
});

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

test("a failed required neighbor keeps a resident player square from satisfying login", async t => {
    t.mock.method(console, "warn", () => {});
    const streaming = createSceneStreaming({ square: [50, 50] }, {
        signal: new AbortController().signal,
        parallelism: 2,
        async readSquare(mx, mz) { return {square: [mx, mz]}; },
        async installSquare(key) {
            if (key === "49,50") throw new Error("GPU upload failed");
            streaming.setMesh(key, {bytes: 0});
        },
        releaseMesh() {}, onDraw() {},
    });
    streaming.streamWindow({x: 3208, z: 3208});
    assert.equal(await streaming.initialWindowReady, false);
    assert.ok(streaming.terrain.has("50,50"));
    streaming.dispose();
});

test("moving inside the start square updates the near group while login is pending", async () => {
    const blocked = [];
    const streaming = createSceneStreaming({ square: [50, 50] }, {
        signal: new AbortController().signal, parallelism: 2,
        async readSquare(mx, mz, required, signal) {
            if (mx === 49) {
                blocked.push(signal);
                await new Promise((_, reject) => signal.addEventListener("abort", () => reject(signal.reason)));
            }
            return {square: [mx, mz]};
        },
        async installSquare() {}, releaseMesh() {}, onDraw() {},
    });
    streaming.streamWindow({x: 3208, z: 3208});
    const previous = [...blocked];
    streaming.streamWindow({x: 3256, z: 3208});
    assert.ok(previous.length && previous.every(signal => signal.aborted));
    assert.equal(await streaming.initialWindowReady, true);
    streaming.dispose();
});

test("map worker errors retry and obsolete windows cancel deferred work", async t => {
    t.mock.method(console, "warn", () => {});
    let attempts = 0;
    const controller = new AbortController();
    assert.equal(await loadMap(async () => {
        if (!attempts++) throw new Error("Temporary worker failure");
        return "built";
    }, controller.signal), "built");
    assert.equal(attempts, 2);
    const pending = loadMap(async () => { throw new Error("Temporary worker failure"); }, controller.signal);
    await Promise.resolve();
    controller.abort();
    await assert.rejects(pending, {name: "AbortError"});
});
