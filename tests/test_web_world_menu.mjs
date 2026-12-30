import assert from "node:assert/strict";
import { test } from "node:test";
import { EntityOps } from "../web/rs/config/EntityOps.js";
import { headingAction } from "../web/game/sailing/HelmSteering.js";
import { InputManager } from "../web/game/InputManager.js";
import { InteractType } from "../web/render/InteractType.js";
import { buildWorldMenuEntries, checkInteractions } from "../web/render/render/interact/check.js";
import { chooseDefaultMenuEntry } from "../web/ui/menu/MenuEngine.js";
import { menuAction } from "../web/ui/menu/MenuAction.js";
import { OsrsClient } from "../web/game/OsrsClient.js";

globalThis.WebSocket ??= {OPEN: 1};
const hit = {interactType: InteractType.LOC, interactId: 1535, name: "Door",
    tileX: 3226, tileY: 3223, locLevel: 0, actions: ["Open", null, null, null, "Knock"]};

test("Board and Disembark use the same live world entity option", () => {
    const id = 1025, deck = {...hit, worldViewId: id};
    const client = new OsrsClient();
    let aboard, worldView = {};
    client.worldViewManager.getWorldView = () => worldView;
    client.worldRenderer = {getControlledPlayerWorldViewId: () => aboard, worldEntityLocs: new Map(),
        worldEntityOverlays: new Map([[id, {type: {name: "The Zenith", actions: ["Board"]}}]])};
    const sent = [], socket = {send: value => sent.push(JSON.parse(value))};
    const build = () => buildWorldMenuEntries(client, [deck, deck], undefined, false);
    const rows = build();
    assert.equal(rows.filter(row => row.option === "Board").length, 1);
    assert.equal(rows.some(row => row.option === "Open"), false);
    menuAction(rows[0], {client, socket}, false);
    aboard = id;
    const disembark = build().find(row => row.option === "Disembark");
    menuAction(disembark, {client, socket}, false);
    assert.deepEqual(sent, Array(2).fill({type: "world_entity_option", index: id, op: 1}));
    worldView = {};
    menuAction(disembark, {client, socket}, false);
    assert.equal(sent.length, 2);
});

test("revision 243 helm modes pin Set heading above loc actions and retain walking on the deck", () => {
    const client = new OsrsClient();
    const sent = [], socket = {send: value => sent.push(JSON.parse(value))};
    const boatId = 1024;
    client.worldViewManager.worldEntities.set(boatId, {hasPosition: true, position: {x: 3226 * 128 + 64, z: 3223 * 128 + 64}});
    client.worldRenderer = {getControlledPlayerWorldViewId: () => boatId,
        worldEntityLocs: new Map([[boatId, {addedLocs: new Map([["6432,33,1,10", {opFlags: 1}]])}]])};
    client.applyServerPacket({type:"set_interaction_mode", bytes:"//4CAQ=="}, 0, 0);
    client.applyServerPacket({type:"set_interaction_mode", bytes:"BAABAQ=="}, 0, 0);
    const tile = {x: 3226, y: 3225};
    client.clientState.cameraTarget = client.worldViewManager.getWorldEntity(boatId);
    const aim = headingAction(client, {x: tile.x * 128 + 64, z: tile.y * 128 + 64});
    const heading = chooseDefaultMenuEntry(buildWorldMenuEntries(client, [hit], tile, true, aim), {});
    assert.equal(heading.option, "Set heading");
    menuAction(heading, {client, socket}, false);
    assert.deepEqual(sent.pop(), {type: "set_heading", heading: 8});
    const deck = {x: 6432, y: 33, worldViewId: boatId};
    const deckHit = {...hit, tileX: deck.x, tileY: deck.y, worldViewId: boatId, locLevel: 1, locTypeRot: 74};
    const rows = buildWorldMenuEntries(client, [deckHit, {...deckHit, worldViewId: 1025}], deck);
    assert.deepEqual(rows.map(row => row.option), ["Open", "Walk here", "Examine", "Cancel"]);
    menuAction(rows[0], {client, socket}, false);
    assert.deepEqual(sent.pop(), {type: "loc_interact", id: 1535, op: 1, x: 6432, z: 33, ctrl: false});
    menuAction(rows[1], {client, socket}, false);
    assert.deepEqual(sent.pop(), {type: "walk", x: 6432, z: 33, ctrl: false});
    client.applyServerPacket({type:"reset_interaction_mode", bytes:"//4="}, 0, 0);
    assert.equal(chooseDefaultMenuEntry(buildWorldMenuEntries(client, [], tile, true, aim), {}).option, "Walk here");
    client.applyServerPacket({type:"set_interaction_mode", bytes:"AAACAQ=="}, 0, 0);
    assert.equal(chooseDefaultMenuEntry(buildWorldMenuEntries(client, [], tile, true, aim), {}).option, "Set heading");
    client.applyServerPacket({type:"reset_interaction_mode", bytes:"AAA="}, 0, 0);
    assert.equal(chooseDefaultMenuEntry(buildWorldMenuEntries(client, [], tile, true, aim), {}).option, "Walk here");
});

