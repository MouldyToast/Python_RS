import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { createPlayerAnimController } from "../web/game/PlayerAnimController.js";
import { playerHelmDepthMask, playerRaftHelmLift } from "../web/render/player/PlayerRenderer.js";
import { restMeshLabels } from "../web/render/player/LabelPose.js";
import { moveActor } from "../web/scene_actor.js";

test("helm poses use world depth while other player poses retain equipment depth bias", () => {
    const player = seqId => ({path: {actionPose: {seqId}}});
    assert.equal(playerHelmDepthMask(player(13340), 1024), 3);
    assert.equal(playerHelmDepthMask(player(13341), 1024), 3);
    assert.equal(playerHelmDepthMask(player(13354), 1024), 1);
    assert.equal(playerHelmDepthMask(player(13366), 1024), 1);
    assert.equal(playerHelmDepthMask(player(13341), undefined), 0);
    assert.equal(playerHelmDepthMask(player(424), 1024), 0);
    assert.equal(playerHelmDepthMask({}, 1024), 0);
});

test("raft helm actions use the active sequence lift on deck", () => {
    const player = (seqId, verticalOffset) => ({path: {actionPose: {seqId, sequence: {verticalOffset}}}});
    assert.equal(playerRaftHelmLift(player(13340, 8), 5, 10), 8);
    assert.equal(playerRaftHelmLift(player(13341, 8), 5, 10), 8);
    assert.equal(playerRaftHelmLift(player(13341, 8), undefined, 10), 10);
    assert.equal(playerRaftHelmLift(player(13341), 5, 10), 10);
    assert.equal(playerRaftHelmLift(player(13342, 8), 5, 10), 8);
    assert.equal(playerRaftHelmLift(player(13344, 8), 5, 10), 8);
    assert.equal(playerRaftHelmLift(player(13352, 8), 5, 10), 10);
    assert.equal(playerRaftHelmLift({}, 5, 10), 10);
});

test("helm depth tags preserve animation labels and leave the right hand and left foot alone", () => {
    const [leftHand, rightHand, rightFoot, leftFoot] = [
        [22, 28, 28], [19, 27, 27], [32, 45, 48], [38, 46, 47],
    ];
    const skins = [...leftHand, ...rightHand, ...rightFoot, ...leftFoot, 255, -1, 32];
    const faces = [0,1,2,0, 3,4,5,0, 6,7,8,0, 9,10,11,0, 12,13,14,0];
    const packed = Array.from(restMeshLabels([{skins, faces}]));
    assert.deepEqual(packed.map(label => label & 511), skins.map(skin => skin + 1));
    assert.deepEqual(packed.map(label => label >> 9), [1,1,1, 0,0,0, 2,2,2, 0,0,0, 0,0,0]);
});

test("helm sleeve depth tags follow clothing and stop at skin and torso faces", () => {
    const skins = [22, 23, 25, 24, 26, 59, 22, 23, 25, 17, 18, 19, 25, 10, 11];
    const faces = [0,1,2,0, 3,4,5,0, 6,7,8,0, 9,10,11,0, 12,13,14,0];
    const skinFaces = Uint8Array.of(0, 0, 1, 0, 0);
    const packed = Array.from(restMeshLabels([{skins, faces, skinFaces}]));
    assert.deepEqual(packed.map(label => label & 511), skins.map(skin => skin + 1));
    assert.deepEqual(packed.map(label => label >> 9), [1,1,1, 1,1,1, 0,0,0, 0,0,0, 0,0,0]);
});

test("the Venator bow uses its imported turn and sideways walk sequences", () => {
    const data = JSON.parse(readFileSync(new URL("../data/definitions/tsps_weapon_stances.json", import.meta.url), "utf8"));
    const controller = createPlayerAnimController({
        load: id => ({ frameIds: [id], frameLengths: [5], frameStep: 0, maxLoops: null }),
    });
    const player = { id: 1, anim: data.stances[27610], ends: 0, heading: 0 };
    assert.equal(controller.sample(player, 0).seqId, 9857);

    const turning = { ...player, turn: Math.PI / 2, turnFrom: 0, turnStarted: 0, turnEnds: 320 };
    assert.equal(controller.sample(turning, 20).seqId, 9863);
    assert.equal(controller.sample(turning, 320).seqId, 9857);

    const walking = { ...player, ends: 600, gait: "walk", moveHeading: 0 };
    assert.equal(controller.sample({ ...walking, heading: -Math.PI / 2 }, 340).seqId, 9861);
    assert.equal(controller.sample({ ...walking, heading: Math.PI / 2 }, 360).seqId, 9862);
});

test("the Obligator keeps its own poses when turning and walking backward", () => {
    const data = JSON.parse(readFileSync(new URL("../data/definitions/tsps_weapon_stances.json", import.meta.url), "utf8"));
    const controller = createPlayerAnimController({
        load: id => ({ frameIds: [id], frameLengths: [5], frameStep: 0, maxLoops: null }),
    });
    for (const [id, stances, expected] of [
        [1, data.stances, [15118, 15119, 15120]],
        [2, data.femaleStances, [15126, 15127, 15128]],
    ]) {
        const player = { id, anim: stances[34715], ends: 0, heading: 0 };
        assert.equal(controller.sample(player, 0).seqId, expected[0]);
        const turning = { ...player, turn: Math.PI / 2, turnFrom: 0, turnStarted: 0, turnEnds: 320 };
        assert.equal(controller.sample(turning, 20).seqId, expected[1]);
        assert.equal(controller.sample(turning, 320).seqId, expected[0]);
        const backward = { ...player, ends: 600, gait: "walk", moveHeading: Math.PI };
        assert.equal(controller.sample(backward, 340).seqId, expected[2]);
    }
});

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

