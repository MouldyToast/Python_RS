import test from "node:test";
import assert from "node:assert/strict";
import { actorPosition } from "../web/scene_actor.js";
import { NpcEcs } from "../web/game/ecs/NpcEcs.js";
import { interpolateRotation, moveNpc, updateNpcClient } from "../web/game/movement/NpcClientTick.js";
import { computeFacingRotation } from "../web/game/utils/rotation.js";

test("NPC tiles and sequence starts follow observer frames while the morph is hidden", () => {
    const ecs = new NpcEcs();
    const frame = { spawns: [{ npcId: 7, typeId: 3, tileX: 99, tileY: 51, level: 2, rot: 512 }],
        movements: [], removals: [], updateBlocks: new Map() };
    ecs.applyNpcInfoFrame(frame, 100, 1);
    const metadata = [{id: 7, baseType: 3, type: 13}];
    assert.equal(ecs.visibleNpcs(metadata, 100)[0].direction, 3);
    ecs.applyNpcInfoFrame({ ...frame, spawns: [], movements: [{ npcId: 7, directions: [4, 6] }],
        updateBlocks: new Map([[7, { seq: { id: 422, delay: 3 } }]]) }, 200, 2);
    assert.deepEqual(ecs.visibleNpcs([], 200), []);
    const [npc] = ecs.visibleNpcs(metadata, 300);
    assert.deepEqual([npc.x, npc.z, npc.action.seqId, npc.action.age], [100, 52, 422, 5]);
    ecs.applyNpcInfoFrame({ ...frame, removals: [7], spawns: [{ ...frame.spawns[0], typeId: 4 }] }, 400, 3);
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

test("explicit facing reset survives metadata for an observer who joined during combat", () => {
    const ecs = new NpcEcs();
    const frame = { spawns: [{npcId: 2, typeId: 5, tileX: 1, tileY: 1, rot: 0, level: 0}],
        movements: [], removals: [], updateBlocks: new Map() };
    const metadata = [{id: 2, type: 5, baseType: 5, interactionIndex: 65540}];
    ecs.applyNpcInfoFrame(frame, 0, 1);
    assert.equal(ecs.visibleNpcs(metadata, 0)[0].interactionIndex, 65540);
    ecs.applyNpcInfoFrame({...frame, spawns: [], updateBlocks: new Map([[2,{faceEntity: -1}]])}, 600, 2);
    assert.equal(ecs.visibleNpcs(metadata, 600)[0].interactionIndex, -1);
});

test("NPC follows both sides of a corner and glides across the map-square boundary", () => {
    const ecs = new NpcEcs();
    const empty = {spawns: [], movements: [], removals: [], updateBlocks: new Map()};
    const spawn = {npcId: 7, typeId: 3, tileX: 63, tileY: 50, level: 0, rot: 1536};
    const metadata = [{id: 7, baseType: 3, type: 3, turnSpeed: 0, size: 2}];
    ecs.applyNpcInfoFrame({...empty, spawns: [spawn]}, 0, 1);
    let [snapshot] = ecs.visibleNpcs(metadata, 0);
    let actor = moveNpc(undefined, snapshot, 0);
    ecs.applyNpcInfoFrame({...empty, movements: [{npcId: 7, directions: [4, 6], traversals: [1, 2]}]}, 10, 2);
    [snapshot] = ecs.visibleNpcs(metadata, 10);
    actor = moveNpc(actor, snapshot, 10);
    actor = moveNpc(actor, snapshot, 10);
    assert.equal(actor.path.queue.length, 2);
    const tick = t => updateNpcClient(actor, {}, new Map(), new Map(), t * 20);
    tick(31);
    assert.deepEqual([actor.path.x, actor.path.z], [63 * 128 + 128 + 124, 51 * 128]);
    tick(32);
    assert.equal(actor.path.queue.length, 1);
    assert.equal(actor.gait, "run");
    tick(33);
    assert.deepEqual(actorPosition(actor, 670), {x: 64, z: 50 + 4 / 128});
    ecs.applyNpcInfoFrame({...empty, spawns: [{...spawn, tileX: 65, teleport: true}]}, 680, 3);
    actor = moveNpc(actor, ecs.visibleNpcs(metadata, 680)[0], 680);
    assert.equal(actor.path.queue.length, 0);
    assert.deepEqual(actorPosition(actor, 680), {x: 65, z: 50});
});
