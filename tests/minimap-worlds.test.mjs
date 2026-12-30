import assert from "node:assert/strict";
import test from "node:test";
import { crc32 } from "node:zlib";
import { handleInboundSync } from "../web/network/serverConnection/handlers/inboundSync.js";
import { placeWorldEntities } from "../web/render/render/worldEntityPlacement.js";
import { getGfxPlacement } from "../web/render/render/draw.js";
import { WorldEntityType } from "../web/rs/config/worldentitytype/WorldEntityType.js";
import { sailingCameraTarget } from "../web/render/render/worldEntityMotion.js";
import { updateCameraFollow } from "../web/render/render/camera2.js";
import { getUiRenderMetrics, setOsrsInterfaceScalingPercent } from "../web/ui/UiScale.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { headingAction, sendHelmHeading } from "../web/game/sailing/HelmSteering.js";
import { npcActorId } from "../web/game/ecs/NpcEcs.js";
import { setHintArrowTile, setHintArrowPlayer, setHintArrowNpc, clearHintArrow } from "../web/game/HintArrow.js";
import { minimapWorlds, deckProjection } from "../web/widgets/gl/minimapWorlds.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

const raft = {baseXOffset: -64, baseYOffset: -64, boundsX: 0, boundsY: 0, boundsWidth: 128,
    boundsHeight: 384, basePlane: 1, spriteId: 7288};
const root = [3168, 3144];
const position = {x: root[0] * 128 + 6208, z: root[1] * 128 + 4931, y: 0, orientation: 0};

function setup() {
    const client = new OsrsClient();
    client.worldEntityTypeLoader = {load: () => raft};
    client.npcEcs.npcTypeLoader = {load: () => ({isInteractable: true, drawMapDot: true})};
    const view = {level: 0, x: position.x / 128, z: position.z / 128, angle: 0, maps: [],
        now: 0, hidden: true, players: new Map(), npcs: new Map(), local: {id: 1}};
    client.renderer = {minimapView: view};
    client.minimapZoom = 4;
    const worlds = client.worldViewManager;
    for (const id of [3, 7]) {
        worlds.createWorldView({entityIndex: id, baseX: 6400 + id * 8, baseY: 32, sizeX: 1, sizeZ: 1, configId: 1});
    }
    client.handleWorldEntityInfo({buildBase: root, oldCount: 0, oldUpdates: [],
        newSpawns: [{entityIndex: 7, drawMode: 0, position}]});
    return {client, view, worlds, entity: worlds.getWorldEntity(7)};
}

test("revision 239 float transform over every heading matches the Java fine-coordinate CRC", () => {
    const {worlds, entity} = setup();
    const deck = worlds.getWorldView(7);
    const bytes = Buffer.alloc(2048 * 6 * 8);
    let offset = 0;
    for (let a = 0; a < 2048; a++) {
        entity.position.orientation = a;
        const transform = deckProjection(deck, entity, raft, root);
        for (const [x, z] of [[-448,-448], [-384,-128], [64,64], [0,256], [381,-227], [1024,1152]]) {
            const u = (x + 448) / 128, v = (z + 448) / 128;
            const p = transform.project(u + deck.baseX, v + deck.baseY);
            assert.deepEqual(transform.project(u, v, true), p);
            offset = bytes.writeInt32LE((p.x - root[0]) * 128, offset);
            offset = bytes.writeInt32LE((p.z - root[1]) * 128, offset);
        }
    }
    // class476.method11430 and class539.method12804 / method12821,
    // Java float products and additions, X then Z as little-endian int32.
    assert.equal(crc32(bytes), 3066729704);
});