test("TSPS scenery options use cache indices, packet masks and opcode priority", () => {
    const walk = {x: 3225, y: 3223};
    const client = {clientState: {}, locOpFlags: new Map()};
    const entries = buildWorldMenuEntries(client, [hit, {...hit}], walk);
    assert.deepEqual(entries.map(row => row.option), ["Open", "Walk here", "Examine", "Knock", "Cancel"]);
    assert.equal(chooseDefaultMenuEntry(entries, {}).actionIndex, 0);
    client.locOpFlags.set("3226|3223|1535", 16);
    const masked = buildWorldMenuEntries(client, [hit], walk);
    assert.equal(chooseDefaultMenuEntry(masked, {}).option, "Walk here");
    assert.equal(masked.find(entry => entry.option === "Knock").actionIndex, 4);
    client.clientState.selectedItem = {name: "Knife"};
    const selected = buildWorldMenuEntries(client, [hit], walk);
    assert.deepEqual(selected.map(row => row.option), ["Use", "Cancel"]);
    assert.equal(selected[0].targetId, 1535);
});

test("a right-click pins terrain and loc entries, and a primary click uses the loc option", async () => {
    const canvas = new EventTarget();
    const sent = [];
    const socket = {readyState: WebSocket.OPEN, send: text => sent.push(JSON.parse(text))};
    const client = {clientState: {}};
    const inputManager = new InputManager(canvas, client, () => socket, () => true, () => false, () => {});
    let walk = {x: 3224, y: 3221};
    let entries;
    const host = {
        inputManager, locRevision: 1, computeTileAt: () => walk, screenToRay: () => ({focalPx: 512}),
        sceneRaycaster: {raycast: async () => [hit]}, getPlayerRawPlane: () => 0,
        openWorldMenu: rows => {entries = rows;},
    };
    const context = new Event("contextmenu", {cancelable: true});
    canvas.dispatchEvent(context);
    assert(context.defaultPrevented);
    await checkInteractions(host);
    assert.equal(sent.length, 0);
    walk = {x: 10, y: 20};
    host.locRevision++;
    entries.find(row => row.option === "Walk here").onClick({ctrlKey: true});
    assert.deepEqual(sent.pop(), {type: "walk", x: 3224, z: 3221, ctrl: true});
    canvas.dispatchEvent(Object.assign(new Event("click"), {ctrlKey: true}));
    await checkInteractions(host);
    assert.deepEqual(sent.pop(), {type: "loc_interact", id: 1535, op: 1, x: 3226, z: 3223, ctrl: true});
});

test("NPC actions use TSPS order, attack priority and revision-243 visible operation bits", () => {
    const spawn = {};
    const actor = {spawn};
    const client = {clientState: {}, npcEcs: {actors: new Map([[87, actor]])}, localPlayerCombatLevel: 3};
    const npc = {interactType: InteractType.NPC, npcEcsId: 87, npcServerId: 87, spawn,
        npcType: {id: 3106, name: "Man", isInteractable: true, combatLevel: 2,
            actions: ["Talk-to", "Attack", "Pickpocket"], entityOps: new EntityOps()},
        npcLevel: 0, tileX: 3224, tileY: 3223};
    const walk = {x: 3224, y: 3223, plane: 0};
    const build = () => buildWorldMenuEntries(client, [npc], walk);
    assert.deepEqual(build().map(row => row.option), ["Attack", "Talk-to", "Pickpocket", "Walk here", "Examine", "Cancel"]);
    npc.npcType.combatLevel = 10;
    assert.equal(chooseDefaultMenuEntry(build(), {}).option, "Talk-to");
    assert.deepEqual(build().map(row => row.option), ["Talk-to", "Pickpocket", "Walk here", "Examine", "Attack", "Cancel"]);

    actor.visibleOps = 1 << 2;
    npc.npcType.entityOps.addConditionalOp(2, {varpId: 12, varbitId: 65535, min: 1, max: 1, name: "Steal"});
    client.cs2Vm = {varManager: {getVarp: id => Number(id === 12)}};
    assert.equal(chooseDefaultMenuEntry(build(), {}).actionIndex, 2);
    assert.equal(chooseDefaultMenuEntry(build(), {}).option, "Steal");
    client.clientState.hideNpcOps = true;
    assert.deepEqual(build().map(row => row.option), ["Walk here", "Examine", "Cancel"]);
    client.clientState.hideNpcOps = false;
    client.clientState.selectedItem = {name: "Knife"};
    assert.deepEqual(build().map(row => row.option), ["Use", "Cancel"]);
    client.npcEcs.actors.set(87, {spawn: {}});
    assert.deepEqual(build().map(row => row.option), ["Cancel"]);
});

