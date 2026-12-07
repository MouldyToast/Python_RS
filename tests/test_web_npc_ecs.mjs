import test from "node:test";
import assert from "node:assert/strict";
import { actorPosition } from "../web/scene_actor.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { interpolateRotation, moveNpc, updateNpcClient } from "../web/game/movement/NpcClientTick.js";
import { computeFacingRotation } from "../web/game/utils/rotation.js";
import { ArchiveNpcTypeLoader } from "../web/rs/config/npctype/NpcTypeLoader.js";

test("NPC tiles and sequence starts follow observer frames while the morph is hidden", () => {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    const frame = { spawns: [{ npcId: 7, typeId: 3, tileX: 99, tileY: 51, level: 2, rot: 512 }],
        movements: [], removals: [], updateBlocks: new Map() };
    client.applyNpcInfoFrame(frame, 100, 1);
    const metadata = [{id: 7, baseType: 3, type: 13}];
    assert.equal(ecs.visibleNpcs(metadata, 100)[0].direction, 3);
    client.applyNpcInfoFrame({ ...frame, spawns: [], movements: [{ npcId: 7, directions: [4, 6] }],
        updateBlocks: new Map([[7, { seq: { id: 422, delay: 3 } }]]) }, 200, 2);
    assert.deepEqual(ecs.visibleNpcs([], 200), []);
    const [npc] = ecs.visibleNpcs(metadata, 300);
    assert.deepEqual([npc.x, npc.z, npc.action.seqId, npc.action.age], [100, 52, 422, 5]);
    client.applyNpcInfoFrame({ ...frame, removals: [7], spawns: [{ ...frame.spawns[0], typeId: 4 }] }, 400, 3);
    assert.deepEqual(ecs.visibleNpcs(metadata, 400), []);
    assert.equal(ecs.visibleNpcs([{ ...metadata[0], baseType: 4 }], 400)[0].action, undefined);
});

test("NPC interaction rotation follows the local or remote player on client cycles", () => {
    const local = { serverId: 9, x: 10, z: 9, level: 0 };
    const remote = { x: 12, z: 10.5, level: 0, from: { x: 11, z: 11.5 }, started: 0, ends: 600 };
    const players = new Map([[8, remote]]);
    const npcs = new Map();
    const snapshot = { steps: [], stepId: 0, x: 10, z: 10, size: 2, level: 0, interactionIndex: 65544, rotation: 0, turnSpeed: 32 };
    const npc = moveNpc(undefined, snapshot, 0);
    updateNpcClient(npc, local, players, npcs, 20);
    assert.equal(npc.rotation, 2016);
    const first = npc.targetRot;
    updateNpcClient(npc, local, players, npcs, 600);
    assert.notEqual(npc.targetRot, first);
    assert.equal(npc.targetRot, 1536);
    const changed = moveNpc(npc, { ...snapshot, interactionIndex: 65545 }, 600);
    updateNpcClient(changed, local, players, npcs, 620);
    assert.equal(changed.targetRot, computeFacingRotation(64, 192));
    const walking = moveNpc(changed, { ...snapshot, x: 11, stepId: 1, steps: [{id: 1, x: 11, z: 10, traversal: 1}], interactionIndex: -1 }, 620);
    updateNpcClient(walking, local, players, npcs, 640);
    assert.equal(walking.targetRot, 1536);
});

test("NPC turn speed, dead zone, wraparound and half-turn match NpcClientTick", () => {
    assert.equal(interpolateRotation(0, 1024, 32), 2016);
    assert.equal(interpolateRotation(2040, 8, 32), 8);
    assert.equal(computeFacingRotation(2, 1), undefined);
    const npc = moveNpc(undefined, {x: 4, z: 4, level: 0, rotation: 768, turnSpeed: 0}, 0);
    updateNpcClient(npc, {}, new Map(), new Map(), 1000);
    assert.equal(npc.targetRot, 768);
    assert.equal(npc.rotation, 0);
});

test("NPC entity lock and reset are owned by decoded blocks", () => {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    const frame = { spawns: [{npcId: 2, typeId: 5, tileX: 1, tileY: 1, rot: 0, level: 0}],
        movements: [], removals: [], updateBlocks: new Map() };
    const metadata = [{id: 2, type: 5, baseType: 5, interactionIndex: 65540}];
    client.applyNpcInfoFrame(frame, 0, 1);
    assert.equal(ecs.visibleNpcs(metadata, 0)[0].interactionIndex, -1);
    client.applyNpcInfoFrame({...frame, spawns: [], updateBlocks: new Map([[2,{faceEntity: 65540}]])}, 300, 1);
    assert.equal(ecs.visibleNpcs(metadata, 300)[0].interactionIndex, 65540);
    client.applyNpcInfoFrame({...frame, spawns: [], updateBlocks: new Map([[2,{faceEntity: -1}]])}, 600, 2);
    assert.equal(ecs.visibleNpcs(metadata, 600)[0].interactionIndex, -1);
});

