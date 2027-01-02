import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { getOverheadChat, stampPlayerUpdate, suppressPublicChat, visibleOverheadChat } from "../web/game/ecs/PlayerEcs.js";
import { receiveUpdate } from "../web/game/movement/PlayerMovementSync.js";
import { drawActorOverlays, playerOverheadHeight } from "../web/render/render/frame/render.js";
import { createOverlay } from "../web/ui/devoverlay/Overlay.js";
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

function overlays(entries, local, npcDecoders, cs2Vm) {
    const result = {};
    drawActorOverlays({
        osrsClient: {activeWorldEntityIds: [8, 3], npcDecoders, cs2Vm},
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
    const hidden = overlays([...entries], local, undefined, {renderSelf: false});
    assert.deepEqual(hidden.texts.map(t => t.text), ["root", "moo", "first deck", "deck", "target"]);
    assert.equal(hidden.icons.length, 1);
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

test("filter at packet receipt, apply public mode and current friends when drawing", () => {
    const {client, local, other, send, queue, history} = fixture();
    other.name = "Bob";
    client.cs2Vm = {messageFilter: "missing"};
    send([line, {...line, serverId: 1, allocation: 3, name: "Me"}]);
    client.cs2Vm.messageFilter = "";
    assert.equal(visibleOverheadChat(other, 51, client), undefined);
    assert.ok(visibleOverheadChat(local, 51, client));
    send([line]);
    const shown = () => [0, 1, 2, 3, 4].filter(mode => {
        client.cs2Vm.publicChatMode = mode;
        return visibleOverheadChat(other, 52, client);
    });
    assert.deepEqual(shown(), [0, 3, 4]);
    client.setChatContacts({friends: ["Bób"], ignores: []});
    assert.deepEqual(shown(), [0, 1, 3, 4]);
    send([{...line, autoChat: true}]);
    assert.deepEqual(shown(), [4]);
    client.setChatContacts({friends: [], ignores: ["BOB"]});
    send([{...line, text: "ignored"}]);
    client.setChatContacts({friends: [], ignores: []});
    other.isHidden = true;
    send([{...line, text: "hidden"}]);
    assert.equal(visibleOverheadChat(other, 51, client), undefined);
    assert.equal(other.overheadChat.text, "Hello! <lt>hi<gt>");
    for (const work of queue) work();
    assert.equal(history.length, 4);
    assert.equal(history.some(([text]) => text === "Ignored"), false);
});

test("public chat exclusion areas include the underground bounds and mainland exception", () => {
    for (const [x,z,expected] of [[3053,3056,true], [3139,3062,false], [3156,3136,true],
        [3072,9492,true], [3118,9535,true], [3119,9535,false], [3222,3218,false]]) {
        assert.equal(suppressPublicChat({x,z}), expected);
    }
});

function paint(colorId, effectId, cycle, age, pattern, effects = true, text = "ABCD") {
    const overlay = new OverheadTextOverlay();
    overlay.font = {advances: Array(256).fill(6), ascent: 12};
    overlay.glyphs = Array.from({length: 256}, (_, i) => i === 32 ? undefined : {x: 0, y: 0});
    const images = [];
    overlay.draw({image: (_,x,y,c,a,color,clip) => images.push({x,y,color,clip})},
        [{text, colorId, effectId, point: [100, 100], stack: 0, endCycle: cycle + 150 - age, pattern}],
        cycle, effects);
    return images.filter((_,i) => i % 2);
}

test("fixed, flashing and three-phase colours use the global cycle and individual age", () => {
    const color = (id, cycle, age) => paint(id, 0, cycle, age)[0].color;
    assert.deepEqual([0,1,2,3,4,5].map(id => color(id, 0, 0)),
        [0xffff00,0xff0000,0x00ff00,0x00ffff,0xff00ff,0xffffff]);
    assert.deepEqual([6,7,8].map(id => [9,10,20].map(t => color(id, t, 5))),
        [[0xff0000,0xffff00,0xff0000],[255,65535,255],[0xb000,0x80ff80,0xb000]]);
    assert.deepEqual([9,10,11].map(id => [0,50,100,149].map(age => color(id, 0, age))),
        [[0xff0000,0xffff00,0xff00,0xfff5],[0xff0000,0xff00ff,255,0xf5000a],
         [0xffffff,0x00ff00,0xffffff,0x0affff]]);
});

test("injected rainbow and resampled patterns include spaces, bad bytes fall back to yellow", () => {
    const colors = (id, pattern, text) => paint(id, 0, 0, 0, pattern, true, text).map(p => p.color);
    assert.deepEqual(colors(12), [0xf81509,0x79f809,0x09edf8,0x8f09f8]);
    assert.deepEqual(colors(14, [1,35], "ABCDE"), [14942979,14942979,14942979,4004472,4004472]);
    assert.deepEqual(colors(14, [1,35], "A BC"), [14942979,4004472,4004472]);
    assert.deepEqual(colors(14, [1,36]), Array(4).fill(0xffff00));
    assert.deepEqual(colors(20, [0,1,2,3,4,5,6,7]), [16777215,16747520,32806,7547266]);
});

test("wave, wave2, shake, scroll and slide use integer offsets and bounded clips", () => {
    const first = (effect, age) => paint(1, effect, 5, age)[0];
    assert.deepEqual([1,2,3].map(effect => first(effect, 0)).map(({x,y}) => [x,y]),
        [[88,92],[92,92],[88,82]]);
    assert.equal(first(3,56).y, 88);
    assert.deepEqual(first(4,75), {x:88,y:88,color:0xff0000,
        clip:{left:50,right:150,top:-Infinity,bottom:Infinity}});
    assert.deepEqual([0,25,125,149].map(age => first(5,age).y), [63,88,88,112]);
    assert.deepEqual(first(5,149).clip, {left:-Infinity,right:Infinity,top:87,bottom:105});
    assert.deepEqual(paint(14, 2, 5, 0, [1,35], false), paint(0, 0, 5, 0));
});

test("NPC ties use active slots within the view, independent of mesh order", () => {
    const entries = [3, 1, 2].map(slot => ({npc: {id: 9 * 65536 + slot}, viewId: 8,
        chat: {text: String(slot)}, height: 1, project: () => [15,15]}));
    const decoders = new Map([[8, {npcIndices: [2,3,1]}]]);
    assert.deepEqual(overlays(entries, {}, decoders).texts.map(e => e.text), ["2","3","1"]);
});

test("partial glyphs crop both axes without leaking clip into the next bar or icon", () => {
    const crops = [];
    const gl = new Proxy({
        getProgramParameter: () => true, getUniformLocation: (_, name) => name,
        uniform4f: (name, ...args) => { if (name === "uvBounds") crops.push(args); },
    }, {get: (obj, key) => obj[key] ?? (() => {})});
    const draw = createOverlay(gl);
    const glyph = {width: 8, height: 12};
    const clip = {left: 2, right: 6, top: 3, bottom: 9};
    draw.image(glyph, 0, 0, 1, 1, 0xffffff, clip);
    draw.image(glyph, 6, 0, 1, 1, 0, clip);
    draw.image(glyph, 0, 0, 0.5, 1);
    draw.image(glyph, 0, 0, 1, 1);
    draw.flush({}, 100, 100);
    assert.deepEqual(crops, [[0.25,0.25,0.75,0.75],[0,0,0.5,1],[0,0,1,1]]);
    draw.dispose();
});
