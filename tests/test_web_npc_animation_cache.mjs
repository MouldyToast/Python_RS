import assert from "node:assert/strict";
import { test } from "node:test";
import { createNpcPoseCache, trimInactiveNpcAnimations } from "../web/render/npc/AsyncNpcPoseCache.js";

function animation(actor, animationBytes = 1) {
    return { actor, animationBytes, animationReady: true, animationRequested: true };
}

test("leaving view keeps recent NPC animation data ready for a return", () => {
    const entry = animation(1);
    const entries = new Map([[100, entry]]);
    const forgotten = [];
    const forget = actor => forgotten.push(actor);

    trimInactiveNpcAnimations(entries, new Set(), forget);
    trimInactiveNpcAnimations(entries, new Set([100]), forget);

    assert.equal(entry.animationReady, true);
    assert.equal(entry.animationRequested, true);
    assert.deepEqual(forgotten, []);
});

test("inactive animation data is limited by estimated bytes and entry count", () => {
    const entries = new Map(Array.from({ length: 12 }, (_, index) => [index, animation(index)]));
    entries.set(12, animation(12, 17 * 1024 * 1024));
    entries.set(13, animation(13, 17 * 1024 * 1024));
    const forgotten = [];

    trimInactiveNpcAnimations(entries, new Set([0, 13]), actor => forgotten.push(actor));

    assert.deepEqual(forgotten, [12, 3, 2, 1]);
    assert.equal(entries.get(12).animationRequested, false);
    assert.equal(entries.get(4).animationReady, true);
    assert.equal(entries.get(0).animationReady, true);
    assert.equal(entries.get(13).animationReady, true);
});

test("repeated source poses share a GPU buffer while keeping their timeline slots", async () => {
    const track = { sequence: { frameIds: [100, 101, 100] }, poseIndices: [0, 1, 0], durations: [60, 80, 100], duration: 240,
        loopStart: 0, buffers: [], layouts: [] };
    const mesh = { actor: 1, count: 3, animationReady: true, animations: new Map([["idle", track]]) };
    const requests = [];
    const deleted = [];
    const published = [];
    const first = Promise.withResolvers();
    const cache = createNpcPoseCache({
        worker: {
            npcPoseConcurrency: 1,
            async loadNpcPose({ indices }) {
                requests.push(indices);
                return indices.map(index => [index, new Float32Array(3)]);
            },
        },
        nextUpload: async () => {},
        isActive: () => true,
        isVisible: () => true,
        getEntry: () => mesh,
        uploadPose: () => "gpu-buffer",
        releaseBuffer: buffer => deleted.push(buffer),
        onDraw() {},
        onPoseReady(owner, track, buffer, order) { published.push({owner, track, buffer, order}); first.resolve(); },
    });
    const actor = { type: 2854 };
    cache.queue(actor, mesh, "idle", track, { index: 2, next: 0, following: 1, blend: 0 }, 0);
    const other = { type: 2854, id: 2 };
    cache.queue(other, mesh, "idle", track, { index: 1, next: 0, following: 0 }, 0);
    await first.promise;
    assert.deepEqual(published, [{ owner: actor, track, buffer: "gpu-buffer", order: 3 }]);
    assert.ok(cache.markDisplayed(actor) > published[0].order);
    assert.deepEqual(requests, [[0]]);
    assert.equal(track.buffers[0], "gpu-buffer");
    assert.equal(cache.getResident("gpu-buffer")?.count, 3);
    cache.releaseEntry(mesh);
    assert.equal(cache.getResident("gpu-buffer")?.count, undefined);
    assert.deepEqual(deleted, ["gpu-buffer"]);
});

test("a completed worker can prepare the next queued frame before another scene draw", async () => {
    const track = { sequence: { frameIds: [100, 101] }, durations: [2, 2], buffers: [] };
    const mesh = { actor: 7, count: 3, animationReady: true };
    const frames = [];
    let finish;
    const ready = new Promise(resolve => { finish = resolve; });
    const cache = createNpcPoseCache({
        worker: {
            npcPoseConcurrency: 1,
            async loadNpcPose({indices, frameIds}) {
                frames.push(...frameIds);
                return [[indices[0], new Float32Array(3)]];
            },
        },
        isActive: () => true, isVisible: () => true, getEntry: () => mesh,
        uploadPose: () => ({}), releaseBuffer() {},
        onDraw() { if (track.buffers[1]) finish(); },
    });
    cache.queue({type: 2790}, mesh, "walk", track, {index: 0, next: 1, following: 0}, 0);
    await ready;
    assert.deepEqual(frames, [100, 101]);
});

test("the oldest waiting actor's current pose precedes younger demands and next-frame prefetch", async () => {
    const mesh = { actor: 1, count: 3, animationReady: true };
    const track = { sequence: { frameIds: [10, 11, 12, 13] }, durations: [1, 1, 1, 1], buffers: [] };
    const calls = [];
    const done = Promise.withResolvers();
    const cache = createNpcPoseCache({
        worker: { npcPoseConcurrency: 1, async loadNpcPose({indices}) {
            calls.push(indices[0]);
            return [[indices[0], new Float32Array(3)]];
        } },
        isActive: () => true, isVisible: () => true, getEntry: () => mesh,
        uploadPose: () => ({}), releaseBuffer() {},
        onDraw() { if (calls.length === 3) done.resolve(); },
    });
    cache.queue({type: 1}, mesh, "walk", track, {index: 0}, 100);
    cache.queue({type: 1}, mesh, "walk", track, {index: 3}, 50);
    await done.promise;
    assert.deepEqual(calls, [3, 0, 1]);
});

