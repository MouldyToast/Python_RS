import assert from "node:assert/strict";
import test from "node:test";

import { createPlayerRenderer } from "../web/render/player/PlayerRenderer.js";
import { SkeletalSeq } from "../web/rs/model/skeletal/SkeletalSeq.js";
import { moveActor } from "../web/scene_actor.js";

test("stationary equipment swaps preserve the actor's movement and can clear the appearance", () => {
    const tile = { x: 64, z: 64, level: 0 };
    const actor = moveActor(undefined, tile, 0, false);
    const equipped = moveActor(actor, { ...tile, equipment: "new", anim: [809] }, 1, false);
    assert.deepEqual(equipped.anim, [809]);
    assert.equal(moveActor(equipped, { ...tile, equipment: "new", anim: [809] }, 2, false), equipped);
    assert.deepEqual(moveActor(equipped, { ...tile, equipment: "new", anim: [808] }, 2, false).anim, [808]);
    assert.equal(equipped.equipment, "new");
    assert.equal(equipped.ends, actor.ends);
    assert.equal(moveActor(equipped, tile, 2, false).equipment, undefined);
});

const mesh = {
    vertices: [-32, 0, -32, 32, 0, -32, 0, 0, 32], faces: [0, 1, 2, 740],
    skins: [0, 0, 0], faceSkins: [0], faceAlphas: [0],
    materials: { 0: [1, 0, 1, 2] }, renderLayer: 7,
};

const translatedFrame = {baseId: 1, types: [1], labels: [[0]], transforms: [[0, [16, 0, 0]]]};
function rendererFixture({sequences = {}, frame, skeletal} = {}) {
    const requests = new Map();
    const uploads = [];
    const released = [];
    const defaultPlayer = { buffer: "bootstrap" };
    const renderer = createPlayerRenderer({
        seqTypeLoader: {load: id => sequences[id]},
        cacheAnimationLoaders: {
            seqFrameLoader: {getLoaded() {}, load: async id => frame?.(id)},
            skeletalSeqLoader: {getLoaded() {}, load: async id => skeletal?.(id)},
        },
        worker: {
            queueLoad(operation, { equipment, type }, signal) {
                assert.equal(operation, type === undefined ? "worn-player" : "npc-model");
                const request = Promise.withResolvers();
                requests.set(type === undefined ? equipment : `action-${type}`, { ...request, signal });
                return request.promise;
            },
        },
        signal: new AbortController().signal,
        textureSize: 128, defaultPlayer, createBuffer: () => `mesh-${uploads.length}`,
        uploadActor: (buffer, frame) => uploads.push({buffer, ...frame}),
        transparentTextures: new Set([1]),
        releaseBuffer: buffer => released.push(buffer),
        assignMaterial: () => 5, uploadMaterials() {}, scheduleDraw() {},
    });
    function finish(equipment, model = mesh) {
        requests.get(equipment).resolve({ meshes: [model], textures: [[1, []]] });
        return new Promise(resolve => setImmediate(resolve));
    }
    return { renderer, defaultPlayer, requests, uploads, released, finish };
}

test("local and observed players hold the last base through rapid swaps and share the new base", async () => {
    const { renderer, defaultPlayer, requests, uploads, released, finish } = rendererFixture();
    const local = { id: 0, name: "Local" };
    const remote = { id: 1, name: "Remote" };
    const players = new Map([[1, remote]]);
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), defaultPlayer);
    await finish("default");
    const unarmed = renderer.resolveRenderableAppearance(local);
    assert.equal(renderer.resolveRenderableAppearance(remote), unarmed);

    local.equipment = remote.equipment = "first";
    renderer.update(local, players);
    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(requests.size, 3);
    assert.equal(requests.get("first").signal.aborted, true);
    assert.equal(renderer.resolveRenderableAppearance(local), unarmed);
    assert.equal(renderer.resolveRenderableAppearance(remote), unarmed);
    await finish("first");
    assert.equal(uploads.length, 1);
    await finish("second");
    const equipped = renderer.resolveRenderableAppearance(local);
    assert.equal(renderer.resolveRenderableAppearance(remote), equipped);
    assert.equal(uploads[1].geometry[8], 5);
    assert.equal(equipped.faces.hasAlpha, false);

    delete local.equipment;
    delete remote.equipment;
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), unarmed);
    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), equipped);
    assert.equal(requests.size, 3);
    renderer.dispose();
    assert.equal(released.length, 2);
});