test("moving actions keep unmasked groups and sample masked movement groups", async () => {
    const { animateInterleavedFrames } = await import("../web/rs/model/seq/FrameInterpolation.js");
    const seq = (frameId, masks) => ({
        frameIds: [frameId], frameLengths: [5], frameStep: 0, maxLoops: null, masks,
    });
    const controller = createPlayerAnimController({ load: id => id === 100 ? seq(2, [2]) : seq(1) });
    const actor = { id: 1, ends: 600, gait: "walk", action: { stamp: 1, seqId: 100, delay: 0, age: 0 } };
    const sample = controller.sample(actor, 0);
    assert.equal(sample.overlay.frameId, 1);
    const frame = (offset) => ({
        baseId: 7, types: [0, 1, 1], labels: [[0], [1], [2]],
        transforms: [[0, [offset, 0, 0]], [1, [offset + 1, 0, 0]], [2, [offset + 2, 0, 0]]],
    });
    const operations = [];
    animateInterleavedFrames({
        resetAnimateOrigin: () => operations.push("reset"),
        transform: (type, [label], x) => operations.push([type, label, x]),
    }, { frame: frame(10), overlay: { frame: frame(20) }, masks: sample.masks });
    assert.deepEqual(operations, [[0, 0, 10], [1, 1, 11], "reset", [0, 0, 20], [1, 2, 22]]);
    assert.equal(controller.sample(actor, 600).overlay, undefined);
});

test("skeletal masks combine local bones before parent transforms and retain action alpha", async () => {
    const { SkeletalSeq } = await import("../web/rs/model/skeletal/SkeletalSeq.js");
    const identity = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];
    const properties = {
        baseId: 7, parents: [-1, 0],
        defaults: [[0, 0, 0, 0, 0, 0, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1, 1, 1]],
        inverseBind: [identity, identity],
    };
    const curve = value => [false, [[0, value, 0, 0, 0, 0]]];
    const action = new SkeletalSeq({ ...properties, boneCurves: { 0: { 3: curve(8) }, 1: { 3: curve(9) } },
        alphaCurves: [[[0], curve(0.5)]] });
    const movement = new SkeletalSeq({ ...properties, boneCurves: { 0: { 3: curve(30) }, 1: { 3: curve(4) } },
        alphaCurves: [[[0], curve(0.25)]] });
    const pose = action.poseAt(0, new Set([1]), false, movement, 0);
    assert.equal(pose.matrices[0][9], 8);
    assert.equal(pose.matrices[1][9], 12);
    assert.deepEqual(pose.alphas, [[[0], 0.5]]);
    assert.equal(action.frameAt(0).matrices[1][9], 17);
    assert.equal(movement.frameAt(0).matrices[1][9], 34);
});

test("movement keeps phase across valid tracks and clears it across missing tracks", () => {
    const sequence = { frameIds: [10, 11, 12], frameLengths: [1, 1, 1], frameStep: 3, maxLoops: null };
    const controller = createPlayerAnimController({ load: id => id < 3 ? sequence : undefined });
    const actor = { id: 1, name: "Player", ends: 0, anim: [1] };
    controller.sample(actor, 0);
    assert.equal(controller.sample(actor, 40).frame, 1);
    actor.anim = [2];
    assert.equal(controller.sample(actor, 60).frame, 2);
    actor.anim = [3];
    assert.equal(controller.sample(actor, 80), undefined);
    actor.anim = [1];
    assert.equal(controller.sample(actor, 100).frame, 0);
});

test("the landing snapshot releases a repeating cast for local and nearby players", () => {
    const movement = { frameIds: [1], frameLengths: [5], frameStep: 0, maxLoops: null };
    const lengths = [6, 6, 6, 6, 20, 4, 4, 4, 4, 4, 4, 11];
    const cast = { frameIds: lengths.map((_, i) => i), frameLengths: lengths, frameStep: 1, maxLoops: null };
    const controller = createPlayerAnimController({ load: id => id === 714 ? cast : movement });
    for (const id of [1, 2]) {
        const tile = { id, x: 3067, z: 10253, level: 0 };
        const actor = moveActor(undefined, { ...tile, action: { stamp: 1, seqId: 714, delay: 0, age: 0 } }, 0, false);
        assert.equal(controller.sample(actor, 0).seqId, 714);
        assert.equal(controller.sample(actor, 1780).frame, 11);
        const landed = moveActor(actor, { id, x: 2271, z: 4680, level: 0, gait: "teleport",
            action: { stamp: 2, seqId: -1, delay: 0, age: 0 } }, 1800, false);
        assert.equal(controller.sample(landed, 1800).seqId, 808);
    }
});