test("rider transform is draw-only and moving, replacing and removing a ship retire old dots", () => {
    const {client, view, worlds, entity} = setup();
    const before = minimapWorlds(client, view).decks.get(7).project(6458, 36);
    entity.position.orientation = 512;
    assert.notDeepEqual(minimapWorlds(client, view).decks.get(7).project(6458, 36), before);
    view.local = {x: 6458.25, z: 36.125, onWorldEntity: true, level: 1};
    const original = structuredClone(view);
    const drawn = minimapWorlds(client, view);
    assert.equal(drawn.x, view.x + 1.125);
    assert.equal(drawn.z, view.z + 0.75);
    assert.deepEqual(view, original);
    client.handleWorldEntityInfo({oldCount: 1, oldUpdates: [{updateType: 0}],
        newSpawns: [{entityIndex: 3, drawMode: 0, position}]});
    assert.ok(worlds.getWorldEntity(7));
    assert.deepEqual([...minimapWorlds(client, view).decks.keys()], [3]);
    client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [], newSpawns: []});
    assert.equal(minimapWorlds(client, view).decks?.size ?? 0, 0);
    client.resetSession();
    assert.equal(client.worldViewManager.worldViews.size, 0);
});

test("overlap mode hides the whole deck against ships or actors, except the occupied ship", () => {
    const {client, view, worlds, entity} = setup();
    entity.drawMode = 1;
    const hidden = () => !!minimapWorlds(client, view).decks.get(7).hidden;
    assert.equal(hidden(), false);
    worlds.getWorldEntity(3).setPosition(position);
    client.activeWorldEntityIds.push(3);
    assert.equal(hidden(), true);
    worlds.getWorldEntity(3).position.x += 1024;
    assert.equal(hidden(), false);
    view.players.set(4, {x: view.x - 0.5, z: view.z - 0.5, level: 0});
    assert.equal(hidden(), true);
    view.local = {onWorldEntity: true, level: 1, x: 6459, z: 35};
    assert.equal(hidden(), false);
});

function widget() {
    const {client, view} = setup();
    const calls = [];
    const renderer = {clip() {}, setMask() {}, drawQuad(texture, x, y) { calls.push([texture, x, y]); },
        drawTextureBatch(texture, v) {
            for (let i = 0; i < v.length; i += 24) calls.push([texture, v[i], v[i + 1]]);
        }};
    const minimapRenderer = new MinimapRenderer(renderer);
    minimapRenderer.drawShip = (_, point) => calls.push(["ship", point.east, point.north]);
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
    const textures = {getWidgetSpriteMaskById: () => ({width: 152, height: 152, contains: () => true}),
        peekSpriteById: id => ({id}), getByNameToken: texture => ({texture, width: 4, height: 4})};
    minimapRenderer.drawHeading = (sprite, heading) => calls.push([sprite.texture, heading]);
    function draw(now = 0) {
        calls.length = 0;
        renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 152, height: 152},
            {client, manager, textures, minimapRenderer, now, hitRects: [], clip: {x0: 0, y0: 0, x1: 152, y1: 152}});
        return calls;
    }
    return {draw, client, view, renderer, minimapRenderer};
}

test("the helm shows a preview and the direction sent for 30 client cycles", () => {
    const {client, view, draw} = widget();
    client.interactionModes.set(-1, 2, 1);
    client.worldRenderer = {getControlledPlayerWorldViewId: () => 7, clearWorldEntityLocs() {}};
    client.widgetPointer = {x: 76, y: 35};
    assert.deepEqual(draw().at(-1), ["mapmarker,2", 8]);
    const socket = {send(packet) { assert.deepEqual(JSON.parse(packet), {type: "set_heading", heading: 12}); }};
    client.clientState.cameraTarget = client.worldViewManager.getWorldEntity(7);
    const aim = headingAction(client, {x: (view.x + 6) * 128, z: view.z * 128});
    sendHelmHeading(client, socket, aim.heading, aim.entity);
    const {until} = client.clientState.helmHeading;
    assert.equal(until % 20, 0);
    assert.deepEqual(draw(until - 1).slice(-2), [["mapmarker,2", 8], ["mapmarker,3", 12]]);
    assert.deepEqual(draw(until).at(-1), ["mapmarker,2", 8]);
    client.interactionModes.reset(-1);
    assert.deepEqual(draw(until), [["ship", 0, 0]]);
    client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [], newSpawns: []});
    assert.equal(client.clientState.helmHeading, undefined);
});