test("crowd idle suppression keeps a sorted rest model and resumes the shared pose", async () => {
    const {renderer, uploads, finish, released} = rendererFixture({frame: () => translatedFrame});
    const movementPose = {seqId: 808, frame: 0, frameId: 7 << 16};
    const [local, observed, target] = [0, 1, 2].map(id => ({id, path: {queue: [], movementPose}}));
    const actors = [local, observed, target];
    local.combatTargetPlayerIndex = target.id;
    renderer.update(local, new Map([[1, observed], [2, target]]));
    await finish("default");
    const draw = () => renderer.preparePoses(actors, 0, 500, local);
    draw();
    await new Promise(resolve => setImmediate(resolve));
    const poses = draw();
    assert.equal(poses.get(local), poses.get(target));
    assert.equal(poses.get(local).faces.positions[0], -16);
    assert.equal(poses.get(observed).faces.positions[0], -32);
    observed.path.active = true;
    assert.equal(draw().get(observed), poses.get(local));
    observed.path.active = false;
    observed.worldViewId = 1;
    assert.equal(draw().get(observed), poses.get(local));
    assert.equal(uploads.length, 2);
    renderer.dispose();
    assert.deepEqual(released, uploads.map(upload => upload.buffer));
});

test("a streaming frame draws the new rest mesh, then shares an ordered pose until the replacement loads", async () => {
    const pendingFrames = Promise.withResolvers();
    const requests = [];
    const { renderer, uploads, finish } = rendererFixture({
        sequences: {808: {frameLengths: [10, 10], frameIds: [7 << 16, 8 << 16], frameStep: 1, maxLoops: null}},
        frame(id) { requests.push(id); return pendingFrames.promise; },
    });
    const local = { id: 0, name: "Local", equipment: "first" };
    const remote = { id: 1, name: "Remote", equipment: "first" };
    const players = new Map([[1, remote]]);
    const draw = (now, actors = [local, remote]) => renderer.preparePoses(actors, now);
    renderer.update(local, players);
    await finish("first");
    const base = renderer.resolveRenderableAppearance(local);
    draw(0);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(draw(20).get(local), base);
    assert.equal(draw(20).get(remote), base);
    assert.equal(uploads.length, 1);
    pendingFrames.resolve({baseId: 10, types: [2, 5], labels: [[0], [1]],
        transforms: [[0, [0, 16, 0]], [1, [10, 0, 0]]]});
    await new Promise(resolve => setImmediate(resolve));
    const posed = draw(40);
    assert.equal(posed.get(local), posed.get(remote));
    assert.notEqual(posed.get(local).buffer, base.buffer);
    assert.notDeepEqual(posed.get(local).faces.positions, base.faces.positions);
    assert.equal(posed.get(local).faces.hasAlpha, false);
    assert.equal(uploads.length, 2);

    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(draw(60).get(local), posed.get(local));
    await finish("second", { ...mesh, faceSkins: [1] });
    const posedCpu = draw(80);
    assert.equal(posedCpu.get(local), posedCpu.get(remote));
    assert.equal(posedCpu.get(local).faces.hasAlpha, true);
    assert.equal(uploads.length, 4); // two rest meshes, one shared pose each
    // A client cycle inside the same keyframe reuses the posed geometry.
    assert.equal(draw(100).get(local), posedCpu.get(local));
    assert.equal(uploads.length, 4);
    assert.equal(Math.round(uploads.at(-1).geometry[8] * 2048) & 255, 80);
    assert.deepEqual(requests, [7 << 16]);
    draw(240);
    assert.deepEqual(requests.slice(1), [8 << 16]);
    renderer.dispose();
});

