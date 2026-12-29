import assert from "node:assert/strict";
import { test } from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { headingAction, headingIndexToward, sendHelmHeading } from "../web/game/sailing/HelmSteering.js";
import { activeHeadings, headingPlacement, HeadingIndicators } from "../web/render/HeadingIndicators.js";
import { buildWorldMenuEntries, checkInteractions } from "../web/render/render/interact/check.js";
import { pickSeaPoint } from "../web/render/render/worldEntityMotion.js";
import { menuAction } from "../web/ui/menu/MenuAction.js";
import { MenuOpcode } from "../web/ui/menu/MenuState.js";
import { handleInboundWorld } from "../web/network/serverConnection/handlers/inboundWorld.js";

globalThis.WebSocket ??= {OPEN: 1};

function steering() {
    const client = new OsrsClient();
    const id = 1024, boat = {worldViewId: id, position: {x: 1280, z: 1280}, hasPosition: true};
    client.worldViewManager.worldEntities.set(id, boat);
    client.worldRenderer = {getControlledPlayerWorldViewId: () => id};
    client.clientState.cameraTarget = boat;
    client.interactionModes.set(-2, 2, 1);
    client.interactionModes.set(id, 1, 1);
    const packets = [];
    const socket = {readyState: 1, send: msg => packets.push(JSON.parse(msg))};
    return {client, socket, packets, boat, id};
}

test("all 16 rev243 bearings and signed truncation at sector boundaries", () => {
    const east = [0,-195,-362,-473,-512,-473,-362,-195,0,195,362,473,512,473,362,195];
    for (let i = 0; i < 16; i++) {
        const dx = east[i], dz = east[(i + 4) % 16];
        const position = {x: 4096, z: 4096};
        const pose = headingPlacement(position, i, 640, 772, 0, 0, 1.5);
        assert.deepEqual(pose.offset, [dx / 128, 1.5, dz / 128]);
        assert.equal(headingIndexToward(0, 0, dx, dz), i);
        assert.equal(pose.yaw, i * Math.PI / 8);
    }
    const sector = units => headingIndexToward(0, 0, -Math.sin(units*Math.PI/1024), -Math.cos(units*Math.PI/1024));
    assert.deepEqual([63.9, 64.1, -64.9, -65.1].map(sector), [0,1,0,15]);
    assert.equal(headingIndexToward(0,0,0,0), undefined);
    assert.equal(headingPlacement({x:4096,z:4096}, 0, 334, 200, 0, 0, 0).offset[2], -600/128);
});

test("root ray intersects the hull plane and rejects parallel or backwards picks", () => {
    const {client, id} = steering();
    const host = {osrsClient: client, mapManager: {getMapForWorldTile: () => ({})},
        sceneRaycaster: {sampleHeightAtExactPlane: (_, x, z, plane) => {
            assert.deepEqual([x, z, plane], [10, 10, 0]);
            return -1.5;
        }}};
    const project = y => pickSeaPoint(host, id, {eye: [10, 0.5, 10], direction: [1, y, 0]});
    assert.deepEqual(project(-1), {x: 1536, z: 1280});
    assert.equal(project(-0.000009), undefined);
    assert.equal(project(1), undefined);
});

test("hover and click use the same precise point even when the tile centre points elsewhere", async () => {
    const {client, socket, packets, id} = steering();
    const pointer = {clientX: 20, clientY: 40};
    const tile = {x: 10, y: 15};
    const host = client.worldRenderer;
    const input = {getWorldPointer: () => pointer, consumeInteraction: () => input.interaction};
    Object.assign(host, {osrsClient: client, inputManager: input, getPlayerRawPlane: () => 0,
        computeTileAt: () => tile, pickSeaPointAt: () => ({x: 1281, z: 1280}),
        screenToRay: () => ({eye: [0,1,0], direction: [0,-1,1]}), sceneRaycaster: {raycast: async () => []}});
    await checkInteractions(host);
    assert.equal(client.menuActiveSimpleEntries[0].opcode, 60);
    assert.equal(activeHeadings(client, 0).preview, 12);
    assert.deepEqual(packets, []);
    input.interaction = {...pointer, client, socket};
    await checkInteractions(host);
    assert.deepEqual(packets, [{type: "set_heading", heading: 12}]);
    assert.equal(buildWorldMenuEntries(client, [], {...tile, worldViewId: id})[0].opcode, MenuOpcode.WalkHere);
    const aim = headingAction(client, {x: 800, z: 1280});
    assert.equal(buildWorldMenuEntries(client, [], {...tile, worldViewId: id+1}, true, aim)[0].heading, 4);
});

