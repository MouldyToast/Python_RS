import assert from "node:assert/strict";
import { test } from "node:test";
import { createNpcPoseCache, npcPoseFallback, trimInactiveNpcAnimations } from "../web/render/npc/AsyncNpcPoseCache.js";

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

test("a missing NPC pose holds the last shown frame through a brief sequence change", () => {
    const idle = {}, walk = {};
    const shown = { track: idle, buffer: "last", at: 100 };
    assert.equal(npcPoseFallback(undefined, idle, shown, 400, "base"), "last");
    assert.equal(npcPoseFallback(undefined, walk, shown, 249, "base"), "last");
    assert.equal(npcPoseFallback(undefined, walk, shown, 251, "base"), "base");
    assert.equal(npcPoseFallback("current", walk, shown, 150, "base"), "current");
    assert.equal(npcPoseFallback(undefined, walk, undefined, 150, "base"), "base");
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
            poseConcurrency: 1,
            async request(operation, { indices }) {
                assert.equal(operation, "npc-poses");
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
    assert.deepEqual(published, [{ owner: actor, track, buffer: "gpu-buffer", order: 1 }]);
    assert.ok(cache.markDisplayed() > published[0].order);
    assert.deepEqual(requests, [[0]]);
    assert.equal(track.buffers[0], "gpu-buffer");
    cache.releaseEntry(mesh);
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
            poseConcurrency: 1,
            async request(_, {indices, frameIds}) {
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
        worker: { poseConcurrency: 1, async request(_, {indices}) {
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