test("nested actor indices, tile corners, levels and hint targets follow each visible ship", () => {
    const {client, view, draw} = widget();
    const item = {uid: 1, itemId: 995, count: 1, level: 1, x: 6459, z: 35, worldViewId: 7};
    client.updateGroundItems([item, {...item, uid: 2, level: 0}]);
    const slot = npcActorId(4, 7);
    const npc = {x: 4, z: 3, level: 1, type: 1, worldViewId: 7};
    view.npcs.set(slot, npc);
    client.npcEcs.actors.set(slot, npc);
    view.players.set(2, {x: 6458, z: 35, level: 1, onWorldEntity: true});
    view.players.set(3, {x: view.x - 0.5, z: view.z - 0.5, level: 0});
    assert.deepEqual(draw(), [["ship", 0, 0], ["mapdots,0", 72, 76], ["mapdots,1", 78, 74],
        ["mapdots,2", 70, 74], ["mapdots,2", 74, 74]]);
    try {
        setHintArrowTile(6459, 35, 0, 2);
        assert.deepEqual(draw().at(-1), ["mapmarker,1", 74, 74]);
        setHintArrowNpc(4);
        assert.deepEqual(draw().at(-1), ["mapmarker,1", 78, 74]);
        setHintArrowPlayer(2);
        assert.deepEqual(draw().at(-1), ["mapmarker,1", 70, 74]);
        client.activeWorldEntityIds = [];
        assert.deepEqual(draw(), [["mapdots,2", 74, 74]]);
    } finally {
        clearHintArrow();
    }
});

function target(client, kind, id) {
    client.applyServerPacket({type: "camera_target", bytes: btoa(String.fromCharCode(-kind & 255, id, 0, 0, 0))});
}

test("steering follows the live boat, preserving rider hints, deck telemetry and fractional follow", () => {
    const {client, view, draw, minimapRenderer} = widget();
    const worlds = client.worldViewManager, boat = worlds.getWorldEntity(7);
    view.hidden = false;
    view.local = {id: 1, x: 6458.25, z: 36.125, level: 1, worldViewId: 7};
    client.interactionModes.set(-1, 2, 1);
    assert.deepEqual(draw(), [["ship", 3, -4], [null, 75, 75]]);
    target(client, 2, 7);
    try {
        setHintArrowPlayer(1);
        assert.deepEqual(draw(), [["ship", 0, 0], ["mapmarker,1", 71, 70], [null, 72, 71]]);
    } finally {
        clearHintArrow();
    }
    const clicks = minimapRenderer.clickGeometry;
    client.worldEntityTypeLoader = undefined;
    assert.deepEqual(draw(), []);
    client.worldEntityTypeLoader = {load: () => raft};
    assert.deepEqual(clicks.tileAt(76, 76), {x: 3216, y: 3182});
    assert.deepEqual(clicks.telemetry(76, 76, false), {dx: 0, dy: 0, fineX: 352, fineY: 592, yaw: 0, shift: false});
    const host = {}, orbit = {yaw: 0, pitch: 0.6};
    function follow(cycle) {
        const focus = sailingCameraTarget(client, 7);
        assert.equal(focus, boat.position);
        updateCameraFollow(host, orbit, view.local, 0, ...root, {width: 334, height: 334, scale: 256, zoom: 256}, cycle, focus);
    }
    follow(10);
    boat.queuePosition({...position, x: position.x + 125, orientation: 512});
    worlds.interpolateEntities(10, 0);
    worlds.interpolateEntities(20, 0.5);
    follow(20.5);
    assert.equal(host.followCamFocalXSub, position.x + 31 * 10.5 / 16);
    assert.deepEqual(draw()[0], ["ship", 0, 0]);
    assert.deepEqual(client.minimapGeometry.worldToMinimap(boat.position.x / 128, boat.position.z / 128), [76, 76]);
    client.clientState.helmHeading = {id: 7};
    target(client, 0, 1);
    assert.equal(client.clientState.helmHeading, undefined);
    assert.deepEqual(draw().at(-1), [null, 75, 75]);
});