test("confirmation suppresses only equal preview for 30 cycles, including minimap input", () => {
    const {client, socket, packets} = steering();
    const top = buildWorldMenuEntries(client, [], {x: 10, y: 20}, true, headingAction(client, {x:1280,z:2560}))[0];
    client.setWorldMenuEntries([top]);
    top.option = "Localized";
    assert.equal(activeHeadings(client, 0).preview, 8);
    menuAction(top, {client, socket}, false);
    const {until} = client.clientState.helmHeading;
    assert.deepEqual(activeHeadings(client, until-1), {confirmation: 8, preview: undefined});
    assert.deepEqual(activeHeadings(client, until), {confirmation: undefined, preview: 8});
    sendHelmHeading(client, socket, 0);
    assert.deepEqual(activeHeadings(client, 0), {confirmation: 0, preview: 8});
    for (const selection of ["selectedItem", "selectedSpell"]) {
        client.clientState[selection] = {};
        assert.equal(activeHeadings(client, 0).preview, undefined);
        delete client.clientState[selection];
    }
    for (const menu of ["getOpenMenu", "getComponentMenu"]) {
        client[menu] = () => ({});
        assert.deepEqual(activeHeadings(client, 0), {confirmation: 0, preview: undefined});
        delete client[menu];
    }
    client.setWorldMenuEntries([{opcode: 3}, top]);
    assert.equal(activeHeadings(client, 0).preview, undefined);
    assert.equal(packets.length, 2);
});

test("release, camera reset, passengers and reused ids cannot inherit arrows or resend an old action", () => {
    const {client, boat, id, socket, packets} = steering();
    const entry = buildWorldMenuEntries(client, [], {x: 10, y: 20}, true, headingAction(client, {x:1280,z:2560}))[0];
    client.setWorldMenuEntries([entry]);
    menuAction(entry, {client, socket}, false);
    client.interactionModes.reset(-2);
    assert.equal(activeHeadings(client, 0), undefined);
    menuAction(entry, {client, socket}, false);
    const walk = buildWorldMenuEntries(client, [], {x: 10, y: 20})[0];
    client.interactionModes.set(-2, 2, 1);
    menuAction(walk, {client, socket}, false);
    handleInboundWorld(client, "camera_reset", {});
    assert.equal(activeHeadings(client, 0), undefined);
    menuAction(entry, {client, socket}, false);
    const other = {...boat};
    client.worldViewManager.worldEntities.set(id, other);
    client.clientState.cameraTarget = other;
    assert.equal(activeHeadings(client, 0).preview, undefined);
    menuAction(entry, {client, socket}, false);
    assert.equal(packets.length, 1);
    client.worldRenderer.getControlledPlayerWorldViewId = () => 1025;
    assert.equal(activeHeadings(client, 0), undefined);
});

test("an indicator load completing after scene teardown cannot upload", async () => {
    const {client, boat} = steering();
    let resolve;
    const pending = new Promise(r => { resolve = r; });
    client.graphicsDefaults = {headingIndicatorModels: [1, 2]};
    client.modelLoader = {getModel: () => pending};
    let uploads = 0;
    const renderer = new HeadingIndicators(client, {createBuffer: () => ++uploads});
    renderer.draw(0, boat.position, 0, 0, 0, {}, 640, [], assert.fail);
    renderer.dispose();
    resolve({light: () => ({faceCount: 0})});
    await pending;
    assert.equal(uploads, 0);
});
