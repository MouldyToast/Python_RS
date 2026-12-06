import assert from "node:assert/strict";
import test from "node:test";
import { createPlayerAnimController } from "../web/game/PlayerAnimController.js";
import { actorPosition, movePlayer, updateInteractionRotation } from "../web/scene_actor.js";

const start = { id: 1, x: 3223, z: 3218, level: 0, orientation: 1536 };
const middle = { x: 3224, z: 3218 };
const end = { ...start, x: 3224, z: 3217, runCorner: [3223, 3218, 3224, 3218] };
const point = ({ x, z }) => ({ x, z });

test("a compact corner run keeps both legs and uses the movement animation for the full tick", () => {
    const initial = movePlayer(undefined, start, 0);
    const mover = movePlayer(initial, end, 0);
    const sequence = { frameIds: [1, 2], frameLengths: [10, 10], frameStep: 2, maxLoops: null };
    const animation = createPlayerAnimController({ load: () => sequence });

    assert.equal(mover.ends, 720);
    assert.deepEqual(actorPosition(mover, 360), middle);
    const npcs = new Map();
    for (let now = 0; now <= 700; now += 20) {
        updateInteractionRotation(mover, npcs, now);
        const { x, z } = actorPosition(mover, now);
        assert.ok(z === start.z || x === end.x);
        assert.equal(mover.moveHeading, now < 360 ? Math.PI / 2 : 0);
        assert.equal(animation.sample(mover, now).seqId, 824);
    }
    assert.deepEqual(point(actorPosition(mover, 720)), point(end));
    assert.equal(animation.sample(mover, 720).seqId, 808);
});

test("an early snapshot retains the unfinished route without a position jump", () => {
    const mover = movePlayer(movePlayer(undefined, start, 0), end, 0);
    const current = actorPosition(mover, 300);
    const next = movePlayer(mover, { ...end, x: 3226, runCorner: undefined }, 300);
    assert.deepEqual(actorPosition(next, 300), current);
    assert.deepEqual(next.runPath.legs.map(leg => leg.to), [middle, point(end), { x: 3226, z: 3217 }]);
    assert.equal(next.gait, "run");
    const further = movePlayer(next, { ...end, x: 3228, runCorner: undefined }, 900);
    assert.equal(further.runPath, undefined);
});

test("straight runs and ordinary diagonal walks keep the legacy interpolation", () => {
    const initial = movePlayer(undefined, start, 0);
    const straight = movePlayer(initial, { ...start, x: start.x + 2 }, 0);
    assert.equal(straight.runPath, undefined);
    assert.equal(straight.ends, 720);
    assert.equal(straight.gait, "run");
    assert.deepEqual(actorPosition(straight, 360), middle);
    const diagonal = movePlayer(initial, { ...end, runCorner: undefined }, 0);
    assert.equal(diagonal.runPath, undefined);
    assert.equal(diagonal.gait, "walk");
    assert.deepEqual(actorPosition(diagonal, 360), { x: 3223.5, z: 3217.5 });
});

test("a teleport clears buffered legs", () => {
    const mover = movePlayer(movePlayer(undefined, start, 0), end, 0);
    const snapped = movePlayer(mover, { ...end, runCorner: undefined, gait: "teleport" }, 300);
    assert.equal(snapped.runPath, undefined);
    assert.deepEqual(point(actorPosition(snapped, 300)), point(end));
});
