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

test("combat fallback prefers the actor's resident sequence, then its recent pose, then base", () => {
    const base = {}, resident = new Map();
    let available = true;
    const renderer = createNpcActionRenderer(() => base,
        (_, sample) => available && { key: sample.seqId },
        group => { const pose = {}; resident.set(group.key, pose); return pose; },
        key => resident.get(key));
    const npc = { spawn: {}, modelType: 2790, sequenceTrack: {
        seqId: 5849, frameIndex: 0, type: { frameIds: [1] },
    } };
    const attack = renderer.getFrameGeometry(npc, 0);
    npc.sequenceTrack.seqId = 5850;
    const defend = renderer.getFrameGeometry(npc, 100);
    available = false;
    npc.sequenceTrack.seqId = 5849;
    assert.equal(renderer.getFrameGeometry(npc, 200), attack);
    resident.delete(5849);
    assert.equal(renderer.getFrameGeometry(npc, 250), defend);
    assert.equal(renderer.getFrameGeometry(npc, 251), base);
    assert.equal(renderer.getFrameGeometry({ ...npc, spawn: {} }, 110), base);
    assert.equal(renderer.getFrameGeometry({ ...npc, modelType: 2854 }, 110), base);
});
