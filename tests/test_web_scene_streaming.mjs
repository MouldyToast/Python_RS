import assert from "node:assert/strict";
import { test } from "node:test";
import { receiveUpdate } from "../web/game/movement/PlayerMovementSync.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { render } from "../web/render/render/frame/render.js";
import { sceneUploadQueue } from "../web/scene.js";
import { RenderDataWorkerPool } from "../web/game/worker/RenderDataWorkerPool.js";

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
    const pool = new RenderDataWorkerPool(1, new AbortController().signal);
    const controller = new AbortController();
    const stale = pool.queueLoad("square", { url: "/first" }, controller.signal);
    controller.abort();
    await assert.rejects(stale, { name: "AbortError" });
    assert.deepEqual(messages[1], { id: messages[0].id, operation: "cancelLoad" });

    const next = pool.queueLoad("square", { url: "/next" });
    assert.equal(messages.length, 2, "worker remains reserved during cancellation");
    worker.onmessage({ data: { id: messages[0].id, error: "late reply" } });
    await new Promise(resolve => setImmediate(resolve));
    worker.onmessage({ data: { id: messages[2].id, result: "ready" } });
    assert.equal(await next, "ready");
    pool.terminate();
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
    const pool = new RenderDataWorkerPool(3, new AbortController().signal, () => {
        const id = nextWorker++;
        return {
            request(op, args) {
                const operation = args?.loader ?? op;
                const job = Promise.withResolvers();
                jobs.push({ id, operation, resolve: job.resolve });
                return job.promise;
            },
            dispose() {},
        };
    });

    const terrain = [pool.queueLoad("terrain"), pool.queueLoad("terrain")];
    const model = pool.queueLoad("npc", { actor: 5 });
    const poses = pool.loadNpcPose({ actor: 5 });
    assert.equal(pool.size, 3);
    assert.deepEqual(jobs.map(({ id, operation }) => [id, operation]), [
        [0, "terrain"], [1, "terrain"], [2, "npc"], [0, "loadNpcPose"],
    ]);
    jobs[2].resolve();
    jobs[3].resolve();
    await Promise.all([model, poses]);
    jobs[0].resolve();
    jobs[1].resolve();
    await Promise.all(terrain);
    pool.terminate();
});

test("single-worker browsers still build terrain and actors", async () => {
    const jobs = [];
    const pool = new RenderDataWorkerPool(1, new AbortController().signal, () => ({
        async request(op, args) {
            jobs.push(args?.loader ?? op);
        },
        dispose() {},
    }));
    assert.equal(pool.size, 1);
    await pool.queueLoad("terrain");
    await pool.queueLoad("npc", { actor: 7 });
    await pool.queueLoad("forget-actor", 7);
    assert.deepEqual(jobs, ["terrain", "npc", "forget-actor"]);
    pool.terminate();
});

test("two poses can run concurrently for one actor while additional poses report busy", async () => {
    const jobs = [];
    const pool = new RenderDataWorkerPool(4, new AbortController().signal, () => {
        const worker = jobs.length;
        jobs.push([]);
        return { async request(op, args) { jobs[worker].push(args?.loader ?? op); }, dispose() {} };
    });
    await Promise.all([pool.queueLoad("npc", { actor: 1 }), pool.queueLoad("npc", { actor: 2 })]);
    const first = pool.loadNpcPose({ actor: 1 });
    const second = pool.loadNpcPose({ actor: 1 });
    assert.deepEqual(await pool.loadNpcPose({actor: 2}), {busy: true});
    assert.equal(pool.npcPoseConcurrency, 2);
    assert.equal(pool.size, 4);
    await Promise.all([first, second]);
    assert.deepEqual(jobs, [["npc", "loadNpcPose"], ["npc", "loadNpcPose"], [], []]);
    pool.terminate();
});

test("cache replacement cancels an old pose and its late reply cannot release a new reservation", async () => {
    const poses = [];
    const startup = [];
    const pool = new RenderDataWorkerPool(1, new AbortController().signal, () => ({
        request(method, payload) {
            if (method === "setPerformancePolicy" || method === "initCache") {
                startup.push([method, payload]);
                return Promise.resolve();
            }
            const pose = Promise.withResolvers();
            poses.push(pose);
            return pose.promise;
        },
        dispose() {},
    }));
    const old = pool.loadNpcPose({});
    await pool.initCache({});
    assert.deepEqual(startup.map(([method]) => method), ["setPerformancePolicy", "initCache"]);
    assert.ok(startup[0][1].sceneChunkMaxBytes > 0);
    assert.equal(await old, undefined);
    const fresh = pool.loadNpcPose({});
    poses[0].resolve("stale");
    await new Promise(resolve => setTimeout(resolve, 0));
    assert.deepEqual(await pool.loadNpcPose({}), {busy: true});
    poses[1].resolve("fresh");
    assert.equal(await fresh, "fresh");
    pool.terminate();
});

test("cancelling a queued map never dispatches it to a busy worker", async () => {
    const first = Promise.withResolvers();
    const calls = [];
    const pool = new RenderDataWorkerPool(1, new AbortController().signal, () => ({
        request(method, {input}) { calls.push(input); return first.promise; },
        dispose() {},
    }));
    const build = pool.queueLoad("terrain", 1);
    const controller = new AbortController();
    const queued = pool.queueLoad("terrain", 2, controller.signal);
    controller.abort();
    await assert.rejects(queued, {name: "AbortError"});
    first.resolve();
    await build;
    assert.deepEqual(calls, [1]);
    pool.terminate();
});