test("NPC canvas clicks dispatch the cache option slot and pinned Examine rejects a reused slot", async () => {
    const spawn = {};
    const npc = {interactType: InteractType.NPC, npcEcsId: 87, npcServerId: 87, spawn,
        npcType: {id: 3106, name: "Man", isInteractable: true, combatLevel: 2,
            actions: ["Talk-to", null, "Pickpocket"]},
        npcLevel: 0, tileX: 3224, tileY: 3223};
    const canvas = new EventTarget();
    const sent = [];
    const socket = {readyState: WebSocket.OPEN, send: text => sent.push(JSON.parse(text))};
    const client = {clientState: {}, npcEcs: {actors: new Map([[87, {spawn}]])}};
    const inputManager = new InputManager(canvas, client, () => socket, () => true, () => false, () => {});
    let entries;
    const host = {
        inputManager, computeTileAt: () => ({x: 3224, y: 3223}), screenToRay: () => ({focalPx: 512}),
        sceneRaycaster: {raycast: async () => [npc]}, getPlayerRawPlane: () => 0,
        openWorldMenu: rows => { entries = rows; },
    };
    canvas.dispatchEvent(new Event("click"));
    await checkInteractions(host);
    assert.deepEqual(sent.pop(), {type: "npc_interact", index: 87, op: 1});

    canvas.dispatchEvent(new Event("contextmenu", {cancelable: true}));
    await checkInteractions(host);
    entries.find(row => row.option === "Pickpocket").onClick({ctrlKey: true});
    assert.deepEqual(sent.pop(), {type: "npc_interact", index: 87, op: 3, ctrl: true});
    const examine = entries.find(row => row.option === "Examine");
    examine.onClick({});
    assert.deepEqual(sent.pop(), {type: "npc_examine", index: 87});
    client.npcEcs.actors.set(87, {spawn: {}});
    examine.onClick({});
    assert.deepEqual(sent, []);
});

test("a world hover publishes the same menu as a click and discards an outdated pick", async () => {
    const {minMenuSnapshot} = await import("../web/rs/cs2/minimenu.js");
    const client = {
        clientState: {}, menuActiveSimpleEntries: [],
        setWorldMenuEntries(entries) { this.menuActiveSimpleEntries = entries; },
    };
    let pointer = {clientX: 20, clientY: 20};
    let resolveHits;
    const host = {
        osrsClient: client,
        inputManager: {consumeInteraction() {}, getWorldPointer: () => pointer},
        screenToRay: () => ({eye: [0, 0, 0], direction: [1, 0, 0], near: 0, far: 10, focalPx: 512}),
        sceneRaycaster: {raycast: () => new Promise(resolve => {resolveHits = resolve;})},
        getPlayerRawPlane: () => 0,
    };

    const stale = checkInteractions(host);
    pointer = {clientX: 30, clientY: 40};
    resolveHits([hit]);
    await stale;
    assert.deepEqual(client.menuActiveSimpleEntries, []);

    const pending = checkInteractions(host);
    resolveHits([hit]);
    await pending;
    assert.deepEqual(minMenuSnapshot(client), {
        option: "Open", target: "<col=00ffff>Door</col>", numOps: 4, type: 3, hasComponentHover: false,
    });

    client.getComponentMenu = () => ({option: "Wield", target: "<col=ff9040>Sword</col>", numOps: 3});
    assert.deepEqual(minMenuSnapshot(client), {
        option: "Wield", target: "<col=ff9040>Sword</col>", numOps: 3, type: 7, hasComponentHover: true,
    });
    pointer = undefined;
    await checkInteractions(host);
    assert.deepEqual(client.menuActiveSimpleEntries, []);
});