test("a camera target cannot survive removal, reset, transfer, id reuse or relog", () => {
    const {client, worlds, entity} = setup();
    assert.throws(() => client.applyServerPacket({type: "camera_target", bytes: "AA=="}), /length/i);
    target(client, 2, 3);
    assert.equal(client.clientState.cameraTarget, undefined);
    target(client, 2, 7);
    assert.equal(sailingCameraTarget(client, 3), undefined);
    handleInboundSync({type: "tick", position: {worldViewId: 7}, buildBase: root}, client.clientState);
    assert.equal(client.clientState.cameraTarget, entity);
    handleInboundSync({type: "tick", position: {worldViewId: 3}}, client.clientState);
    assert.equal(client.clientState.cameraTarget, undefined);
    target(client, 2, 7);
    client.applyServerPacket({type: "camera_reset", bytes: ""});
    assert.equal(client.clientState.cameraTarget, undefined);
    target(client, 2, 7);
    client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [], newSpawns: []});
    worlds.createWorldView({entityIndex: 7, baseX: 6456, baseY: 32, sizeX: 1, sizeZ: 1, configId: 1});
    client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [], newSpawns: [{entityIndex: 7, position}]});
    assert.equal(client.clientState.cameraTarget, undefined);
    target(client, 2, 7);
    assert.equal(client.clientState.cameraTarget, worlds.getWorldEntity(7));
    client.resetSession();
    assert.equal(client.clientState.cameraTarget, undefined);
});

test("239 local-player offset at the helm across all zooms, UI percentages and densities", () => {
    const {client, renderer, view, draw} = widget();
    view.hidden = false;
    view.local = {id: 1, x: 6458.25, z: 36.125, level: 1, worldViewId: 7};
    target(client, 2, 7);
    const boat = client.worldViewManager.getWorldEntity(7);
    const bytes = Buffer.alloc(25 * 301 * 3 * 8);
    let offset = 0;
    for (let q = 8; q <= 32; q++) for (let p = 100; p <= 400; p++) for (let d = 1; d <= 3; d++) {
        client.minimapZoom = q / 4;
        setOsrsInterfaceScalingPercent(p);
        const {renderScale} = getUiRenderMetrics(3200, 2300, d, true);
        renderer.scaleX = renderer.scaleY = renderScale;
        view.angle = ((q * 503 + p * 137 + d * 601) & 16383) * Math.PI / 8192;
        boat.position.orientation = (p * 17 + q * 37 + d * 281) & 2047;
        const [ship, dot] = draw();
        assert.deepEqual(ship, ["ship", 0, 0]);
        offset = bytes.writeInt32LE(Math.round(dot[1] * renderScale), offset);
        offset = bytes.writeInt32LE(Math.round(dot[2] * renderScale), offset);
    }
    // Java class476 projection, client.method1905 and method2023, then
    // physical pixel alignment (logical * percent * density + 50) / 100.
    assert.equal(crc32(bytes), 1974268974);
});

