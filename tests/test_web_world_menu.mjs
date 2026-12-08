import assert from "node:assert/strict";
import { test } from "node:test";
import { InputManager } from "../web/game/InputManager.js";
import { InteractType } from "../web/render/InteractType.js";
import { buildWorldMenuEntries, checkInteractions } from "../web/render/render/interact/check.js";
import { chooseDefaultMenuEntry } from "../web/ui/menu/MenuEngine.js";

globalThis.WebSocket ??= {OPEN: 1};
const hit = {interactType: InteractType.LOC, interactId: 1535, name: "Door",
    tileX: 3226, tileY: 3223, locLevel: 0, actions: ["Open", null, null, null, "Knock"]};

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
