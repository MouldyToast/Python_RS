import assert from "node:assert/strict";
import test from "node:test";
import { createPlayerAnimController } from "../web/game/PlayerAnimController.js";
import { moveActor } from "../web/scene_actor.js";

test("stationary action snapshots play once after their delay and return to movement", () => {
    const movement = { frameIds: [1], frameLengths: [5], frameStep: 0, maxLoops: null };
    const action = { frameIds: [2, 3], frameLengths: [1, 1], frameStep: 0, maxLoops: null };
    const controller = createPlayerAnimController({ load: id => id === 808 ? movement : action });
    const tile = { id: 1, x: 64, z: 64, level: 0 };
    const initial = moveActor(undefined, tile, 0, false);
    const update = { stamp: 2, seqId: 100, delay: 1, age: 0 };
    const actor = moveActor(initial, { ...tile, action: update }, 0, false);
    assert.equal(controller.sample(actor, 0).seqId, 808);
    assert.equal(controller.sample(actor, 20).frameId, 2);
    assert.equal(controller.sample(actor, 60).frameId, 3);
    assert.equal(controller.sample(actor, 80).seqId, 808);
    assert.equal(controller.sample(actor, 100).seqId, 808);
});