for (const loader of ["terrain", "map"]) test(`${loader} and loc updates share a worker while instances use the pool`, async () => {
    const jobs = [];
    const pool = new RenderDataWorkerPool(2, new AbortController().signal, () => {
        const worker = {};
        worker.request = (_operation, payload) => {
            const job = Promise.withResolvers();
            jobs.push({worker, input: payload.input, resolve: job.resolve});
            return job.promise;
        };
        worker.dispose = () => {};
        return worker;
    });
    const scene = {square: [50, 51]};
    const busy = pool.queueLoad(loader, loader === "map" ? {square: scene.square} : {scene});
    const refresh = pool.queueLoad("terrain", {scene, locUpdate: "loc"});
    assert.equal(jobs.length, 1);
    const instance = pool.queueLoad("terrain", {scene, locUpdate: "loc", instance: true});
    const adjacent = pool.queueLoad("terrain", {scene: {square: [50, 50]}});
    assert.notEqual(jobs[0].worker, jobs[1].worker);
    jobs[0].resolve();
    jobs[1].resolve();
    await Promise.all([busy, instance]);
    assert.equal(jobs[2].worker, jobs[0].worker);
    jobs[2].resolve();
    await refresh;
    assert.equal(jobs[3].worker, jobs[1].worker);
    jobs[3].resolve();
    await adjacent;
    pool.terminate();
});

test("a resident frame reads the synchronized player floor even with no valid picking view", () => {
    const scene = {};
    const renderer = Object.create(WebGLOsrsRenderer.prototype);
    renderer.osrsClient = {renderer: scene, setWorldMenuEntries() {}};
    renderer.forceResize = () => {};
    const endFrame = {endFrame() {}};
    const host = {renderer, uploadHost: {mapsToLoad: [], pendingStreamMapsByGeneration: new Map()}, spotAnimCache: endFrame,
        playerRenderer: endFrame, groundItems: endFrame, draw: (_, level) => level};
    let previous;
    for (const level of [1, 0, 1, 2, 0]) {
        scene.localPlayer = receiveUpdate(previous, {x: 3165, z: 3307, level}, 0, {});
        assert.notEqual(scene.localPlayer.path, previous?.path);
        renderer.interactionView = {rawPlane: previous?.level};
        assert.equal(renderer.getPlayerRawPlane(), level);
        renderer.clearSceneInteractions();
        assert.equal(render(host, 0), level);
        previous = scene.localPlayer;
    }
    scene.localPlayer = {...previous, level: 1, onWorldEntity: true};
    assert.equal(render(host, 0), 0);
});

test("overlap and recycled views invalidate pending deck hits once without dropping a new click", () => {
    const renderer = Object.create(WebGLOsrsRenderer.prototype);
    renderer.osrsClient = {setWorldMenuEntries() {}};
    let closes = 0;
    renderer.closeWorldMenu = () => closes++;
    const deck = {id: 7};
    const next = (view, hidden) => renderer.setInteractionView({
        placements: new Map([[7, {view, hidden}]]), deckSquares: hidden ? [] : [{worldViewId: 7}],
    });
    next(deck, false);
    renderer.pendingHover = renderer.pendingInteractionClick = {};
    next(deck, false);
    assert.equal(closes, 0);
    next(deck, true);
    assert.equal(renderer.pendingInteractionClick, undefined);
    assert.equal(renderer.pendingHover, undefined);
    assert.deepEqual(renderer.interactionView.deckSquares, []);
    next(deck, true);
    next(deck, false);
    assert.equal(closes, 1);
    const click = {};
    renderer.inputManager = {interaction: click, consumed: false, clearInteraction() { this.interaction = undefined; }};
    next({...deck}, false);
    assert.equal(renderer.inputManager.interaction, click);
    assert.equal(closes, 2);
});

test("invalidating a floor drops stale world input without clearing streamed maps", () => {
    const renderer = Object.create(WebGLOsrsRenderer.prototype);
    const maps = new Map([["49,51", {}]]);
    renderer.mapManager = {renderMeshes: maps};
    const pending = {};
    renderer.inputManager = {interaction: pending, clearInteraction() { this.interaction = undefined; }};
    renderer.osrsClient = {sceneGeometry: {}, setWorldMenuEntries(entries) { this.entries = entries; }};
    renderer.pendingInteractionClick = renderer.pendingHover = pending;
    renderer.interactionView = {rawPlane: 1};
    let closed = false;
    renderer.closeWorldMenu = () => { closed = true; };
    renderer.clearSceneInteractions();
    assert.ok(closed);
    assert.deepEqual(renderer.osrsClient.entries, []);
    assert.equal(renderer.pendingInteractionClick, undefined);
    assert.equal(renderer.pendingHover, undefined);
    assert.equal(renderer.inputManager.interaction, undefined);
    assert.equal(renderer.interactionView, undefined);
    assert.equal(renderer.osrsClient.sceneGeometry, undefined);
    assert.equal(renderer.mapManager.renderMeshes, maps);
    assert.equal(maps.size, 1);
});

test("pool startup releases earlier workers if a later worker fails to start", t => {
    const controller = new AbortController();
    const error = new Error("worker unavailable");
    let created = 0, disposed = 0;
    const originalWorker = globalThis.Worker;
    globalThis.Worker = class {
        constructor() {
            if (++created === 2) throw error;
        }
        terminate() { disposed++; }
    };
    t.after(() => {
        if (originalWorker === undefined) delete globalThis.Worker;
        else globalThis.Worker = originalWorker;
    });
    assert.throws(() => new RenderDataWorkerPool(3, controller.signal), cause => cause === error);
    assert.equal(created, 2);
    assert.equal(disposed, 1);
    controller.abort();
    assert.equal(disposed, 1);
});
