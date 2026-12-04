import assert from "node:assert/strict";
import { test } from "node:test";
import { sceneUploadQueue } from "../web/scene.js";
import { createSceneStreaming } from "../web/scene_streaming.js";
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