test("boarding either boat preserves the nearby deck rebuilt before the observer ADD", () => {
    const sloop = {...raft, baseYOffset: 0, boundsY: -256, boundsWidth: 384, boundsHeight: 1280, spriteId: 7290};
    for (const [first, second] of [[1, 3], [3, 1]]) for (const ready of [true, false]) {
        const {client, view, draw} = widget();
        const other = 7, own = 3;
        const worlds = client.worldViewManager;
        client.worldEntityTypeLoader = {load: id => id === 1 ? raft : sloop};
        const overlays = new Map([[other, {}]]);
        client.worldRenderer = {
            getOverlayMapForEntity: id => overlays.get(id),
            clearWorldEntityLocs: id => overlays.delete(id),
        };
        const rebuild = (entityIndex, configId) => client.handleRebuildWorldEntity({
            entityIndex, configId, baseX: 6400 + entityIndex * 8, baseY: 32, sizeX: 1, sizeZ: configId === 1 ? 1 : 2,
        });
        rebuild(other, first);
        rebuild(own, second);
        view.local = {id: 1, worldViewId: own, x: 6427, z: 35, level: 1};
        const update = (count, newSpawns) => client.handleWorldEntityInfo({oldCount: count,
            oldUpdates: Array.from({length: count}, () => ({updateType: 1})), newSpawns});
        // Embark replaces the observer list with just the rider's boat for one tick.
        update(0, [{entityIndex: own, drawMode: 2, position: {...position, x: position.x + 512}}]);
        assert.equal(draw().length, 1);
        assert.ok(overlays.has(other));
        if (ready) overlays.set(own, {});
        rebuild(other, first);
        const rebuilt = worlds.getWorldView(other);
        update(1, [{entityIndex: other, drawMode: 1, position}]);
        overlays.set(own, {});
        update(2, []);
        assert.equal(worlds.getWorldView(other), rebuilt);
        assert.ok(overlays.has(other));
        assert.deepEqual(client.activeWorldEntityIds, [own, other]);
        assert.equal(draw().filter(([kind]) => kind === "ship").length, 2);
    }
});

test("an expired replacement discards only the deck that did not return", () => {
    const {client, worlds} = setup();
    const spawn = entityIndex => ({entityIndex, drawMode: 1, position});
    worlds.createWorldView({entityIndex: 8, sizeX: 1, sizeZ: 1});
    client.handleWorldEntityInfo({oldCount: 1, oldUpdates: [{updateType: 1}], newSpawns: [spawn(8)]});
    client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [], newSpawns: [spawn(3)]});
    for (const pending of client.replacedWorldEntities.values()) pending.until = 0;
    client.handleRebuildWorldEntity({entityIndex: 7, sizeX: 1, sizeZ: 1, configId: 1});
    client.handleWorldEntityInfo({oldCount: 1, oldUpdates: [{updateType: 1}], newSpawns: [spawn(7)]});
    assert.ok(worlds.getWorldEntity(7)?.hasPosition);
    assert.equal(worlds.getWorldEntity(8), undefined);
    assert.equal(client.replacedWorldEntities.size, 0);
});

test("a removed slot reused in the same update keeps its new deck", () => {
    for (const ids of [[7], [7, 3]]) {
        const {client, worlds} = setup();
        const overlay = {controller: new AbortController()};
        const renderer = client.worldRenderer = Object.assign(Object.create(WebGLOsrsRenderer.prototype), {
            osrsClient: client, worldEntityOverlays: new Map([[7, overlay]]),
            worldEntityLocs: new Map([[7, {locAnimTimers: new Map()}]]),
        });
        client.interactionModes.set(7, 2, 1);
        client.clientState.gfxManager.world.add({worldViewId: 7});
        client.handleRebuildWorldEntity({entityIndex: 7, sizeX: 1, sizeZ: 2, configId: 3});
        const rebuilt = worlds.getWorldView(7);
        client.handleWorldEntityInfo({oldCount: 1, oldUpdates: [{updateType: 0}],
            newSpawns: ids.map(entityIndex => ({entityIndex, drawMode: 1, position}))});
        assert.equal(worlds.getWorldView(7), rebuilt);
        assert.equal(worlds.getWorldEntity(7).configId, 3);
        assert.equal(renderer.worldEntityOverlays.get(7), overlay);
        assert.equal(overlay.controller.signal.aborted, false);
        assert.equal(renderer.worldEntityLocs.has(7), false);
        assert.equal(client.interactionModes.worlds.has(7), false);
        assert.equal(client.clientState.gfxManager.world.size, 0);
        assert.equal(client.replacedWorldEntities.size, 0);
    }
});