test("two completed frames cannot rewind a spawn's fallback before the next draw", async () => {
    const pending = new Map();
    const mesh = { actor: 1, count: 3, animationReady: true };
    const track = { sequence: { frameIds: [10, 11, 12] }, durations: [1, 1, 1], buffers: [] };
    const actor = { type: 2790, spawn: {} };
    const published = [];
    const started = Promise.withResolvers();
    const cache = createNpcPoseCache({
        worker: { npcPoseConcurrency: 2, loadNpcPose({indices: [index]}) {
            const job = Promise.withResolvers();
            pending.set(index, job);
            if (pending.size === 2) started.resolve();
            return job.promise;
        } },
        isActive: () => true, isVisible: () => true, getEntry: () => mesh,
        uploadPose: geometry => geometry, releaseBuffer() {}, onDraw() {},
        onPoseReady(owner, track, buffer) { published.push(buffer); },
    });
    cache.queue(actor, mesh, "idle", track, { index: 0 }, 0);
    await started.promise;
    cache.queue(actor, mesh, "idle", track, { index: 1 }, 1);
    cache.queue(actor, mesh, "idle", track, { index: 2 }, 2);
    const newer = new Float32Array([1]), older = new Float32Array([0]);
    pending.get(1).resolve([[1, newer]]);
    await Promise.resolve();
    pending.get(0).resolve([[0, older]]);
    await Promise.resolve();
    assert.deepEqual(published, [newer]);
    assert.equal(track.buffers[0], older);
});

test("despawn frees a full queue slot and drops only the departed owner's pending publications", async () => {
    const started = Promise.withResolvers(), resume = Promise.withResolvers(), finished = Promise.withResolvers();
    const mesh = { actor: 1, count: 3, animationReady: true };
    const calls = [], published = [];
    const cache = createNpcPoseCache({
        worker: { npcPoseConcurrency: 1, async loadNpcPose({frameIds: [frame]}) {
            calls.push(frame);
            if (frame === 0) {
                started.resolve();
                await resume.promise;
            }
            return [[0, new Float32Array([frame])]];
        } },
        isActive: () => true, isVisible: () => true, getEntry: () => mesh,
        uploadPose: geometry => geometry, releaseBuffer() {}, onDraw() {},
        onPoseReady(actor, track, buffer) {
            published.push(actor);
            if (buffer[0] === 25) finished.resolve();
        },
    });
    function demand(actor, frame, track = {sequence: {frameIds: [frame]}, durations: [1], buffers: []}) {
        cache.queue(actor, mesh, "idle", track, {index: 0}, frame);
        return track;
    }
    const cows = Array.from({length: 27}, () => ({type: 2790, spawn: {}}));
    const shared = demand(cows[0], 0);
    await started.promise;
    demand(cows[26], 0, shared);
    for (let frame = 1; frame <= 24; frame++) demand(cows[frame], frame);
    cache.forgetActor(cows[0].spawn);
    cache.forgetActor(cows[1].spawn);
    demand(cows[25], 25);
    resume.resolve();
    await finished.promise;
    assert.deepEqual(calls, [0, ...Array.from({length: 24}, (_, i) => i + 2)]);
    assert.deepEqual(published, [cows[26], ...cows.slice(2, 26)]);
});

test("busy and empty pose replies retry at their respective TSPS deadlines", async t => {
    let now = 100;
    t.mock.method(performance, "now", () => now);
    const actor = {type: 2790};
    const mesh = {actor: 1, count: 3, animationReady: true};
    const track = {sequence: {frameIds: [10]}, durations: [1], buffers: []};
    const calls = [];
    let settled = Promise.withResolvers();
    const cache = createNpcPoseCache({
        worker: {npcPoseConcurrency: 1, async loadNpcPose() {
            calls.push(now);
            if (calls.length === 1) return {busy: true};
            if (calls.length === 3) return [[0, new Float32Array(3)]];
        }},
        isActive: () => true, isVisible: () => true, getEntry: () => mesh,
        uploadPose: geometry => geometry, releaseBuffer() {}, onDraw() { settled.resolve(); },
    });
    function demand(time) {
        now = time;
        cache.queue(actor, mesh, "idle", track, {index: 0}, time);
    }
    for (const [start, lastBlocked] of [[100, 107], [108, 357]]) {
        settled = Promise.withResolvers();
        demand(start);
        await settled.promise;
        demand(lastBlocked);
        assert.equal(track.jobs.size, 0);
    }
    settled = Promise.withResolvers();
    demand(358);
    await settled.promise;
    assert.deepEqual(calls, [100, 108, 358]);
    assert.ok(track.buffers[0]);
});