test("NPC follows both sides of a corner and glides across the map-square boundary", () => {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    const empty = {spawns: [], movements: [], removals: [], updateBlocks: new Map()};
    const spawn = {npcId: 7, typeId: 3, tileX: 63, tileY: 50, level: 0, rot: 1536};
    const metadata = [{id: 7, baseType: 3, type: 3, turnSpeed: 0, size: 2}];
    client.npcTypes.set(3, metadata[0]);
    client.applyNpcInfoFrame({...empty, spawns: [spawn]}, 0, 1);
    let [snapshot] = ecs.visibleNpcs(metadata, 0);
    let actor = snapshot;
    client.applyNpcInfoFrame({...empty, movements: [{npcId: 7, directions: [4, 6], traversals: [1, 2]}]}, 10, 2);
    [snapshot] = ecs.visibleNpcs(metadata, 10);
    actor = snapshot;
    assert.equal(actor.path.queue.length, 2);
    const tick = t => updateNpcClient(actor, {}, new Map(), new Map(), t * 20);
    tick(31);
    assert.deepEqual([actor.path.x, actor.path.z], [63 * 128 + 128 + 124, 51 * 128]);
    tick(32);
    assert.equal(actor.path.queue.length, 1);
    assert.equal(actor.gait, "run");
    tick(33);
    assert.deepEqual(actorPosition(actor, 670), {x: 64, z: 50 + 4 / 128});
    client.applyNpcInfoFrame({...empty, spawns: [{...spawn, tileX: 65, teleport: true}]}, 680, 3);
    actor = ecs.visibleNpcs(metadata, 680)[0];
    assert.equal(actor.path.queue.length, 0);
    assert.deepEqual(actorPosition(actor, 680), {x: 65, z: 50});
});

test("an NPC attack blocks its existing path, completes offscreen and releases two queued steps", () => {
    const base = {x: 0, z: 0, size: 1, rotation: 1536, turnSpeed: 32, stepId: 0, steps: []};
    let npc = moveNpc(undefined, base, 0);
    const steps = [1, 2].map(id => ({id, x:id, z:0, traversal:1}));
    const type = {frameIds:[7], frameLengths:[2], frameStep:0, priority:0, precedenceAnimating:0};
    npc = moveNpc(npc, {...base, x:2, stepId:2, steps, seqType:type,
        action:{stamp:1, seqId:42, delay:0}}, 0);
    updateNpcClient(npc, {}, new Map(), new Map(), 60);
    assert.equal(npc.sequenceTrack, undefined);
    assert.equal(npc.movementDelayCounter, 3);
    assert.equal(npc.path.x, 64);
    updateNpcClient(npc, {}, new Map(), new Map(), 80);
    assert.equal(npc.path.x, 72);
    assert.equal(npc.movementDelayCounter, 2);
});

test("a priority-one action cancels on enqueue before the same packet's replacement starts", () => {
    const type = {frameIds:[7], frameLengths:[20], frameStep:0, priority:1, precedenceAnimating:2, forcedPriority:9};
    const base = {x:0, z:0, rotation:0, turnSpeed:32, steps:[], stepId:0, seqType:type,
        action:{stamp:1, seqId:10, delay:0}};
    let npc = moveNpc(undefined, base, 0);
    npc = moveNpc(npc, {...base, seqType:{...type, forcedPriority:1}, action:{stamp:2,seqId:11,delay:0}}, 0);
    assert.equal(npc.sequenceTrack.seqId, 10);
    npc = moveNpc(npc, {...base, x:1, stepId:1, steps:[{id:1,x:1,z:0,traversal:1}],
        seqType:{...type, forcedPriority:1}, action:{stamp:3,seqId:11,delay:0}}, 0);
    assert.equal(npc.sequenceTrack.seqId, 11);
    assert.equal(npc.sequenceTrack.pathLength, 1);
});

test("delay one waits for the snapshotted path before a skeletal NPC action advances", () => {
    const type = {skeletalId:7, skeletalDuration:3, frameStep:0, priority:2, precedenceAnimating:1};
    const base = {x:0, z:0, rotation:1536, turnSpeed:0, steps:[], stepId:0, seqType:type};
    let npc = moveNpc(undefined, base, 0);
    npc = moveNpc(npc, {...base, x:1, stepId:1, steps:[{id:1,x:1,z:0,traversal:1}],
        action:{stamp:1, seqId:10, delay:2}}, 0);
    updateNpcClient(npc, {}, new Map(), new Map(), 620);
    assert.deepEqual([npc.sequenceTrack.delay, npc.sequenceTrack.frameIndex, npc.sequenceTrack.pathLength], [1,0,1]);
    updateNpcClient(npc, {}, new Map(), new Map(), 640);
    assert.deepEqual([npc.sequenceTrack.delay, npc.sequenceTrack.frameIndex, npc.sequenceTrack.pathLength], [0,1,0]);
    updateNpcClient(npc, {}, new Map(), new Map(), 680);
    assert.equal(npc.sequenceTrack, undefined);
});

