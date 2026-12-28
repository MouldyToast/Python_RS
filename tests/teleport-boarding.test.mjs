import assert from "node:assert/strict";
import test from "node:test";
import { GameRenderer } from "../web/game/GameRenderer.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { GameState } from "../web/game/login/GameState.js";
import { isCacheable, recordVarReads, terrainCacheKey, varReadsMatch } from "../web/game/worker/MapSquareCache.js";
import { SceneFrameHold } from "../web/render/SceneFrameHold.js";
import { LoadingMessageOverlay } from "../web/ui/devoverlay/LoadingMessageOverlay.js";
import { VarManager } from "../web/rs/config/vartype/VarManager.js";

test("gangplank varbits batch the affected locs, doors and decks only", async () => {
    const locs = new Map([[1, {transforms: [10, 11], transformVarbit: 19104,
        transform: vars => ({id: 10 + vars.getVarbit(19104)})}],
        [2, {transforms: [12, 13], transformVarbit: -1, transformVarp: 7,
            transform: vars => ({id: 12 + vars.getVarp(7)})}], [13, {name: "Gate"}]]);
    const square = (x, ...ids) => ({x: x * 64, z: 49 * 64, sceneryVars: {}, tileLocIdsByLevel: [Int32Array.from(ids)]});
    const client = {locTypeLoader: {load: id => locs.get(id)}, cs2Vm: {varManager: {varBitTypeLoader: {load: () => ({baseVar: 5056})}}}};
    const calls = [];
    const renderer = Object.assign(Object.create(GameRenderer.prototype), {
        osrsClient: client, changedVarps: new Set(), multiLocBuilds: new WeakMap(),
        mapManager: {terrain: new Map([[1, square(47, 1, 1)], [2, square(48, 3)], [3, square(46, 1, 2)]])},
        worldEntityOverlays: new Map([[1024, {meshes: new Map([[0, {...square(100, 1), worldViewId: 1024}]])}]]),
        reloadMultiLocSquare: (...args) => calls.push(args), scheduleWorldEntityLocRebuild: id => calls.push(id),
    });
    const aboard = {varbits: {19104: 1}, varps: {7: 1}};
    client.varManager = VarManager.fromSceneryVars(aboard);
    renderer.updateSceneryVars({}, aboard);
    await Promise.resolve();
    assert.deepEqual(calls.splice(0), [[47, 49, "loc"], [46, 49, "full"], 1024]);
    renderer.onVarpChange(5056);
    await Promise.resolve();
    assert.deepEqual(calls, []);
    client.varManager = VarManager.fromSceneryVars({});
    renderer.updateSceneryVars(aboard, {});
    await Promise.resolve();
    assert.deepEqual(calls, [[47, 49, "loc"], [46, 49, "full"], 1024]);
});

test("deck builds and partial loc updates bypass persistent terrain storage", () => {
    assert.equal(isCacheable({instance: true, worldEntity: true}), false);
    assert.equal(isCacheable({instance: true}), false);
    assert.equal(isCacheable({locUpdate: "loc"}), false);
    assert.equal(isCacheable({instance: false}), true);
});

test("all-plane cache hits ignore unrelated selectors but recheck actual icon reads", async () => {
    const input = {source: {squares: ["47,49"], variantKey: "[59832]"}, scene: {}, allPlanes: true,
        layers: new Map(), scrollingLayers: new Set(), level: 0};
    assert.equal(await terrainCacheKey(input), await terrainCacheKey({...input, level: 1, minimapVars: {varps: {10: 1}}}));
    const vars = VarManager.fromSceneryVars({varbits: {19104: 1}});
    const {reads} = recordVarReads(vars, vm => [vm.getVarbit(19104), vm.getVarp(5)]);
    assert.equal(varReadsMatch(vars, reads), true);
    assert.equal(varReadsMatch(VarManager.fromSceneryVars({}), reads), false);
});

test("only the fade waits on a held teleport, closes once, and never closes a replacement", async () => {
    const hold = new SceneFrameHold(), calls = [], target = (161 << 16) | 1;
    const groups = new Map();
    for (const groupId of [174, 160]) {
        const widget = {groupId, uid: (groupId << 16) | 2, onTimer: [groupId]};
        groups.set(groupId, {groupId, widgets: new Map([[widget.uid, widget]])});
    }
    const manager = {groups, root: {initialized: true}, interfaceParents: new Map([[target, {group: 174}]]),
        isEffectivelyHidden: () => false, getWidgetByUid: uid => groups.get(uid >>> 16).widgets.get(uid)};
    manager.getActiveTimerWidgets = () => [...groups.values()].flatMap(group =>
        [...group.widgets.values()].filter(widget => widget.onTimer));
    const client = new OsrsClient();
    client.widgetManager = manager;
    client.worldRenderer = {sceneFrameHold: hold};
    client.runWidgetListener = (_, args) => calls.push(args[0]);
    client.initWidgetTransmitProcessor();
    const processor = client.widgetTransmitProcessor;
    hold.update(true, false, 0);
    await processor.processWidgetTimers();
    await client.processScriptEvents();
    assert.equal(processor.holdServerClose(target, () => calls.push("close")), true);
    assert.deepEqual(calls, [160]);
    hold.update(true, true, 100);
    await processor.processWidgetTimers();
    await client.processScriptEvents();
    manager.getWidgetByUid((174 << 16) | 2).onTimer = undefined;
    await processor.processWidgetTimers();
    await client.processScriptEvents();
    hold.update(true, false, 200);
    processor.holdServerClose(target, () => calls.push("wrong"));
    processor.onServerOpen(target, 999);
    hold.update(true, false, 10200);
    await processor.processWidgetTimers();
    await client.processScriptEvents();
    assert.deepEqual(calls, [160, 174, 160, "close", 160, 160]);
    assert.equal(hold.isHolding, false);
});