test("raft helm and land actions share exact uploaded positions across views", async () => {
    const turn = {baseId: 1, types: [2], labels: [[0]], transforms: [[0, [0, 16, 0]]]};
    const {renderer, uploads, finish} = rendererFixture({frame: () => turn});
    const action = {seqId: 13341, frame: 0, frameId: 7 << 16};
    const rider = {id: 0, name: "Rider", onWorldEntity: true, path: {queue: [], actionPose: action}};
    const otherRider = {id: 1, name: "Deck observer", worldViewId: 5, path: {queue: [], actionPose: action}};
    const land = {id: 2, name: "On land", path: {queue: [], actionPose: action}};
    const actors = [rider, otherRider, land];
    renderer.update(rider, new Map(actors.slice(1).map(actor => [actor.id, actor])));
    await finish("default");
    renderer.preparePoses(actors, 0);
    await new Promise(resolve => setImmediate(resolve));
    const poses = renderer.preparePoses(actors, 20);
    assert.equal(poses.get(rider), poses.get(otherRider));
    assert.equal(poses.get(land), poses.get(rider));
    assert.equal(uploads.length, 2);
    const geometry = uploads.find(upload => upload.buffer === poses.get(rider).buffer).geometry;
    // fq.on rotates (-32, 0, -32) by 16 frame units with a float sine and cosine.
    assert.deepEqual([geometry[0], geometry[2]], [-0.3266407251358032, -0.13529901206493378]);
    const {positions, corners} = poses.get(rider).faces;
    for (const [i, vertex] of corners.entries()) {
        for (let axis = 0; axis < 3; axis++) {
            assert.equal(geometry[9 * i + axis], positions[3 * vertex + axis] / 128);
        }
    }
    assert.equal(renderer.preparePoses(actors, 40).get(rider), poses.get(rider));
    for (const seqId of [13340, 13342, 13343, 13344]) {
        rider.path.actionPose = {...action, seqId};
        assert.ok(renderer.preparePoses([rider], 60).get(rider).faces);
    }
    renderer.dispose();
});

test("skeletal movement samples stream independently and share their CPU geometry", async () => {
    const id = (7 << 16) | 3;
    const pending = Promise.withResolvers();
    const requests = [];
    const { renderer, uploads, finish } = rendererFixture({
        sequences: {200: {skeletalId: id, skeletalDuration: 3, frameStep: 2, maxLoops: 2}},
        skeletal(key) { requests.push(key); return pending.promise; },
    });
    const anim = [200];
    const local = { id: 0, name: "Local", equipment: "first", anim };
    const remote = { id: 1, name: "Remote", equipment: "first", anim };
    renderer.update(local, new Map([[1, remote]]));
    await finish("first", { ...mesh, boneWeights: [[[0, 255]], [[0, 127], [1, 128]], []] });
    const draw = now => renderer.preparePoses([local, remote], now);
    const base = renderer.resolveRenderableAppearance(local);
    draw(0);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(draw(20).get(local), base);

    const identity = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];
    const curve = values => [false, values.map((value, tick) => [tick, value, 1, 0, 1, 0])];
    pending.resolve(new SkeletalSeq({
        parents: [-1, 0],
        defaults: [[0, 0, 0, 0, 0, 0, 1, 1, 1], [0, 0, 0, 0, 0, 0, 1, 1, 1]],
        inverseBind: [identity, identity],
        boneCurves: {
            0: { 3: curve([0, 32, 64]), 4: curve([0, 16, 32]), 5: curve([0, 8, 16]) },
            1: { 3: curve([0, 32, 64]) },
        },
        alphaCurves: [[[0], curve([0, 0.5, 1])]],
    }));
    await new Promise(resolve => setImmediate(resolve));
    const posed = draw(20);
    assert.equal(posed.get(local), posed.get(remote));
    assert.equal(posed.get(local).faces.hasAlpha, true);
    assert.notEqual(posed.get(local).buffer, base.buffer);
    const geometry = uploads.at(-1).geometry;
    assert.equal(geometry[0], 0);
    assert.equal(geometry[1], 16 / 128);
    assert.equal(geometry[2], -40 / 128);
    assert.ok(Math.abs(geometry[9] - (64 + 32 * 128 / 255) / 128) < 1e-6);
    assert.equal(geometry[20], 32 / 128);
    assert.ok((Math.round(geometry[8] * 2048) & 255) > 0);
    draw(40);
    assert.equal(draw(60).get(local), posed.get(local)); // loop tail
    draw(80);
    assert.notEqual(draw(100).get(local), posed.get(local)); // reset at maxLoops
    assert.deepEqual(requests, [id]);
    renderer.dispose();
});

