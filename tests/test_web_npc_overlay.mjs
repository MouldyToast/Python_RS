import assert from "node:assert/strict";
import test from "node:test";
import { createNpcActionRenderer, shouldLayerNpcMovementSequence } from "../web/render/render/anim/npc.js";

test("NPC overlay uses the movement cycle frame before the walk mesh is available", () => {
    let sample;
    const renderer = createNpcActionRenderer(() => ({}), (_, action) => (sample = action), group => group);
    const npc = {
        modelType: 2790, movementSet: new Map([["idle", 1], ["walk", 2]]),
        movementTrack: { seqId: 2, type: { frameIds: [10, 20], frameLengths: [3, 4], frameStep: 2 },
            frameIndex: 1, animTick: 2, loopCount: 0 },
        sequenceTrack: { seqId: 5, type: { frameIds: [70], frameLengths: [5], masks: [1] },
            frameIndex: 0, animTick: 1, loopCount: 0, delay: 0 },
    };
    renderer.getFrameGeometry(npc);
    assert.deepEqual(sample.overlay, {seqId:2, frame:1, frameId:20});
    assert.equal(sample.frameId, 70);
    assert.equal(sample.alpha, undefined);
    npc.movementSet.set("idle", 2);
    renderer.getFrameGeometry(npc);
    assert.equal(sample.overlay, undefined);
    assert.equal(shouldLayerNpcMovementSequence({seqId:5, skeletalId:0, skeletalMasks:[]}, 2, 1), true);
    assert.equal(shouldLayerNpcMovementSequence({seqId:5, masks:[]}, 2, 1), false);
});
