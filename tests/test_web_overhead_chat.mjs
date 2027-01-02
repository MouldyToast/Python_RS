import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { getOverheadChat, stampPlayerUpdate } from "../web/game/ecs/PlayerEcs.js";
import { receiveUpdate } from "../web/game/movement/PlayerMovementSync.js";

function fixture() {
    const local = { serverId: 1, allocation: 3, level: 0, x: 3200, z: 3200 };
    const other = { ...local, serverId: 2, allocation: 1 };
    const queue = [], history = [];
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        getPlayerPosition: () => local, visiblePlayers: new Map([[2, other]]),
        enqueueWidgetWork: work => queue.push(work),
        addGameMessage: (...line) => history.push(line),
    });
    const send = (messages, now = 1019) =>
        client.applyServerPacket({type: "player_public_chat", messages}, now);
    return { local, other, send, queue, history, client };
}

const line = { serverId: 2, allocation: 1, name: "Bob", text: "  hELLO! <hi>  ",
    colorId: 14, effectId: 1, pattern: [1, 35] };

test("chat binds before movement copies the snapshot and history runs exactly once", () => {
    const { local, other, send, queue, history } = fixture();
    send([line, {...line, serverId: 1, allocation: 3, name: "Me", text: "café"}]);
    const actor = receiveUpdate(undefined, other, 1019);
    assert.deepEqual(getOverheadChat(actor, 50), {
        text: "Hello! <lt>hi<gt>", colorId: 14, effectId: 1, pattern: [1, 35], endCycle: 200,
    });
    assert.equal(local.overheadChat.text, "Café");
    assert.equal(history.length, 0);
    queue.shift()();
    assert.deepEqual(history, [["Hello! <lt>hi<gt>", 2, "Bob"], ["Café", 2, "Me"]]);
});

test("movement, teleport and replacement preserve only the current 150-cycle line", () => {
    const { other, send } = fixture();
    send([line]);
    const next = {serverId: 2, allocation: 1, x: 3201, z: 3200, level: 0};
    const moved = stampPlayerUpdate({...next}, 1619, other);
    const jumped = stampPlayerUpdate({...next, gait: "teleport"}, 2219, moved);
    assert.equal(getOverheadChat(jumped, 199), other.overheadChat);
    assert.equal(getOverheadChat(jumped, 200), undefined);
    assert.equal(stampPlayerUpdate({...next}, 4000, jumped).overheadChat, undefined);
    send([{...line, text: "again"}], 1619);
    assert.equal(getOverheadChat(other, 229).text, "Again");
    assert.equal(getOverheadChat(other, 230), undefined);
});

test("absence, slot reuse and name-only history cannot attach stale chat", () => {
    const { local, other, send, client, queue, history } = fixture();
    send([line]);
    const fresh = stampPlayerUpdate({serverId: 2, allocation: 2}, 1600, other);
    assert.equal(fresh.overheadChat, undefined);
    client.visiblePlayers.set(2, fresh);
    send([line, {name: "Me", text: "history"}]);
    client.visiblePlayers.clear();
    send([line]);
    for (const work of queue) work();
    assert.equal(fresh.overheadChat, undefined);
    assert.equal(local.overheadChat, undefined);
    assert.equal(history.length, 4);
});
