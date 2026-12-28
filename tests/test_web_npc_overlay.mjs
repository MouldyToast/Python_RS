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
        group => { const pose = {count: 27}; resident.set(group.key, pose); return pose; },
        key => resident.get(key));
    const npc = { spawn: {}, modelType: 2790, sequenceTrack: {
        seqId: 5849, frameIndex: 0, type: { frameIds: [1] },
    } };
    const attack = renderer.getFrameGeometry(npc, 0);
    renderer.rememberActionShown(npc, attack, 0);
    npc.sequenceTrack.seqId = 5850;
    const defend = renderer.getFrameGeometry(npc, 100);
    renderer.rememberActionShown(npc, defend, 100);
    available = false;
    npc.sequenceTrack.seqId = 5849;
    assert.equal(renderer.getFrameGeometry(npc, 200), attack);
    resident.delete(5849);
    assert.equal(renderer.getFrameGeometry(npc, 250), defend);
    assert.equal(renderer.getFrameGeometry(npc, 251), base);
    assert.equal(renderer.getFrameGeometry({ ...npc, spawn: {} }, 110), base);
    assert.equal(renderer.getFrameGeometry({ ...npc, modelType: 2854 }, 110), base);
});

test("two cows in different action frames bridge their own movement and combat buffers", () => {
    const resident = new Map(), base = {buffer: "base", count: 27};
    let ready = false, baseReady = false;
    const renderer = createNpcActionRenderer(() => baseReady ? base : undefined,
        (_, action) => ready && {key: action.frameId},
        group => resident.get(group.key), key => resident.get(key));
    const idle = {sequenceId: 5852}, walk = {sequenceId: 5848};
    const cows = [0, 1].map(frameIndex => ({
        spawn: {}, modelType: 2790, type: 2790, sequenceTrack: {
            seqId: 5849, frameIndex, type: {frameIds: [11, 12]},
        },
    }));
    for (const [i, cow] of cows.entries()) {
        const movement = {buffer: {}, count: 27, track: idle};
        resident.set(movement.buffer, movement);
        renderer.rememberMovementShown(cow, idle, movement.buffer, 10);
        const held = renderer.getFrameGeometry(cow, 100);
        assert.equal(held, movement);
        renderer.rememberActionShown(cow, held, 100);
        assert.equal(renderer.getFrameGeometry(cow, 161), undefined);
        resident.set(11 + i, {buffer: {}, count: 54});
    }
    baseReady = ready = true;
    const actions = cows.map(cow => renderer.getFrameGeometry(cow, 110));
    // Resolving an action that is later culled cannot make it the last shown pose.
    assert.equal(renderer.getMovementFallback(cows[0], walk, 110).track, idle);
    assert.notEqual(actions[0], actions[1]);
    for (const [i, cow] of cows.entries()) {
        renderer.rememberActionShown(cow, actions[i], 110);
        assert.equal(renderer.getMovementFallback(cow, walk, 260), actions[i]);
        assert.equal(renderer.getMovementFallback(cow, walk, 261), undefined);
        assert.equal(renderer.getMovementFallback(cow, idle, 400).track, idle);
    }
    resident.delete(11);
    assert.equal(renderer.getMovementFallback(cows[0], walk, 120), undefined);
    assert.equal(renderer.getMovementFallback(cows[1], walk, 120), actions[1]);
    assert.equal(renderer.getMovementFallback({...cows[1], spawn: {}}, walk, 120), undefined);
    assert.equal(renderer.getMovementFallback({...cows[1], type: "other"}, walk, 120), undefined);
    renderer.release(cows[1]);
    assert.equal(renderer.getMovementFallback(cows[1], idle, 120), undefined);
});

test("empty cow death geometry preserves the shown defend pose through the fallback window", () => {
    const base = {count: 27};
    const poses = new Map([[5850, {count: 54}], [5851, {count: 0}]]);
    const renderer = createNpcActionRenderer(() => base, (_, action) => ({key: action.seqId}),
        group => poses.get(group.key), key => poses.get(key));
    const cow = {modelType: 2790, sequenceTrack: {
        seqId: 5850, frameIndex: 0, type: {frameIds: [1]},
    }};
    const defend = renderer.getFrameGeometry(cow, 0);
    renderer.rememberActionShown(cow, defend, 0);
    cow.sequenceTrack.seqId = 5851;
    const held = renderer.getFrameGeometry(cow, 150);
    assert.equal(held, defend);
    renderer.rememberActionShown(cow, held, 150);
    assert.equal(renderer.getFrameGeometry(cow, 151), base);
    const death = {count: 54};
    poses.set(5851, death);
    assert.equal(renderer.getFrameGeometry(cow, 152), death);
});

import { HealthBarDefinition } from "../web/rs/config/healthbar/HealthBarDefinition.js";
import { initHealthBarAssets, drawHealthBar } from "../web/ui/devoverlay/HealthBarOverlay.js";

test("cache 2796 headbar 11 loads shield sprites and fades after cycle 280", () => {
    const shield = new HealthBarDefinition(11);
    shield.decode(Buffer.from("07098d08098e02fa03fa05012c0b01180e7800", "hex"));
    const healthBars = {load: id => id === 11 ? shield : undefined};
    assert.deepEqual(initHealthBarAssets(healthBars), [[2446], [2445]]);
    const images = [];
    const draw = {
        definitions: {healthBars},
        sprite: id => ({id, width:120, height:5}),
        image: ({id}, x, y, crop, alpha) => images.push([id, crop, alpha]),
    };
    drawHealthBar(draw, {id:11, health:69, end:300}, 290, 100, 50);
    assert.deepEqual(images, [[2446, 1, 128/255], [2445, 69/120, 128/255]]);
});