test("a placement frame precedes widget paint and keeps packet order independent of mesh readiness", () => {
    const {client, view, worlds, entity} = setup();
    entity.drawMode = 1;
    const other = worlds.getWorldEntity(3);
    other.drawMode = 1;
    other.setPosition(position);
    client.activeWorldEntityIds = [7, 3];
    const hidden = frame => [...frame.values()].filter(d => d.hidden).map(d => d.view.id);
    const placements = placeWorldEntities(client, view);
    assert.deepEqual(hidden(placements), [3]);
    // The same frame can be painted more than once without accumulating dots.
    const paint = () => minimapWorlds(client, {...view, placements}).decks;
    paint().get(7).players = [1];
    other.position.x += 512;
    assert.deepEqual(hidden(paint()), [3]);
    assert.equal(paint().get(7).players, undefined);
    assert.deepEqual(hidden(placeWorldEntities(client, view)), []);
    other.setPosition(position);
    client.activeWorldEntityIds.reverse();
    assert.deepEqual(hidden(placeWorldEntities(client, view)), [7]);
    entity.drawMode = 2;
    assert.deepEqual(hidden(placeWorldEntities(client, view)), [3]);
    client.activeWorldEntityIds = [3]; // previous mesh can still be resident
    assert.deepEqual(hidden(placeWorldEntities(client, view)), []);
    assert.equal(placeWorldEntities(client, view).has(7), false);
});

test("cache 2796 sloop signed offset rotates with the hull and exact touching bounds count", () => {
    const {client, view, worlds, entity} = setup();
    const sloop = new WorldEntityType();
    sloop.decode(Buffer.from("14095b020104ffc005000008018009050007ff0019347418011a1c7a00", "hex"));
    assert.deepEqual([sloop.boundsWidth, sloop.boundsHeight, sloop.boundsY, sloop.sceneTintHsl],
        [384, 1280, -256, 39188]);
    client.worldEntityTypeLoader = {load: id => id === 3 ? sloop : raft};
    worlds.getWorldView(3).configId = 3;
    const other = worlds.getWorldEntity(3);
    client.activeWorldEntityIds = [3, 7];
    const hidden = (x, orientation) => {
        other.setPosition({...position, x: position.x + x, orientation});
        return [...placeWorldEntities(client, view).values()].filter(d => d.hidden).map(d => d.view.id);
    };
    other.drawMode = 1;
    entity.drawMode = 2;
    view.local = {level: 1, worldViewId: 7};
    assert.deepEqual(hidden(512, 0), []);
    assert.deepEqual(hidden(257, 0), [3]);
    assert.deepEqual(hidden(258, 0), []);
    assert.deepEqual(hidden(512, 512), []);
    assert.deepEqual(hidden(512, 1536), [3]);
    assert.deepEqual(hidden(0, 1024), [3]);
    entity.drawMode = 1;
    other.drawMode = 2;
    view.local.worldViewId = 3;
    assert.deepEqual(hidden(0, 1024), [7]);
    assert.deepEqual(hidden(-512, 0), []);
});

test("only eligible root actors suppress a nearby mode-1 boat and its attached graphics", () => {
    const {client, view, entity} = setup();
    entity.drawMode = 1;
    const npc = {level: 0, x: view.x - 0.5, z: view.z - 0.5, size: 1, modelType: 42};
    const type = {actions: []};
    client.npcEcs.npcTypeLoader = {load: () => type};
    view.npcs.set(1, npc);
    const renderer = {worldEntityOverlays: new Map([[7, {meshes: new Map([["100,0", {}]])}]]),
        worldEntityAnimator: {getTransform: () => ({matrix: []})}};
    const visible = () => {
        renderer.interactionView = {placements: placeWorldEntities(client, view)};
        return !!getGfxPlacement({renderer, baseX: 6400, baseZ: 0, groundY: () => 0}, 6456, 33, 1, 0, 7);
    };
    assert.equal(visible(), true);
    type.actions.push("Talk-to");
    assert.equal(visible(), false);
    npc.worldViewId = 7;
    assert.equal(visible(), true);
    npc.worldViewId = -1;
    npc.level = 1;
    assert.equal(visible(), true);
    npc.level = 0;
    npc.x += 1; // adjacent to the raft's edge, outside the inset rectangle
    assert.equal(visible(), true);
    npc.x -= 1 / 128;
    assert.equal(visible(), false);
    entity.drawMode = 2;
    assert.equal(visible(), true);
});
