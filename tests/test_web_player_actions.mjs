import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { createPlayerAnimController } from "../web/game/PlayerAnimController.js";
import { playerActionLift } from "../web/render/player/PlayerRenderer.js";
import { playerFaces, playerFaceOrder, playerFacing } from "../web/render/player/PlayerFaceOrder.js";
import { buildPlayerGeometry } from "../web/scene_geometry.js";
import { moveActor } from "../web/scene_actor.js";

test("all deck helm actions use the authored lift, including zero and signed offsets", () => {
    const player = (seqId, verticalOffset) => ({path: {actionPose: {seqId, sequence: {verticalOffset}}}});
    for (const first of [13340, 13351, 13362]) {
        for (let seq = first; seq < first + 5; seq++) {
            assert.equal(playerActionLift(player(seq, 8), 5, 10), 8);
            assert.equal(playerActionLift(player(seq, -2), 0, 10), -2);
            assert.equal(playerActionLift(player(seq, 0), 5, 10), 0);
            assert.equal(playerActionLift(player(seq, 8), -1, 10), 10);
            assert.equal(playerActionLift(player(seq), 5, 10), 10);
        }
    }
    assert.equal(playerActionLift(player(13341, 8), undefined, 10), 10);
    assert.equal(playerActionLift(player(424, 8), 5, 10), 10);
    assert.equal(playerActionLift({}, 5, 10), 10);
});

test("player skin labels cannot override original face order or authored depth bias", () => {
    const skins = [22, 28, 28, 19, 27, 27, 32, 45, 48, 38, 46, 47, 255, -1, 59];
    const faces = skins.flatMap((_, i) => i % 3 ? [] : [i, i+1, i+2, 0]);
    const mesh = {skins, faces, vertices: skins.map((_, i) => [i, i, i]).flat(),
        facePriorities: [0, 1, 10, 11, 3], hiddenFaces: [false, true], faceBias: Int8Array.of(0, 2, -1, 1, 0)};
    const frame = buildPlayerGeometry([mesh, triangle(3, 6)]);
    assert.deepEqual([...frame.faces.priority], [0, 10, 11, 3, 6]);
    assert.equal(frame.faceBias.length, frame.geometry.length / 9);
    assert.deepEqual([...frame.faceBias], [0,0,0, 255,255,255, 1,1,1, 0,0,0, 0,0,0]);
    assert.equal(buildPlayerGeometry([triangle(3, 6)]).faceBias, undefined);
});

function triangle(z, priority, hidden = false) {
    return {vertices: [-10,10,z, 10,10,z, 0,-10,z], faces: [0,1,2,0], priority, hiddenFaces: [hidden]};
}

function order(meshes, heading = 0) {
    const modelView = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,1,1];
    const indices = playerFaceOrder(playerFaces(meshes), modelView, playerFacing(heading), 0, 0, 0);
    const result = [];
    for (let i = 0; i < indices.length; i += 3) {
        const first = indices[i];
        assert.deepEqual([...indices.subarray(i, i+3)], [first, first+1, first+2]);
        result.push(first / 3);
    }
    return result;
}

test("priority 10 precedes 11 and crosses the three strict depth thresholds", () => {
    const meshes = [triangle(0, 0), triangle(30, 1), triangle(10, 2), triangle(10, 3),
        triangle(0, 5), triangle(0, 6), triangle(21, 10), triangle(20, 10),
        triangle(10, 10), triangle(0, 10), triangle(50, 11)];
    assert.deepEqual(order(meshes), [6, 0, 1, 2, 7, 3, 8, 4, 5, 9, 10]);
});

test("face indices follow packed geometry, preserve ties and cull per view", () => {
    const meshes = [triangle(0, 1), triangle(10, 1, true), triangle(10, 1),
        triangle(10, 1), {...triangle(20, 0), facePriorities: [2]}];
    assert.deepEqual(order(meshes), [1, 2, 0, 3]);
    assert.deepEqual(order(meshes, Math.PI), []);
    assert.deepEqual(order([triangle(90, 0)], Math.PI), [0]); // near clip left to GL
});

test("sorted player facing wraps the client orientation before the GPU float lookup", () => {
    const expected = {cos: -0.131539985537529, sin: -0.9913108944892883};
    assert.deepEqual(playerFacing(-555 * Math.PI / 1024), expected);
    assert.deepEqual(playerFacing((2048 - 555) * Math.PI / 1024), expected);
});

test("only vertices below the 50-unit plane bypass winding rejection", () => {
    const back = triangle(-78, 3);
    back.faces = [0, 2, 1, 0];
    assert.deepEqual(order([back]), []);
    back.vertices[2] -= 0.125;
    assert.deepEqual(order([back]), [0]);
});

test("an empty priority threshold does not advance a face at bucket zero", () => {
    const base = {...triangle(0, 0), vertices: [-1,2,0, 1,2,0, 0,0,0]};
    const special = {...triangle(0, 10), vertices: [0,0,-100, -2,0,-99.5, 2,1,-99.5]};
    assert.equal(playerFaces([base, special]).radius, 100);
    assert.deepEqual(order([base, special]), [0, 1]);
});

test("uploader limits apply to source faces before hidden-face removal and to the posed diameter", () => {
    const mesh = triangle(0, 1);
    mesh.faces = Array(8193).fill(mesh.faces).flat();
    mesh.hiddenFaces = Array(8192).fill(true);
    mesh.hiddenFaces[8191] = false;
    assert.deepEqual(order([mesh]), [0]);
    assert.deepEqual(order([triangle(3000, 1)]), []);
});

test("all low player transparency bytes survive upload and enable the deferred pass", () => {
    const mesh = triangle(0, 1);
    for (const alpha of [0, 1, 2, 3, 127, 255]) {
        const sheer = {...mesh, faceAlphas: Int8Array.of(alpha)};
        const {geometry, faces} = buildPlayerGeometry([sheer]);
        assert.equal(Math.round(geometry[8] * 2048) & 255, alpha);
        assert.equal(faces.hasAlpha, alpha !== 0);
        assert.equal(playerFaces([{...sheer, hiddenFaces: [true]}]).hasAlpha, false);
    }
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
