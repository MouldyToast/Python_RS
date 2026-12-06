import assert from "node:assert/strict";
import { test } from "node:test";

import { actorPosition } from "../web/scene_actor.js";
import { movePlayer } from "../web/game/movement/PlayerMovementSync.js";

const start = { x: 3223, z: 3218, level: 0, orientation: 1536 };
const turn = { ...start, x: 3224 };
const end = { ...turn, z: 3217 };

test("run-speed diagonal reconstructs both legs around a live collision flag", () => {
    const flags = Array(25).fill(0);
    flags[11] = 0x20100; // (3223,3217), a projectile-blocking solid loc
    const actor = movePlayer(movePlayer(undefined, start, 0),
        { ...end, traversal: 2, runCollision: flags }, 100);
    assert.deepEqual(actor.playerPath.queue.map(p => [p.x / 128, p.z / 128]),
        [[turn.x, turn.z], [end.x, end.z]]);
    for (let now = 100; now < 1200; now += 5) {
        const { x, z } = actorPosition(actor, now);
        assert.ok(x === end.x || z === start.z);
    }
    assert.deepEqual(actorPosition(actor, 1200), { x: end.x, z: end.z });
    // Removing the loc opens the direct diagonal on the next run.
    flags[11] = 0;
    const clear = movePlayer(movePlayer(undefined, start, 0),
        { ...end, traversal: 2, runCollision: flags }, 100);
    assert.equal(clear.playerPath.queue.length, 1);
    const open = actorPosition(clear, 230);
    assert.ok(open.x > start.x && open.z < start.z);
});

test("successive walk snapshots retain the current segment across an early turn update", () => {
    const walking = movePlayer(movePlayer(undefined, start, 0), { ...turn, traversal: 1 }, 100);
    const first = actorPosition(walking, 250);
    const idle = movePlayer(walking, { ...turn, traversal: 0 }, 250);
    assert.equal(idle, walking);
    const turning = movePlayer(idle, { ...end, traversal: 1 }, 250);
    assert.deepEqual(actorPosition(turning, 250), first);
    assert.deepEqual(turning.playerPath.queue.map(step => step.traversal), [1, 1]);
    for (let now = 250; now < 1800; now += 10) {
        const { x, z } = actorPosition(turning, now);
        assert.ok(x >= first.x && (x === end.x || z === start.z));
    }
    assert.deepEqual(actorPosition(turning, 1800), { x: end.x, z: end.z });
});

test("a genuine diagonal walk stays direct and snaps clear old steps", () => {
    const diagonal = movePlayer(movePlayer(undefined, start, 0), { ...end, traversal: 1 }, 0);
    const at = actorPosition(diagonal, 300);
    assert.equal(at.x - start.x, start.z - at.z);
    assert.equal(diagonal.gait, "walk");

    for (const patch of [{ traversal: 127 }, { level: 1 }]) {
        const snap = movePlayer(diagonal, { ...turn, ...patch }, 300);
        assert.equal(snap.playerPath, undefined);
        assert.equal(actorPosition(snap, 300).x, turn.x);
        assert.equal(actorPosition(snap, 300).z, turn.z);
    }
    const exact = movePlayer(diagonal, { ...turn, traversal: 127, forcedMovement: {
        id: 1, startCycle: 1, endCycle: 10, startDeltaX: -1, startDeltaZ: 0,
        endDeltaX: 0, endDeltaZ: 0, direction: 1536,
    } }, 300);
    assert.equal(exact.playerPath, undefined);
    assert.deepEqual(actorPosition(exact, 320), { x: start.x, z: start.z });
    assert.deepEqual(actorPosition(exact, 500), { x: turn.x, z: turn.z });
});

test("unavailable collision falls back to the run destination across a square boundary", () => {
    const west = { x: 3199, z: 3218, level: 0 };
    const east = { ...west, x: 3201, traversal: 2 };
    const actor = movePlayer(movePlayer(undefined, west, 0), east, 100);
    assert.equal(actor.playerPath.queue.length, 1);
    assert.deepEqual(actorPosition(actor, 1300), { x: east.x, z: east.z });
});
