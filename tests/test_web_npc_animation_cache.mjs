import assert from "node:assert/strict";
import { test } from "node:test";
import { createNpcPoseCache, npcPoseFallback, selectNpcPoseDemand, trimInactiveNpcAnimations } from "../web/npc_pose_cache.js";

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

test("current NPC poses take precedence over lookahead and walk warmup", () => {
    const warm = { track: {}, urgent: new Set(), upcoming: new Set(), warm: new Set([0]) };
    const upcoming = { ...warm, track: {}, upcoming: new Set([5]), warm: new Set() };
    const current = { ...warm, track: {}, urgent: new Set([4]), warm: new Set() };
    assert.equal(selectNpcPoseDemand([warm, upcoming, current]), current);
    assert.equal(selectNpcPoseDemand([warm, upcoming]), upcoming);
});

test("repeated source poses share a GPU buffer while keeping their timeline slots", async () => {
    const track = { sequence: { frameIds: [100, 101, 100] }, poseIndices: [0, 1, 0], durations: [60, 80, 100], duration: 240,
        loopStart: 0, buffers: [], layouts: [] };
    const mesh = { actor: 1, count: 3, animationReady: true, animations: new Map([["idle", track]]) };
    const requests = [];
    const deleted = [];
    const cache = createNpcPoseCache({
        worker: {
            poseConcurrency: 1,
            poseWorkerLoad: () => 0,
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
        releaseLayout: layout => deleted.push(layout),
        onDraw() {},
    });
    const actor = { type: 2854 };
    cache.queue(actor, mesh, "idle", track, { index: 2, next: 0, following: 1, blend: 0 }, 0);
    cache.prepare();
    await new Promise(setImmediate);
    assert.deepEqual(requests, [[0]]);
    assert.equal(track.buffers[0], "gpu-buffer");
    track.layouts = ["first-to-second", "second-to-third", "third-to-first"];
    cache.releaseEntry(mesh);
    assert.deepEqual(deleted, ["first-to-second", "second-to-third", "third-to-first", "gpu-buffer"]);
});
