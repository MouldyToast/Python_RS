import assert from "node:assert/strict";
import test from "node:test";
import { squareNpcInstances, createNpcRenderBundles } from "../web/render/loader/SdMapDataLoader.js";

test("an observer's populated squares group types and transfer crossing NPCs once", () => {
    const cow = { id: 1, type: 2790, x: 63, z: 64, level: 0 };
    const calf = { ...cow, id: 2 };
    const upstairs = { ...cow, id: 3, level: 1 };
    const models = new Map([[2790, {}]]);
    let observed = [cow, calf, upstairs];
    const square = x => createNpcRenderBundles(squareNpcInstances(observed, x, 1, 0), models);
    assert.deepEqual(square(0), [{ template: models.get(2790), instances: [cow, calf] }]);
    cow.x++;
    assert.deepEqual(square(0)[0].instances, [calf]);
    assert.deepEqual(square(1)[0].instances, [cow]);
    observed = [upstairs];
    assert.deepEqual(square(0), []);
    assert.deepEqual(square(1), []);
});

test("an overlay square takes precedence over an explicit instance owner", () => {
    const npc = { x: 0, z: 0, level: 0, ownerMapId: (12 << 8) + 13 };
    assert.deepEqual(squareNpcInstances([npc], 12, 13, 0), [npc]);
    npc.worldViewId = 2;
    assert.deepEqual(squareNpcInstances([npc], 12, 13, 0), []);
    assert.deepEqual(squareNpcInstances([npc], 202, 202, 0), [npc]);
});

import { OsrsClient } from "../web/game/OsrsClient.js";
import { NpcInstanceFlushController } from "../web/game/npc/NpcInstanceFlushController.js";

test("re-add transfers view ownership and a reused slot starts in the root world", () => {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    const metadata = [{ id: 7, baseType: 42, type: 42 }];
    let identity;
    for (const [index, view] of [-1, 5, -1, 5, -1].entries()) {
        const reused = index === 4;
        client.applyNpcInfoFrame({spawns:[{npcId:7,typeId:42,tileX:3200,tileY:3200,level:0,
            teleport:true,rot:0,worldViewId:view}], removals:reused ? [7] : [], movements:[],
            updateBlocks:new Map(index === 0 ? [[7,{seq:{id:10,delay:0},faceEntity:65538}]] : [])}, index*600,index);
        const [actor] = ecs.visibleNpcs(metadata,index*600);
        if (!index) identity = actor.spawn;
        assert.equal(actor.spawn === identity,!reused);
        assert.equal(actor.interactionIndex,reused ? -1 : 65538);
        assert.equal(actor.action?.seqId,reused ? undefined : 10);
        assert.equal(squareNpcInstances([actor],50,50,0).length,view < 0 ? 1 : 0);
        assert.equal(squareNpcInstances([actor],205,205,0).length,view === 5 ? 1 : 0);
    }
});

test("worker instance flush serializes entry, exit and removal snapshots", async () => {
    const calls = [];
    let finish;
    const controller = new NpcInstanceFlushController({setNpcInstances(instances) {
        calls.push(instances);
        return new Promise(resolve => { finish = resolve; });
    }});
    const npc = {id:7,type:42,x:3200,z:3200,level:0,worldViewId:-1};
    const done = controller.scheduleFlush([npc]);
    await Promise.resolve();
    npc.worldViewId = 5;
    controller.scheduleFlush([npc]);
    npc.worldViewId = -1;
    controller.scheduleFlush([]);
    assert.equal(calls.length,1);
    assert.equal(calls[0][0].worldViewId,-1);
    finish();
    await Promise.resolve();
    assert.deepEqual(calls[1],[]);
    finish();
    await done;
    controller.scheduleFlush([npc]);
    controller.clearLocal();
    await Promise.resolve();
    assert.equal(calls.length,2);
});

test("installed ownership follows root slots through replacement, reuse and exit", () => {
    const client = new OsrsClient();
    let installed;
    const renderer = {instanceNpcOwner: () => installed};
    client.setRenderer(renderer);
    const packet = {spawns:[{npcId:7,typeId:2790,tileX:3200,tileY:3202,level:0,rot:0}],
        removals:[], movements:[], updateBlocks:new Map([[7,{faceEntity:65538}]])};
    client.applyNpcInfoFrame(packet, 0, 0);
    const first = client.npcEcs.actors.get(7);
    client.applyNpcInfoFrame({...packet, spawns:[{...packet.spawns[0],worldViewId:2}]}, 0, 0, 2);
    installed = 12851;
    client.rehomeNpcs();
    assert.equal(first.ownerMapId, installed);
    assert.equal(client.npcEcs.actors.get(3 * 65536 + 7).ownerMapId, undefined);
    installed = 12852;
    client.rehomeNpcs();
    assert.equal(first.ownerMapId, installed);
    assert.equal(first.interactionIndex, 65538);
    client.applyNpcInfoFrame({...packet, removals:[7], updateBlocks:new Map()}, 600, 1);
    const replacement = client.npcEcs.actors.get(7);
    assert.notEqual(replacement.spawn, first.spawn);
    assert.equal(replacement.ownerMapId, installed);
    assert.equal(replacement.interactionIndex, -1);
    assert.equal(replacement.sequenceTrack, undefined);
    installed = undefined;
    client.rehomeNpcs();
    assert.equal(replacement.ownerMapId, undefined);
    assert.deepEqual(squareNpcInstances([replacement], 50, 50, 0), [replacement]);
});