test("action hand models respect delay, cancellation and late base completion for both players", async () => {
    const { renderer, finish, requests } = rendererFixture({sequences: {
        621: {frameIds: [1], frameLengths: [4], frameStep: 0, maxLoops: null, leftHandItem: 0, rightHandItem: 815},
    }});
    const equipment = "-1,-1,-1,4151,-1,8844,-1,-1,-1,-1,-1,-1";
    const holding = "-1,-1,-1,303,-1,-1,-1,-1,-1,-1,-1,-1";
    const action = { stamp: 1, seqId: 621, delay: 1, age: 0 };
    const actors = [0, 1].map(id => ({ id, name: String(id), equipment, action }));
    const update = () => renderer.update(actors[0], new Map([[1, actors[1]]]));
    const appearances = now => Array.from(renderer.preparePoses(actors, now).values(), model => model.appearance);
    update();
    await finish(equipment);
    appearances(0);
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(appearances(0), [equipment, equipment]);
    assert.equal(requests.has(holding), false);
    assert.deepEqual(appearances(20), [equipment, equipment]);
    update();
    assert.equal(requests.get(holding).signal.aborted, false);
    actors[0].action = { ...action, seqId: -1, stamp: 2 };
    await finish(holding);
    assert.deepEqual(appearances(40), [equipment, holding]);
    assert.deepEqual(appearances(160), [equipment, equipment]);
    assert.deepEqual(actors.map(actor => actor.equipment), [equipment, equipment]);
    renderer.dispose();
});

test("players with identical gear keep distinct designs during stationary updates and actions", async () => {
    const { getCacheKey } = await import("../web/rs/config/player/PlayerAppearance.js");
    const { withActionSeqHandItems } = await import("../web/rs/config/player/Equipment.js");
    const { renderer, finish, requests } = rendererFixture();
    const tile = { x: 64, z: 64, level: 0 };
    const local = moveActor(undefined, { ...tile, id: 0 }, 0, false);
    const design = "1~45,296,56,61,67,70,79~1,1,1,1,1";
    const remote = moveActor({ ...local, id: 1 }, { ...tile, design }, 20, false);
    renderer.update(local, new Map([[remote.id, remote]]));
    assert.ok(requests.has("default"));
    assert.ok(requests.has("default~" + design));
    await finish("default~" + design);
    assert.equal(renderer.resolveRenderableAppearance(remote).appearance, "default~" + design);
    const held = withActionSeqHandItems("default", { sequence: { rightHandItem: 815 } });
    assert.equal(getCacheKey(remote, held), held + "~" + design);
    assert.equal(getCacheKey(moveActor(remote, tile, 40, false)), "default");
    renderer.dispose();
});

test("transformed players animate server actions on the NPC base and ignore hand items", async () => {
    const { renderer, finish, requests, uploads } = rendererFixture({
        sequences: {422: {frameIds: [7 << 16], frameLengths: [5], frameStep: 0, rightHandItem: 815}},
        frame: () => translatedFrame,
    });
    const players = [0, 1].map(id => ({ id, npcTransformationId: 3010, anim: [-1],
        action: { stamp: 1, seqId: 422, delay: 0, age: 0 } }));
    const draw = () => renderer.preparePoses(players, 0);
    renderer.update(players[0], new Map([[1, players[1]]]));
    await finish("npc-3010");
    for (let i = 0; i < 2; i++) {
        draw();
        await new Promise(resolve => setImmediate(resolve));
    }
    const posed = draw();
    assert.equal(posed.get(players[0]), posed.get(players[1]));
    assert.equal(posed.get(players[0]).faces.positions[0], -16);
    assert.equal(uploads[1].opaqueEnd, undefined);
    assert.notDeepEqual(uploads[0].geometry, uploads[1].geometry);
    assert.deepEqual([...requests.keys()], ["default", "npc-3010"]);
    players[1].npcTransformationId = -1;
    assert.equal(draw().has(players[1]), false);
    renderer.dispose();
});

