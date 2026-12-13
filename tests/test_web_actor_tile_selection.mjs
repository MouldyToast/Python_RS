import assert from "node:assert/strict";
import test from "node:test";
import { receiveUpdate } from "../web/game/movement/PlayerMovementSync.js";
import { ensureActorTileSelectionForFrame } from "../web/render/render/overlays4.js";
import { shouldRenderNpcFromMap, shouldRenderPlayerIndex } from "../web/render/render/tick2.js";

test("one centred actor wins by TSPS pass priority and equal-priority NPCs keep observer order", () => {
    const tile = {x: 3223, z: 3218, level: 0};
    const local = {...tile, serverId: 1, combatTargetPlayerIndex: 3};
    const other = {...tile, serverId: 2}, target = {...tile, serverId: 3};
    const actors = [2, 1, 1, 0].map((drawPriority, id) => ({...tile, size: 1, id, drawPriority}));
    const npcs = new Map(actors.map(npc => [npc.id, npc]));
    const bundles = [{ template: {animationReady: true}, instances: actors }];
    const visible = players => {
        const selection = ensureActorTileSelectionForFrame(local, players, npcs, bundles, 0);
        return [...players.filter(p => shouldRenderPlayerIndex(selection, p)),
            ...actors.filter(n => shouldRenderNpcFromMap(selection, n))];
    };
    assert.deepEqual(visible([other, target]), []);
    local.x++;
    assert.deepEqual(visible([other, target]), [target]);
    assert.deepEqual(visible([other]), [actors[3]]);
    actors[3].drawPriority = 2;
    assert.deepEqual(visible([other]), [other]);
    assert.deepEqual(visible([]), [actors[1]]);
    actors[2].size = 2;
    actors[3].x += 1 / 128;
    assert.deepEqual(visible([]), actors.slice(1));
});


test("a stationary player receives combat-target changes between draws", () => {
    const snapshot = {x: 10, z: 10, level: 0, combatTargetPlayerIndex: -1};
    const local = receiveUpdate(undefined, snapshot, 0);
    const updated = receiveUpdate(local, {...snapshot, combatTargetPlayerIndex: 3}, 600);
    assert.equal(updated.combatTargetPlayerIndex, 3);
    assert.equal(receiveUpdate(updated, snapshot, 1200).combatTargetPlayerIndex, -1);
});
