import assert from "node:assert/strict";
import test from "node:test";
import { playerFootprint, PLAYER_FOOTPRINT } from "../web/game/scene/ActorFootprint.js";
import { actorHeading, actorPosition, moveActor } from "../web/scene_actor.js";

test("forced movement uses its two cycle stages and restores the footprint after landing", () => {
    const previous = moveActor(undefined, { x: 60, z: 5, level: 0 }, 0, false);
    const snapshot = {
        x: 65, z: 5, level: 0,
        forcedMovement: {
            id: 1, startDeltaX: -3, startDeltaZ: 0, endDeltaX: 0, endDeltaZ: 0,
            startCycle: 5, endCycle: 35, direction: 1536, receivedAt: 100,
        },
    };
    const actor = moveActor(previous, snapshot, 100, false);
    assert.deepEqual(actorPosition(actor, 150), { x: 61, z: 5 });
    assert.deepEqual(actorPosition(actor, 200), { x: 62, z: 5 });
    assert.deepEqual(actorPosition(actor, 500), { x: 63.5, z: 5 });
    assert.equal(actorHeading(actor, 500), -1.5 * Math.PI);
    assert.equal(playerFootprint(actor, 800), 0);
    assert.equal(playerFootprint(actor, 801), PLAYER_FOOTPRINT);
    assert.deepEqual(actorPosition(actor, 801), { x: 65, z: 5 });
    assert.equal(moveActor(actor, snapshot, 700, false), actor);
    assert.equal(moveActor(undefined, snapshot, 801, false).forcedMove, undefined);
});