test("ordinary NPC combat poses belong to the attacking instance and expire after playback", async () => {
    const { renderer, finish, uploads } = rendererFixture({
        sequences: {5849: {frameIds: [7 << 16], frameLengths: [5], frameStep: 0, maxLoops: null}},
        frame: () => translatedFrame,
    });
    const { moveNpc, updateNpcClient } = await import("../web/game/movement/NpcClientTick.js");
    const attacker = moveNpc(undefined, { id: 10, type: 2790, modelType: 2790, x: 0, z: 0,
        rotation: 0, turnSpeed: 32, seqType: {frameIds: [7 << 16], frameLengths: [5], frameStep: 0},
        action: { stamp: 1, seqId: 5849, age: 0, delay: 1 } }, 0);
    const advance = time => updateNpcClient(attacker, {}, new Map(), new Map(), time);
    const idle = { id: 11, type: 2790, modelType: 2790 };
    renderer.npcActions.update(new Map([[10, attacker], [11, idle]]), 0);
    await finish("action-2790");
    assert.equal(renderer.npcActions.getFrameGeometry(attacker, 0), undefined);
    advance(20);
    renderer.npcActions.getFrameGeometry(attacker, 20);
    await new Promise(resolve => setImmediate(resolve));
    advance(40);
    assert.ok(renderer.npcActions.getFrameGeometry(attacker, 40));
    assert.notDeepEqual(uploads[1].geometry, uploads[0].geometry);
    assert.equal(uploads[0].opaqueEnd, 0);
    assert.equal(uploads[1].opaqueEnd, 0);
    assert.equal(renderer.npcActions.getFrameGeometry(idle, 40), undefined);
    advance(200);
    assert.equal(renderer.npcActions.getFrameGeometry(attacker, 200), undefined);
    renderer.dispose();
});

test("a masked NPC action waits for the requested movement partner", async () => {
    const pending = Promise.withResolvers();
    const { renderer, finish, uploads } = rendererFixture({
        frame: id => id === (8 << 16) ? pending.promise : translatedFrame,
    });
    const npc = { spawn: {}, modelType: 2790, movementSet: new Map([["idle", 5852]]),
        movementTrack: {seqId: 5848, type: {frameIds: [8 << 16]}, frameIndex: 0},
        sequenceTrack: {seqId: 5849, type: {frameIds: [7 << 16], masks: [1]}, frameIndex: 0} };
    renderer.npcActions.update(new Map([[1, npc]]));
    await finish("action-2790");
    const base = renderer.npcActions.getFrameGeometry(npc, 0);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(renderer.npcActions.getFrameGeometry(npc, 20), base);
    assert.equal(uploads.length, 1);
    pending.resolve(translatedFrame);
    await new Promise(resolve => setImmediate(resolve));
    assert.notEqual(renderer.npcActions.getFrameGeometry(npc, 40), base);
    assert.equal(uploads.length, 2);
    renderer.dispose();
});

test("player tracks an NPC, releases the lock, and consumes a door angle once on arrival", async () => {
    const {receiveUpdate, updateInteractionRotations} = await import("../web/game/movement/PlayerMovementSync.js");
    const {updateClient} = await import("../web/game/ecs/PlayerEcs.js");
    const {actorHeading} = await import("../web/scene_actor.js");
    const tile = { x: 10, z: 10, level: 0 };
    let player = receiveUpdate(undefined, { ...tile, orientation: 512, interactionIndex: 7 }, 0);
    assert.equal(actorHeading(player, 0), -Math.PI / 2);
    const target = { ...tile, x: 12, size: 2 };
    const targets = {getNpc: id => id === 7 ? target : undefined};
    function advance(start, end) {
        for (let now = start; now <= end; now += 20) {
            updateInteractionRotations(player, targets, now);
            updateClient(player, now);
        }
    }
    advance(20, 20);
    const initialTarget = player.path.targetRot;
    target.z += 2;
    advance(40, 100);
    assert.notEqual(initialTarget, player.path.targetRot);
    assert.notEqual(player.path.rotation, player.path.targetRot);
    player = receiveUpdate(player, { ...tile, z: 11, faceDir: 1536, faceDirStamp: 1 }, 200);
    advance(220, 220);
    assert.equal(player.pendingFaceDir, 1536);
    advance(240, 1500);
    assert.equal(player.path.rotation, 1536);
    assert.equal(player.pendingFaceDir, undefined);
    assert.equal(player.interactionIndex, undefined);
    player = receiveUpdate(player, { ...tile, z: 12, faceDir: 1536, faceDirStamp: 1 }, 1500);
    advance(1520, 2600);
    assert.equal(player.path.rotation, 1024);
});


test("stationary player snapshots update and clear the prayer head icon", async () => {
    const {receiveUpdate} = await import("../web/game/movement/PlayerMovementSync.js");
    const tile = {x: 10, z: 10, level: 0};
    const initial = receiveUpdate(undefined, tile, 0);
    const praying = receiveUpdate(initial, {...tile, headIconPrayer: 0}, 20);
    assert.equal(praying.headIconPrayer, 0);
    assert.equal(receiveUpdate(praying, tile, 40).headIconPrayer, undefined);
});
