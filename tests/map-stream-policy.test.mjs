import test from "node:test";
import assert from "node:assert/strict";
import { MapManager } from "../web/game/MapManager.js";
import { RenderDataWorkerPool } from "../web/game/worker/RenderDataWorkerPool.js";
import { applyReadyStreamGenerationBatch, queueStreamMapData } from "../web/render/render/streaming.js";

const turn = () => new Promise(resolve => setImmediate(resolve));
const position = {x: 3212, z: 3232};
function fixture(options = {}) {
    const pending = [], released = [];
    const manager = new MapManager(undefined, {
        signal: new AbortController().signal, clientState: {baseX: 3176, baseY: 3176},
        hasTerrain: (x, z) => z === 50 && x >= 49 && x <= 51,
        readSquare(x, z, required, signal) {
            const read = Promise.withResolvers();
            pending.push({x, signal, finish: () => read.resolve({square: [x, z]})});
            return read.promise;
        },
        installSquare(key) { manager.addMap(key, {key, bytes: 100}); },
        releaseMesh(mesh) { released.push(mesh.key); }, onDraw() {}, ...options,
    });
    manager.update(position, false, 3260, 3232, 60);
    return {manager, pending, released};
}

test("the head gates ready uploads, then required wins over camera-favoured optional scenery", async () => {
    const {manager, pending} = fixture();
    assert.deepEqual(pending.map(p => p.x), [50, 49, 51]);
    const host = {mapManager: manager, pendingStreamMapsByGeneration: new Map(), scheduleDraw() {}, createBuffer() { return {}; }, writeBuffer() {}};
    const installed = [];
    for (const x of [51, 49]) {
        void queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)},
            () => true, (x << 8) | 50, () => installed.push(x));
    }
    assert.equal(applyReadyStreamGenerationBatch(host), 0);
    pending[0].finish();
    await turn();
    while (host.pendingStreamMapsByGeneration.size) applyReadyStreamGenerationBatch(host);
    assert.deepEqual(installed, [49, 51]);
    pending[1].finish();
    await turn();
    assert.ok(manager.isSceneReady());
    manager.setStreamingPolicy({waitForVisible: true});
    manager.update(position, false, 3200, 3232, 60);
    assert.ok(manager.isWaitingForFullScene());
    assert.equal(manager.streamPriority("51,50"), "requiredVisible");
    assert.equal(manager.gridRevision, 1);
    pending[2].finish();
    await turn();
    assert.ok(manager.isSceneReady());
    assert.equal(pending.length, 3);
    manager.dispose();
});

test("a stale snapshot retries only its key and a compatible carried square publishes once", async () => {
    const {manager, pending} = fixture();
    manager.clientState.baseX += 8;
    manager.update(position, false, 3200, 3232, 60);
    manager.refreshGrid("50,50");
    await turn();
    assert.deepEqual(pending.map(p => p.signal.aborted), [true, false, false, false]);
    pending.slice(0, 3).forEach(p => p.finish());
    await turn();
    assert.equal(manager.terrain.has("50,50"), false);
    assert.equal(manager.isSceneReady(), false);
    pending[3].finish();
    await turn();
    assert.ok(manager.isSceneReady());
    assert.equal(manager.gridRevision, 2);
    manager.dispose();
});

test("affinity worker rechecks priorities after movement without migrating work", async () => {
    const blocker = Promise.withResolvers(), calls = [];
    const pool = new RenderDataWorkerPool(2, new AbortController().signal, () => ({
        request(op, {input}) { calls.push([this, input.square[0]]); return blocker.promise; },
        dispose() {},
    }));
    let moving = "offscreen";
    const jobs = [pool.queueLoad("map", {square: [50, 50]}),
        pool.queueLoad("map", {square: [52, 50]}, undefined, () => "optional"),
        pool.queueLoad("map", {square: [54, 50]}, undefined, () => moving)];
    moving = "near";
    blocker.resolve();
    await Promise.all(jobs);
    assert.deepEqual(calls.map(row => row[1]), [50, 54, 52]);
    assert.ok(calls.every(row => row[0] === pool.workers[0].worker));
    pool.terminate();
});

