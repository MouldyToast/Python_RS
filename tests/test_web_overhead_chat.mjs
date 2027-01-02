import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { getOverheadChat, stampPlayerUpdate } from "../web/game/ecs/PlayerEcs.js";
import { receiveUpdate } from "../web/game/movement/PlayerMovementSync.js";
import { drawActorOverlays, playerOverheadHeight } from "../web/render/render/frame/render.js";
import { OverheadTextOverlay } from "../web/ui/devoverlay/OverheadTextOverlay.js";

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

function overlays(entries, local) {
    const result = {};
    drawActorOverlays({
        osrsClient: {activeWorldEntityIds: [8, 3]},
        overheadPrayerOverlay: {draw: (_, icons) => result.icons = icons},
        overheadTextOverlay: {draw: (_, texts) => result.texts = texts},
    }, {}, entries, 50, local);
    return result;
}

test("speech shares world-view order and reserves space before prayer and NPC icons", () => {
    const local = {serverId: 1, combatTargetPlayerIndex: 4, headIconPrayer: 2};
    const at = (player, text, viewId) => ({player, chat: {text}, viewId, height: 2,
        project: h => [viewId ?? 100, 300 - h * 128]});
    const entries = [at(local, "self"), at({serverId: 4}, "target"),
        at({serverId: 3}, "deck", 3), at({serverId: 2}, "root"),
        {...at(undefined, "moo"), npc: {}, type: {headIconSpriteIds: [8]}},
        at({serverId: 5}, "first deck", 8)];
    const {texts, icons} = overlays([...entries], local);
    assert.deepEqual(texts.map(t => t.text), ["root", "moo", "first deck", "deck", "self", "target"]);
    assert.deepEqual(texts[2].point, [8, 44]);
    assert.deepEqual(icons.map(i => [i.point, i.stack]), [[[100, 29], 10], [[100, 29], 10]]);
    assert.equal(icons[1].headIconPrayer, 2);
    const crowded = [{...entries[3], project: () => undefined}, ...Array(50).fill(entries[3]), entries[0]];
    const capped = overlays(crowded, local);
    assert.equal(capped.texts.length, 50);
    assert.equal(capped.icons[0].stack, 5);
});

test("movement takes precedence over action except at idle, with signed vertical offsets", () => {
    const path = {movementPose: {seqId: 808}, actionPose: {sequence: {verticalOffset: -16}}};
    assert.equal(playerOverheadHeight({path, elevation: 8}, 2), 2 - 8 / 128);
    path.movementPose.seqId = 819;
    assert.equal(playerOverheadHeight({path}, 2, {load: () => ({verticalOffset: 32})}), 2.25);
});

test("overlapping actor speech uses the bold baseline and renders escaped brackets literally", () => {
    const overlay = new OverheadTextOverlay();
    overlay.font = {advances: Array(256).fill(6), ascent: 12, maxAscent: 9};
    overlay.glyphs = Array.from({length: 256}, (_, id) => ({id, x: 0, y: 0}));
    const images = [];
    const line = {point: [100, 100], stack: -2};
    overlay.draw({image: (g,x,y,c,a,tint) => images.push([g.id,x,y,tint])}, [
        {...line, text: "A"}, {...line, text: "<lt>€<gt>", endCycle: 200},
    ]);
    assert.deepEqual(images.filter((_,i) => i % 2), [
        [65,97,90,0xffff00], [60,91,78,0xffff00], [128,97,78,0xffff00], [62,103,78,0xffff00],
    ]);
    assert.deepEqual(images[0], [65,98,91,0]);
});
