import assert from "node:assert/strict";
import { test } from "node:test";
import { npcPoseFallback, selectNpcPoseDemand, trimInactiveNpcAnimations } from "../web/npc_pose_cache.js";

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