test("a same-focus reduction retains ready meshes until reuse or expiry with single disposal", async () => {
    const {manager, released} = fixture({
        hasTerrain: (x, z) => z === 50 && x >= 48 && x <= 51,
        readSquare: (x, z) => ({square: [x, z]}),
    });
    await turn();
    const update = (range, until) => manager.update(position, false, 3212, 3232, range, until);
    const original = manager.terrain.get("48,50");
    assert.ok(original);
    update(25, Infinity);
    assert.deepEqual([...manager.retainedScenery], ["48,50"]);
    update(60, Infinity);
    assert.equal(manager.terrain.get("48,50"), original);
    update(25, Infinity);
    update(25, 0);
    assert.deepEqual(released, ["48,50"]);
    assert.equal(manager.terrainBytes, 300);
    manager.dispose();
    assert.equal(new Set(released).size, 4);
    assert.equal(manager.terrainBytes, 0);
});

test("memory trim drains a previously visible job and resumes one preload after readiness", async () => {
    const {manager, pending, released} = fixture();
    manager.setStreamingPolicy({retainOffscreen: false, preloadOffscreen: false});
    manager.update(position);
    pending[2].finish();
    await turn();
    assert.deepEqual(released, []);
    pending[0].finish();
    pending[1].finish();
    await turn();
    assert.deepEqual(released, ["51,50"]);
    assert.equal(pending.length, 3);
    manager.setStreamingPolicy(undefined);
    manager.update(position);
    assert.equal(pending.length, 4);
    assert.equal(pending[3].x, 51);
    manager.update({...position, x: 3213});
    assert.equal(pending.length, 4);
    manager.dispose();
});

test("a deck streams around the projected root tile and an instance exit reanchors without stale work", async () => {
    const {manager, pending} = fixture({hasTerrain: (x, z) => z === 50 && [49,50,51,60].includes(x)});
    manager.update({x: 3850, z: 3232, streamAroundPlayer: true});
    assert.equal(manager.windowKey, "60,50");
    assert.equal(manager.usingSceneBaseStreaming, false);
    assert.ok(pending.slice(0, 3).every(p => p.signal.aborted));
    manager.suspend();
    assert.ok(pending[3].signal.aborted);
    manager.update(position);
    pending.forEach(p => p.finish());
    await turn();
    assert.ok(manager.isSceneReady());
    assert.equal(manager.windowKey, "50,50");
    assert.equal(manager.usingSceneBaseStreaming, true);
    assert.ok(!manager.terrain.has("60,50"));
    manager.dispose();
});

test("only current map retries can wake the renderer and teardown releases their timers", t => {
    const timers = new Set();
    t.mock.method(globalThis, "setTimeout", (callback, delay) => {
        const timer = {callback, delay};
        timers.add(timer);
        return timer;
    });
    t.mock.method(globalThis, "clearTimeout", timer => timers.delete(timer));
    t.mock.method(console, "warn", () => {});
    for (const close of ["suspend", "dispose"]) {
        let draws = 0;
        const {manager} = fixture({onDraw() { draws++; }});
        manager.deferFailedMapLoad("49,50", new Error("retry"));
        const [old] = timers;
        assert.equal(old.delay, 250);
        manager.deferFailedMapLoad("49,50", new Error("retry again"));
        manager.deferFailedMapLoad("50,50", new Error("different square"));
        manager.cancelObsoleteSceneBuilds(new Set(["49,50"]));
        assert.equal(timers.size, 1);
        const [current] = timers;
        assert.equal(current.delay, 500);
        const before = draws;
        old.callback();
        assert.equal(draws, before);
        timers.delete(current);
        current.callback();
        assert.equal(draws, before + 1);
        manager.deferFailedMapLoad("49,50", new Error("last retry"));
        const [last] = timers;
        manager[close]();
        assert.equal(timers.size, 0);
        assert.equal(manager.mapLoadFailures.size, 0);
        last.callback();
        assert.equal(draws, before + 1);
    }
});
