import assert from "node:assert/strict";
import test from "node:test";
import { moveNpc, updateNpcClient } from "../web/game/movement/NpcClientTick.js";
import { resolveUnbatchedNpcGeometry, sampleNpcMovement, stepNpcSequenceTrack } from "../web/render/render/anim/npc2.js";

function counters(track) {
    return [track.frameIndex, track.animTick, track.loopCount];
}

test("legacy movement advances strictly after the frame length and resets all counters at the loop limit", () => {
    const track = {type: {frameIds:[7, 7, 9], frameLengths:[0, 2, 1], frameStep:2, looping:true, maxLoops:2},
        frameIndex:0, animTick:0, loopCount:0};
    const expected = [[1,1,0],[1,2,0],[2,1,0],[1,1,1],[1,2,1],[2,1,1],[0,0,0]];
    for (const values of expected) {
        stepNpcSequenceTrack(track, false);
        assert.deepEqual(counters(track), values);
        if (track.frameIndex === 2) {
            const sample = sampleNpcMovement(track);
            assert.equal(sample.next, track.loopCount === 0 ? 1 : 0);
            assert.deepEqual(counters(track), values);
        }
    }
});

test("skeletal movement advances once per cycle and only counts explicitly limited loops", () => {
    for (const looping of [false, true]) {
        const track = {type:{skeletalDuration:3, frameStep:2, looping, maxLoops:2},
            frameIndex:0, animTick:0, loopCount:0};
        for (const expected of [[1,0,0], [2,0,0], [1,0,+looping], [2,0,+looping],
            looping ? [0,0,0] : [1,0,0]]) {
            stepNpcSequenceTrack(track, false);
            assert.deepEqual(counters(track), expected);
        }
    }
});

test("idle and walk reset on sequence ID change and keep phase when they share an ID", () => {
    const seq = {frameIds:[10,11], frameLengths:[4,4], frameStep:2, looping:false};
    for (const walkId of [1, 2]) {
        const spawn = {id:2854, x:5, z:7, size:1, rotation:1536, turnSpeed:0, stepId:0, steps:[],
            seqTypeLoader:{load: () => seq}, movementSet:new Map([["idle",1],["walk",walkId]])};
        let npc = moveNpc(undefined, spawn, 0);
        const tick = t => updateNpcClient(npc, {}, new Map(), new Map(), t * 20);
        tick(3);
        assert.deepEqual(counters(npc.movementTrack), [0,3,0]);
        npc = moveNpc(npc, {...spawn, x:6, stepId:1, steps:[{id:1,x:6,z:7,traversal:1}]}, 60);
        tick(4);
        assert.equal(npc.movementTrack.seqId, walkId);
        assert.deepEqual(counters(npc.movementTrack), [0,walkId === 1 ? 4 : 1,0]);
        tick(35);
        assert.equal(npc.movementTrack.seqId, 1);
        if (walkId === 2) assert.deepEqual(counters(npc.movementTrack), [0,1,0]);
    }
});

test("an unseen NPC reaches the same counters as a drawn NPC across a batch of client cycles", () => {
    const spawn = {x:9, z:10, size:1, rotation:0, turnSpeed:32, stepId:0, steps:[],
        movementSet:new Map([["idle",1]]), seqTypeLoader:{load: () => ({
            frameIds:[11,12,13], frameLengths:[0,2,1], looping:true, frameStep:2, maxLoops:3,
        })}};
    const drawn = moveNpc(undefined, {...spawn, id:10}, 0);
    const unseen = moveNpc(undefined, {...spawn, id:99}, 0);
    for (let cycle = 1; cycle <= 43; cycle++) {
        updateNpcClient(drawn, {}, new Map(), new Map(), cycle * 20);
        sampleNpcMovement(drawn.movementTrack);
    }
    updateNpcClient(unseen, {}, new Map(), new Map(), 860);
    assert.deepEqual(counters(unseen.movementTrack), counters(drawn.movementTrack));
});

test("a late NPC resolves its current movement frame while its bind upload is pending", () => {
    const mesh = { animations: new Map(), animationReady: false };
    const movementTrack = {
        seqId: 5851, type: { frameIds: [71, 72, 71], frameLengths: [2, 2, 2], frameStep: 3 },
        frameIndex: 2, animTick: 1, loopCount: 0,
    };
    const actor = { movementName: "idle", movementTrack };
    assert.equal(resolveUnbatchedNpcGeometry(actor, mesh), undefined);
    mesh.animationReady = true;
    const { animation, sample } = resolveUnbatchedNpcGeometry(actor, mesh);
    assert.equal(sample.index, 2);
    const pose = {};
    animation.buffers[0] = pose;
    assert.equal(resolveUnbatchedNpcGeometry(actor, mesh).current, pose);
    assert.deepEqual(counters(movementTrack), [2, 1, 0]);
});