test("deck ground items share the ship draw bucket and only offer Take aboard it", async () => {
    const {GroundItemStore} = await import("../web/game/data/ground/GroundItemStore.js");
    const {GroundItemMeshes} = await import("../web/render/render/draw3.js");
    const groundItems = new GroundItemStore();
    const worldViewId = 1024, x = 6435, z = 35;
    const item = {uid: 88, itemId: 995, count: 17, x, z, level: 1, opFlags: 4};
    groundItems.update([item, {...item, uid: 89, worldViewId}]);
    groundItems.types.set(995, {name: "Coins", groundActions: [null, null, "Take"]});
    const meshes = new GroundItemMeshes({});
    meshes.updateGroundItemMeshes(groundItems.getAllStacks(), groundItems.types);
    meshes.models.set("995:1", {mesh: {}});
    const drawn = [];
    meshes.rebuildGroundItemsForMap({x: 6400, z: 0, worldViewId, interactionPlane: 1}, 0,
        (_, stack) => drawn.push(stack.id));
    assert.deepEqual(drawn, [89]);
    const client = {clientState: {}, groundItems};
    const hit = {interactType: InteractType.OBJ, tileX: x, tileY: z, plane: 1, worldViewId};
    const build = () => buildWorldMenuEntries(client, [hit], undefined, false);
    assert.deepEqual(build().map(row => row.option), ["Examine", "Cancel"]);
    client.worldRenderer = {getControlledPlayerWorldViewId: () => worldViewId};
    assert.deepEqual(build().map(row => row.option), ["Take", "Examine", "Cancel"]);
    assert.equal(build()[0].stackId, 89);
});

test("ground pile menu uses native value, per-stack masks and Take's third slot", async () => {
    const {GroundItemStore} = await import("../web/game/data/ground/GroundItemStore.js");
    const {MenuOpcode} = await import("../web/ui/menu/MenuState.js");
    const groundItems = new GroundItemStore();
    groundItems.types.set(995, {name: "Coins", price: 1, stackability: 1, groundActions: []});
    groundItems.types.set(946, {name: "Knife", price: 6, groundActions: []});
    const tile = {x: 3225, y: 3224, plane: 0};
    groundItems.update([
        {uid: 1, itemId: 946, count: 1, x: tile.x, z: tile.y, level: 0, opFlags: 0},
        {uid: 2, itemId: 995, count: 100, x: tile.x, z: tile.y, level: 0, opFlags: 4},
    ]);
    const coin = {interactType: InteractType.OBJ, tileX: tile.x, tileY: tile.y, plane: 0};
    const client = {groundItems, clientState: {}};
    const menu = buildWorldMenuEntries(client, [coin, coin], tile);
    assert.deepEqual(menu.map(e => [e.option, e.stackId]), [
        ["Take", 2], ["Walk here", undefined], ["Examine", 2], ["Examine", 1], ["Cancel", undefined],
    ]);
    const primary = chooseDefaultMenuEntry(menu, {});
    assert.equal(primary.opcode, MenuOpcode.GroundItemFirstOption + 2);
    assert.equal(primary.actionIndex, 2);
    client.clientState.hideObjOps = true;
    assert.equal(chooseDefaultMenuEntry(buildWorldMenuEntries(client, [coin], tile), {}).option, "Walk here");
});

test("player rows keep revision-243 slots and let Walk here outrank low-priority options", async () => {
    const {MenuOpcode} = await import("../web/ui/menu/MenuState.js");
    const {menuAction} = await import("../web/ui/menu/MenuAction.js");
    const {worldEntriesToSimple} = await import("../web/ui/menu/MenuBridge.js");
    const player = {id: 22, name: "Other player", combatLevel: 14, level: 0};
    const client = {localPlayerCombatLevel: 3, visiblePlayers: new Map([[22, player]]),
        clientState: {playerOptions: new Map([
            [2, {option: "", priority: false}],
            [3, {option: "Follow", priority: false}],
            [4, {option: "Trade with", priority: false}],
            [8, {option: "Report", priority: false}],
        ])}};
    const hit = {interactType: InteractType.NPC, playerServerId: 22, player, tileX: 3225, tileY: 3224};
    const tile = {x: 3225, y: 3224, plane: 0};
    const entries = worldEntriesToSimple(buildWorldMenuEntries(client, [hit], tile), 3);
    assert.deepEqual(entries.map(e => e.option), ["Walk here", "Follow", "Trade with", "Report", "Cancel"]);
    assert.equal(entries[0].opcode, MenuOpcode.WalkHere);
    assert.match(entries[0].target, /Other player.*level-14/);
    const sent = [];
    const socket = {send: data => sent.push(JSON.parse(data))};
    menuAction(entries[2], {client, socket}, true);
    assert.deepEqual(sent, [{type: "player_interact", index: 22, op: 4, ctrl: true}]);
    client.visiblePlayers.delete(22);
    menuAction(entries[1], {client, socket}, false);
    assert.equal(sent.length, 1);
});
