import { test } from "node:test";
import assert from "node:assert/strict";
import { buffers, PageProbe, WorkerProbe } from "../tools/browser_probe.mjs";
import { createMapSquareCache } from "../web/game/worker/MapSquareCache.js";
import { MapManager } from "../web/game/MapManager.js";
import { RenderDataWorkerPool } from "../web/game/worker/RenderDataWorkerPool.js";

test("disabled import leaves the page untouched and worker messages unchanged", async t => {
    assert.equal(globalThis.sceneProbe, undefined);
    const messages = [];
    globalThis.Worker = class {
        postMessage(message) {
            messages.push(message);
            queueMicrotask(() => this.onmessage({data: {id: message.id, result: 42}}));
        }
        terminate() {}
    };
    t.after(() => delete globalThis.Worker);
    const pool = new RenderDataWorkerPool(1, new AbortController().signal);
    const input = {square: [50, 50]};
    assert.equal(await pool.queueLoad("square", input), 42);
    assert.deepEqual(messages, [{id: 1, operation: "load", payload: {loader: "square", input}}]);
    pool.terminate();
});

test("aliases, shared backing and transfer lists count once without detaching", () => {
    const vertices = new Uint8Array(32);
    const shared = new SharedArrayBuffer(20);
    const data = {vertices, other: vertices.subarray(4), shared, chunk: new Int8Array(shared)};
    assert.deepEqual(buffers(data), {cloned: 32, shared: 20, moved: 0, transferCount: 0});
    assert.deepEqual(buffers(data, [vertices.buffer]), {cloned: 0, shared: 20, moved: 32, transferCount: 1});
    assert.equal(vertices.length, 32);
});

test("installed, masked, held, hidden, invalid and stale frames cannot complete a grid", t => {
    const events = [];
    const probe = globalThis.sceneProbe = new PageProbe(e => events.push(e));
    globalThis.document = {hidden: false};
    t.after(() => { delete globalThis.document; delete globalThis.sceneProbe; });
    const key = "50,50";
    const m = new MapManager(undefined, {signal: new AbortController().signal});
    m.gridRevision = 1;
    m.windowKey = key;
    m.targetMapKeys.add(key);
    const source = {locRevision: 0};
    m.activeSquares.set(key, source);
    m.terrain.set(key, {});
    probe.grid(m, false);
    probe.publish(m);
    const draw = (held = false, masked = false) => probe.draw(m, true, held, masked, false, 0,
        {orbit: {distance: 10}, getCameraAngles: () => ({yaw: 1, pitch: 2})}, {x: 3202, z: 3210});
    draw(true);
    draw(false, true);
    document.hidden = true;
    draw();
    document.hidden = false;
    m.invalidMapIds.add(key);
    draw();
    m.invalidMapIds.clear();
    source.locRevision = 1;
    draw();
    source.locRevision = 0;
    m.gridTransitionPending = true;
    draw();
    assert.equal(events.filter(e => e.type === "viewDraw").length, 0);
    m.gridTransitionPending = false;
    draw();
    draw();
    assert.deepEqual(events.map(e => e.type), ["grid", "publish", "playerDraw", "viewDraw"]);
    assert.deepEqual(events[0].resident, [key]);
});

test("disabled and failing storage remain nonfatal, with distinct outcomes", async t => {
    const probe = globalThis.sceneProbe = new WorkerProbe();
    t.after(() => delete globalThis.sceneProbe);
    probe.receive(1, "load");
    for (const storage of [null, {open() { throw new Error("unavailable"); }}]) {
        const cache = createMapSquareCache(storage);
        assert.equal(await cache.readSquare("terrain:test"), undefined);
        await cache.writeSquare("terrain:test", {});
    }
    const {counts} = probe.reply(1);
    assert.equal(counts["mesh.disabled"], 2);
    assert.equal(counts["mesh.readFailed"], 1);
    assert.equal(counts["mesh.writeFailed"], 1);
    assert.equal(counts["mesh.committed"], undefined);
});

test("failed pinned dispatch cannot borrow a later direct worker send", async t => {
    const events = [], workers = [];
    globalThis.sceneProbe = new PageProbe(e => events.push(e));
    globalThis.Worker = class {
        constructor() { workers.push(this); }
        postMessage({id}) { queueMicrotask(() => this.onmessage({data: {id, result: 1}})); }
        terminate() {}
    };
    const pool = new RenderDataWorkerPool(3, new AbortController().signal);
    t.after(() => { pool.terminate(); delete globalThis.Worker; delete globalThis.sceneProbe; });
    workers[1].onerror({message: "controlled worker failure"});
    const failed = pool.queueLoad("map", {square: [50, 50]});
    const vars = pool.setVars({});
    await assert.rejects(failed, /controlled worker failure/);
    await vars;
    await Promise.all([[50, 53], [49, 54]].map(square =>
        assert.rejects(pool.queueLoad("map", {square}), /controlled worker failure/)));
    await pool.queueLoad("map", {square: [50, 49]});
    const of = type => events.filter(e => e.type === type);
    assert.deepEqual(of("send").map(e => e.op), ["setVars", "map"]);
    assert.deepEqual(of("reply").map(e => e.id), of("send").map(e => e.id));
    const queued = of("queue").map(e => e.id);
    assert.deepEqual(of("queueEnd").map(e => e.id), queued.slice(0, 3));
    assert.ok(of("queueEnd").every(e => e.reason === "dispatch without send"));
    assert.equal(of("send")[1].id, queued[3]);
    assert.ok(!queued.includes(of("send")[0].id));
});

