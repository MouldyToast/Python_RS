import test from "node:test";
import assert from "node:assert/strict";
import { NpcEcs } from "../web/game/ecs/NpcEcs.js";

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