test("in-game loading message waits 150ms, clears on readiness and resets at logout", () => {
    const overlay = new LoadingMessageOverlay();
    const maps = {isViewSquareReady: () => false};
    const update = t => overlay.update(t, GameState.LOGGED_IN, maps);
    update(10);
    assert.equal(update(159), false);
    assert.equal(update(160), true);
    assert.equal(overlay.sceneLoading, true);
    maps.isViewSquareReady = () => true;
    assert.equal(update(170), true);
    maps.isViewSquareReady = () => false;
    update(180);
    overlay.update(300, GameState.LOGIN_SCREEN, maps);
    assert.equal(update(330), false);
    assert.equal(overlay.sceneLoading, false);
});

test("a nearby replacement keeps its old deck until the new overlay is ready", () => {
    const client = new OsrsClient();
    let drawn;
    const cleared = [];
    client.worldRenderer = {clearWorldEntityLocs: id => cleared.push(id), getOverlayMapForEntity: () => drawn};
    const position = {x: 1000, y: 0, z: 2000, orientation: 0};
    const spawn = entityIndex => ({entityIndex, position});
    for (const entityIndex of [1, 2]) client.handleRebuildWorldEntity({entityIndex, sizeX: 1, sizeZ: 1});
    const update = (oldUpdates, newSpawns = []) => client.handleWorldEntityInfo({oldCount: oldUpdates.length, oldUpdates, newSpawns});
    update([], [spawn(1)]);
    update([{updateType: 0}], [spawn(2)]);
    update([{updateType: 1}]);
    assert.deepEqual(cleared, []);
    drawn = {};
    update([{updateType: 1}]);
    assert.deepEqual(cleared, [1]);
    update([]);
    assert.deepEqual(cleared, [1, 2]);
});

test("standard detail submits the destination grid without waiting on earlier WebGL uploads", async () => {
    const {MapManager} = await import("../web/game/MapManager.js");
    const reads = [];
    const controller = new AbortController();
    const manager = new MapManager(undefined, {
        signal: controller.signal,
        readSquare(x, z, required, signal) {
            reads.push([x, z]);
            return new Promise((_, reject) => signal.addEventListener("abort", () => reject(signal.reason)));
        },
        onDraw() {},
    });
    try {
        manager.update({x: 50 * 64, z: 50 * 64});
        assert.equal(reads.length, manager.gridMapIds.filter(square => manager.isMapInView(square.mapId)).length);
        assert.ok(reads.length >= 4);
        assert.deepEqual(reads[0], [manager.gridMapIds[0].mx, manager.gridMapIds[0].mz]);
    } finally {
        controller.abort();
        manager.dispose();
    }
});

test("cold fade runs the scoped postScript before transmit and cannot draw the raw black widget", async () => {
    const {WidgetManager} = await import("../web/widgets/WidgetManager.js");
    const {WidgetsOverlay} = await import("../web/ui/devoverlay/WidgetsOverlay.js");
    const {Cs2Vm} = await import("../web/rs/cs2/Cs2Vm.js");
    const targetUid = (161 << 16) | 1, fadeUid = (174 << 16) | 2;
    const widget = uid => ({uid, groupId: uid >>> 16, parentUid: -1, type: 0, onResize: [11], onSubChange: [12]});
    const manager = new WidgetManager({loadWidgetGroup: async id => {
        const uid = id === 161 ? targetUid : fadeUid;
        return {widgets: new Map([[uid, widget(uid)]])};
    }});
    await manager.setRootInterface(161);
    const events = [], loading = Promise.withResolvers(), vm = new Cs2Vm({});
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: manager, cs2Vm: vm, prepareCs2Types() {}, startClientTickLoop() {},
        clientScripts: {isPrepared: () => false, prepareScripts: () => loading.promise},
        widgetTransmitProcessor: {
            onServerOpen() {},
            triggerInitialVarTransmitForGroup() { events.push("transmit"); },
        },
    });
    const overlay = new WidgetsOverlay({style: {}}, {}, {}, {}, {}, client);
    overlay.scheduleDraw = () => events.push("defer");
    manager.onResizeListener = () => overlay.draw();
    manager.onSubChangeListener = (_, node) => { if (node.groupId === 174) events.push("subchange"); };
    const args = [0, 255, 0, 0, 15];
    vm.run = (script, ints) => {
        assert.equal(vm.activeWidget, manager.getWidgetByUid(targetUid));
        assert.equal(vm.dotWidget, vm.activeWidget);
        assert.ok(manager.getWidgetByUid(fadeUid));
        assert.deepEqual(ints, args);
        events.push(script.id);
    };
    const payload = {targetUid, groupId: 174, mode: 1, postScripts: [{scriptId: 948, args}]};
    const opening = client.mountSubInterface(payload);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(manager.interfaceParents.has(targetUid), false);
    loading.resolve(new Map([[948, {id: 948}]]));
    await opening;
    assert.deepEqual(events, ["defer", "subchange", 948, "transmit"]);
    assert.equal(vm.activeWidget, undefined);
    assert.equal(manager.root.mountingSubInterface, false);
    vm.run = () => { throw new Error("interrupted"); };
    await assert.rejects(client.mountSubInterface(payload), /interrupted/);
    assert.equal(manager.root.mountingSubInterface, false);
    const stale = client.mountSubInterface(payload);
    manager.clear();
    await stale;
    assert.equal(manager.interfaceParents.size, 0);
});