test("source retry, mesh, cancellation and late reply keep one request identity", () => {
    const events = [], probe = new PageProbe(e => events.push(e)), worker = {};
    const signal = new AbortController().signal, key = "1,2";
    const manager = new MapManager(undefined, {signal});
    probe.request(manager, key, signal, {}, "stream");
    for (const [i, loader] of ["square", "square", "terrain"].entries()) {
        const job = {loader, signal, input: {square: [1, 2]}};
        probe.queue(job, 0);
        if (!i) { probe.cancel(job, "aborted"); continue; }
        probe.dispatch(job);
        probe.send(worker, i, "load", job);
        probe.reply(worker, i, {}, {}, i === 2);
    }
    const queue = events.filter(e => e.type === "queue");
    assert.deepEqual(queue.map(e => e.attempt), [1, 2, 1]);
    assert.ok(queue.every(e => e.parent === events[0].id));
    assert.equal(events.at(-1).late, true);
    assert.equal(events.at(-1).id, queue[2].id);
});

test("first blocked upload records the real head once and samples live priority at dispatch and install", () => {
    const events = [], probe = new PageProbe(e => events.push(e));
    const manager = new MapManager(null, {});
    const worker = {}, signal = new AbortController().signal, data = {};
    const blocker = {}, key = "49,50";
    manager.windowKey = "50,50";
    manager.loadingMapIds.set(manager.windowKey, blocker);
    probe.owners.set(blocker, 99);
    manager.visibleKeys = new Set([key]);
    probe.request(manager, key, signal, {}, "stream");
    const job = {loader: "map", signal, input: {square: [49, 50]}};
    probe.queue(job, 1);
    manager.nearKeys = new Set([key]);
    probe.dispatch(job);
    probe.send(worker, 1, "load", job);
    probe.reply(worker, 1, data, {}, false);
    const pending = [{data}];
    for (let i = 0; i < 5; i++) probe.blocked(manager, pending, (50 << 8) | 50);
    manager.foreground = [{key}];
    probe.install(data, {}, signal, key);
    const blocks = events.filter(e => e.type === "uploadBlocked");
    assert.equal(blocks.length, 1);
    assert.equal(blocks[0].blocker, 99);
    assert.equal(blocks[0].player, true);
    assert.deepEqual(events.filter(e => e.effective).map(e => e.effective), ["optional", "optional", "near", "head"]);
});

test("map retries retain timer and active groups and only aggregate the frozen edits", () => {
    const events = [], probe = new PageProbe(e => events.push(e));
    const key = "50,50", signal = new AbortController().signal;
    const renderer = {pendingLocReloadMaps: new Map([[key, {group: "door", revision: 4}]])};
    const manager = new MapManager(null, {client: {worldRenderer: renderer}, getLocRevision: () => 7});
    renderer.activeLocReloads = new Map();
    renderer.activeLocReloads.set(key, {group: "full", groups: 3});
    manager.terrain.set(key, {});
    probe.request(manager, key, signal, {}, "stream");
    const local = {extraLocs: [], locOverrides: [], locAnimationOverrides: []};
    const input = {square: [50, 50], pendingChange: true, locUpdates: local,
        sceneLocUpdates: {...local, extraLocs: [{x: 3199, locId: 12345}]}};
    const job = {loader: "map", signal, input};
    probe.queue(job, 0);
    renderer.pendingLocReloadMaps.clear();
    renderer.activeLocReloads.clear();
    probe.queue({...job}, 0);
    probe.queue({...job, input: {...input, pendingChange: false}}, 0);
    const [first, retry, fresh] = events.slice(1);
    assert.equal(events[0].revision, 7);
    assert.deepEqual(first.snapshot, {timer: "door", timerRevision: 4, active: "mixed", pending: true,
        resident: true, local: [0, 0, 0], padded: [1, 0, 0]});
    assert.deepEqual(retry.snapshot, first.snapshot);
    assert.equal(retry.attempt, 2);
    assert.equal(fresh.snapshot.timer, "none");
    assert.equal(fresh.snapshot.active, "none");
    assert.ok(!JSON.stringify(events).includes("locId"));
    probe.cancel(job, "aborted");
    assert.equal(events.at(-1).parent, events[0].id);
});

test("within-job model reuse is distinct from first-access hits and does not retain IDs in replies", () => {
    const probe = new WorkerProbe(), cache = {probeLayer: "model", entries: new Map(), pending: new Map()};
    probe.receive(1, "load");
    probe.group(cache, 5);
    cache.entries.set(5, {});
    probe.group(cache, 5);
    probe.span("geometry");
    const first = probe.reply(1, undefined, true);
    assert.deepEqual(first.counts, {"model.miss": 1, "model.firstMiss": 1, "model.hit": 1, "geometry.started": 1});
    assert.equal(first.models, undefined);
    probe.receive(2, "load");
    probe.group(cache, 5);
    cache.pending.set(6, true);
    probe.group(cache, 6);
    for (let id = 7; id < 4200; id++) probe.group(cache, id);
    const {counts} = probe.reply(2);
    assert.equal(counts["model.firstHit"], 1);
    assert.equal(counts["model.firstPending"], 1);
    assert.equal(counts["model.firstMiss"], 4094);
    assert.equal(counts["model.truncated"], 1);
});