test("exact move waits for its start and clears on its end cycle", async () => {
    const { applyNpcExactMove } = await import("../web/game/sync/NpcExactMove.js");
    const { stepExactMove } = await import("../web/game/ecs/NpcEcs.js");
    const { npcEcs } = new OsrsClient();
    const actor = { x: 100, z: 200, size: 1, rotation: 0, path: { queue: [] } };
    npcEcs.actors.set(7, actor);
    applyNpcExactMove(npcEcs, 7, { startDeltaX: -1, startDeltaY: 1,
        endDeltaX: 2, endDeltaY: -2, startCycle: 302, endCycle: 305, direction: 1536 });
    for (const cycle of [301, 302]) {
        stepExactMove(actor, cycle);
        assert.deepEqual([actor.path.x, actor.path.z, actor.rotation], [99*128+64,201*128+64,0]);
    }
    stepExactMove(actor, 303);
    assert.deepEqual([actor.path.x,actor.path.z,actor.rotation],[100*128+64,200*128+64,1536]);
    stepExactMove(actor, 305);
    assert.deepEqual([actor.path.x,actor.path.z,actor.glide],[102*128+64,198*128+64,undefined]);
});

test("inherited idle and delayed action start before scene installation in both definition modes", async () => {
    const definitions = new Map([[808, {frameIds: [1], frameLengths: [8]}],
        [422, {frameIds: [2, 3], frameLengths: [2, 3]}],
        [819, {frameIds: [4], frameLengths: [4]}]]);
    for (const resident of [true, false]) {
        const client = new OsrsClient();
        const ecs = client.npcEcs;
        const metadata = {id: 7, baseType: 3500, type: 7284};
        if (resident) {
            ecs.seqTypeLoader = {load: id => definitions.get(id)};
            const files = new Map([
                [3500, Uint8Array.of(13, 3, 40, 0)],
                [7284, Uint8Array.of(13, 255, 255, 0)],
                [7723, Uint8Array.of(13, 3, 51, 0)],
            ]);
            ecs.npcTypeLoader = await new ArchiveNpcTypeLoader({getArchive: async () => files}).init();
        } else {
            ecs.seqTypes = new Map(definitions);
            ecs.setMovementSet("7284-3500", {idle: 808});
            metadata.assetType = "7284-3500";
        }
        client.applyNpcInfoFrame({
            spawns: [{npcId: 7, typeId: 3500, tileX: 10, tileY: 10, level: 0, rot: 0}],
            movements: [], removals: [], updateBlocks: new Map([[7, {seq: {id: 422, delay: 3}}]]),
        }, 200, 2);
        const [actor] = ecs.visibleNpcs([metadata], 200);
        assert.equal(actor.assetType, "7284-3500");
        assert.equal(actor.movementTrack.type, definitions.get(808));
        assert.equal(actor.sequenceTrack.type, definitions.get(422));
        assert.equal(actor.sequenceTrack.startCycle, 10);
        ecs.updateClient({}, new Map(), 240);
        assert.equal(actor.sequenceTrack.delay, 1);
        ecs.updateClient({}, new Map(), 260);
        assert.equal(actor.sequenceTrack.delay, 0);
        assert.equal(actor.sequenceTrack.animTick, 1);
        if (resident) {
            const [newForm] = ecs.visibleNpcs([{...metadata, type: 7723}], 260);
            assert.equal(newForm.assetType, undefined);
            assert.equal(newForm.movementTrack.type, definitions.get(819));
            assert.equal(newForm.sequenceTrack, actor.sequenceTrack);
        }
    }
});

test("NPC eligibility follows the visible form as a slot morphs", () => {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    ecs.hasNpcModel = id => id === 13;
    client.applyNpcInfoFrame({spawns: [{npcId: 7, typeId: 3, tileX: 10, tileY: 10, level: 0, rot: 0}],
        movements: [], removals: [], updateBlocks: new Map()}, 100, 1);
    for (const form of [13, 14, 13]) {
        const [actor] = ecs.visibleNpcs([{id: 7, baseType: 3, type: form}], 100);
        assert.equal(actor.hasModel, form === 13);
    }
    ecs.hasNpcModel = undefined;
    const [legacy] = ecs.visibleNpcs([{id: 7, baseType: 3, type: 13, hasModel: false}], 100);
    assert.equal(legacy.hasModel, false);
});
