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
