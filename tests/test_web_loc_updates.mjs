import assert from "node:assert/strict";
import { test } from "node:test";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { handleInboundWorld } from "../web/network/serverConnection/handlers/inboundWorld.js";
import { clearLocGroup, clearLocUpdates, getLocUpdates, onLocAddChange, scheduleLocGeometryUpdate } from "../web/render/render/locs.js";
import { LocAnimated } from "../web/render/loc/LocAnimated.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { LOC_RELOAD_FLUSH_DELAY_MS } from "../web/render/render/constants.js";
import { render } from "../web/render/render/frame/render.js";
import { beginLocReloadBatch, cancelLocReload, clearMaps } from "../web/render/render/map.js";
import { applyWorldEntityLoc } from "../web/render/render/worldEntity.js";
import { MapManager } from "../web/game/MapManager.js";
import { animationTrack } from "../web/scene_actor.js";
import { getLocAnimationDurationMs, onLocAnim, onLocAnimationReady, onLocDel } from "../web/render/render/locs2.js";
import { getLocAnimationOverride, isLocSuppressed, locOverridesBySlot } from "../web/rs/scene/LocOverride.js";

test("revision 243 zone envelopes and both loc-add formats follow the native producers", () => {
    const buildBase = [3200, 3200];
    const decode = (type, bytes, zone) => decodeServerPacket(type, Uint8Array.from(bytes), {buildBase, zone});
    const zone = {x: 3224, y: 3232, level: 2};
    assert.deepEqual(decode("zone_partial", [130, 152, 96]).payload, zone);
    assert.deepEqual(decode("zone_full", [224, 152, 254]).payload, zone);
    const tile = {x: 3226, y: 3237};
    assert.deepEqual(decode("loc_add_change_v3", [111,129,130,69,110,116,101,114,0,138,97,37,43], zone), {
        type: "loc_add_change", payload: {tile, level: 2, shape: 10, rotation: 3, locId: 24970, opFlags: 17, ops: [[2, "Enter"]]},
    });
    assert.deepEqual(decode("loc_add_change_v4", [217,91,255,127,80,105,99,107,0,238,1,0,63], zone), {
        type: "loc_add_change", payload: {tile, level: 2, shape: 22, rotation: 1, locId: 65599, opFlags: 18, ops: [[1, "Pick"]]},
    });
    assert.deepEqual(decode("loc_del", [43,219], zone), {type: "loc_del", payload: {tile, level: 2, shape: 10, rotation: 3}});
    assert.deepEqual(decode("loc_anim", [219,171,113,1], zone),
        {type: "loc_anim", payload: {tile, level: 2, shape: 10, rotation: 3, animId: 497}});
    assert.equal(decode("loc_anim", [219,171,127,255], zone).payload.animId, -1);
});

test("replayed add preserves the cache replacement, and a delete restores the other cache loc", t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    let rebuilds = 0;
    const host = {addedLocs: new Map(), locOverrides: new Map(), locMapRevisions: new Map(),
        locAnimationOverrides: new Map(), locAnimTimers: new Map(),
        locRevision: 0, beginLocReloadBatch: () => rebuilds++};
    const tile = {x: 3226, y: 3237};
    const zone = {x: 3224, y: 3232, level: 2};
    const client = {
        onZoneFullFollows: zone => clearLocUpdates(host, zone),
        onLocAddChange: (...args) => onLocAddChange(host, ...args),
        onLocDel: (...args) => onLocDel(host, ...args),
    };
    const add = {tile, level: 2, shape: 10, rotation: 3, locId: 0};
    const suppresses = (id, rotation, instance) => isLocSuppressed(
        locOverridesBySlot(getLocUpdates(host, 50, 50), 3200, 3200), id, 26, 37, 2, 10, rotation, instance);
    handleInboundWorld(client, "zone_partial", zone);
    assert.equal(client.locZone, zone);
    handleInboundWorld(client, "loc_add_change", add);
    handleInboundWorld(client, "loc_add_change", add);
    assert.equal(host.locRevision, 1);
    assert.equal(suppresses(999, 3), true);
    assert.equal(suppresses(999, 1), false);
    assert.equal(suppresses(999, 1, true), true);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    assert.equal(rebuilds, 1);

    handleInboundWorld(client, "loc_del", add);
    assert.equal(suppresses(999, 3), false);
    assert.equal(suppresses(0, 3), true);
    handleInboundWorld(client, "zone_full", zone);
    assert.equal(suppresses(0, 3), false);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    assert.equal(rebuilds, 2);
});

test("prepared rope sequence starts on the exact slot and returns to its rest frame", () => {
    const track = {
        preparedOrigin: {tileX: 10, tileY: 11, shape: 10, rotation: 2, locId: 23131},
        locsAnimated: [{level: 0, seqId: 497}],
        timeline: animationTrack([60, 80], 0, null, []),
    };
    const tile = {x: 3210, y: 3211};
    assert.equal(LocAnimated.update(track, 0), Infinity);
    assert.equal(track.locsAnimated[0].frame, -1);
    assert.equal(LocAnimated.playPrepared([track], tile, 23131, 1, 10, 2, 497, 100), undefined);
    assert.equal(LocAnimated.playPrepared([track], tile, 23131, 0, 10, 0, 497, 100), undefined);
    assert.equal(LocAnimated.playPrepared([track], tile, 23131, 0, 10, 2, 497, 100), track);
    assert.equal(track.locsAnimated[0].frame, 0);
    assert.equal(LocAnimated.update(track, 170), 240);
    assert.equal(track.locsAnimated[0].frame, 1);
    assert.equal(LocAnimated.update(track, 240), Infinity);
    assert.equal(track.started, undefined);
    assert.equal(track.locsAnimated[0].frame, -1);
});

test("forced sequence overrides preserve removals and only expire their own request", t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const tile = {x: 3226, y: 3237};
    const host = {addedLocs: new Map(), locOverrides: new Map(), locAnimationOverrides: new Map(),
        locAnimTimers: new Map(), locMapRevisions: new Map(), locRevision: 0,
        osrsClient: {seqTypeLoader: {load: id => ({
            497: {frameStep: -1, frameLengths: [25, 25]},
            478: {frameStep: 3, frameLengths: [10, 10, 10]},
        })[id]}}};
    const readOverride = id => getLocAnimationOverride(locOverridesBySlot(getLocUpdates(host, 50, 50), 3200, 3200),
        id, 26, 37, 0, 10, 3);
    onLocDel(host, tile, 0, 10, 3);
    onLocAddChange(host, 24970, tile, 0, 10, 3);
    onLocAnim(host, tile, 0, 10, 3, 497);
    assert.equal(readOverride(24970), 497);
    assert.equal(readOverride(1187), undefined);
    assert.equal(host.locOverrides.size, 1);
    t.mock.timers.tick(3000);
    assert.equal(readOverride(24970), 497);
    onLocAnimationReady(host, host.locAnimationOverrides.values());
    t.mock.timers.tick(600);
    onLocAnim(host, tile, 0, 10, 3, 478);
    t.mock.timers.tick(3000);
    assert.equal(readOverride(24970), 478);
    onLocAnim(host, tile, 0, 10, 3, -1);
    assert.equal(readOverride(24970), -1);
    onLocAnimationReady(host, host.locAnimationOverrides.values());
    t.mock.timers.tick(2400);
    assert.equal(readOverride(24970), undefined);
    assert.equal(host.locOverrides.size, 1);
    assert.equal(getLocAnimationDurationMs({skeletalId: 9, skeletalDuration: 50}), 1120);
    clearLocUpdates(host);
});

test("raft helm tracks start from the packet clock after delayed deck uploads", t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const view = {id: 5};
    const tile = {x: 6435, y: 36};
    const slot = "6435,36,1,10,0";
    const host = {worldEntityLocs: new Map(), osrsClient: {
        seqTypeLoader: {load: () => ({frameStep: 6})},
    }};
    const client = {worldRenderer: {applyWorldEntityLoc: applyWorldEntityLoc.bind(null, host)}};
    const send = (animId, receivedAt) => handleInboundWorld(client, "loc_anim",
        {tile, level: 1, shape: 10, rotation: 0, animId}, view, receivedAt);

    function install(seqId) {
        const deck = host.worldEntityLocs.get(view.id);
        const square = Object.assign(Object.create(WebGLMapSquare.prototype), {
            host: {createBuffer: () => ({})}, locTracks: [], locBuffers: new Map(), sceneryAnimations: [],
            locAnimationOverrides: new Map(deck.locAnimationOverrides),
        });
        const frames = Array.from({length: 6}, () => [[0, 3], [3, 0]]);
        const packed = {vertices: new Float32Array(9), frames, min: [0, 0, 0], max: [1, 1, 1],
            durations: Array(6).fill(200), looping: true, loopStart: 0 };
        square.installInstanceLocTracks([{packed, offset: [0, 0, 0], packetSlot: slot,
            geometryKey: String(seqId), locsAnimated: [{seqId}]}]);
        return square;
    }

    send(13336, 1000);
    const first = install(13336);
    first.updateAnimatedLocs(1640);
    assert.equal(first.locTracks[0].started, 1000);
    assert.equal(first.locsAnimated[0].frame, 3);

    send(13336, 7060);
    const rebuilt = install(13336);
    rebuilt.updateAnimatedLocs(7090);
    assert.equal(rebuilt.locTracks[0].started, 1000);
    assert.equal(rebuilt.locsAnimated[0].frame, 0);
    rebuilt.updateAnimatedLocs(7200);
    assert.equal(rebuilt.locsAnimated[0].frame, 1);

    send(13335, 7800);
    const changed = install(13335);
    changed.updateAnimatedLocs(7840);
    assert.equal(changed.locTracks[0].started, 7800);
    assert.equal(changed.locsAnimated[0].frame, 0);
});

test("door and tree packets queue geometry only for their own squares", t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const batches = [];
    const types = new Map([[1, {name: "Door", seqId: -1}], [2, {name: "Tree", seqId: -1}],
        [3, {name: "Tree stump", seqId: -1}]]);
    const host = {addedLocs: new Map(), locOverrides: new Map(), locMapRevisions: new Map(),
        locAnimationOverrides: new Map(), locAnimTimers: new Map(), locRevision: 0,
        osrsClient: {locTypeLoader: {load: id => types.get(id)}}, beginLocReloadBatch: batch => batches.push(batch)};
    const door = {x: 3202, y: 3201};
    const tree = {x: 3266, y: 3201};
    onLocAddChange(host, 1, door, 0, 0, 0);
    onLocAddChange(host, 2, tree, 0, 10, 0);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    batches.length = 0;
    onLocDel(host, door, 0, 0, 0);
    onLocAddChange(host, 1, door, 0, 0, 1);
    onLocDel(host, tree, 0, 10, 0);
    onLocAddChange(host, 3, tree, 0, 10, 0);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    assert.equal(batches.length, 1);
    assert.deepEqual([...batches[0]].map(([id, request]) => [id, request.group]),
        [["50,50", "door"], ["51,50", "loc"]]);
});

test("a loc refresh keeps the square, terrain, and advancing animation buffers", () => {
    const released = [];
    const host = {createBuffer: () => ({}), releaseBuffer: buffer => released.push(buffer),
        gl: {deleteBuffer: buffer => assert.notEqual(buffer, group.indexBuffer), deleteTexture() {}}};
    const group = {buffer: {}, indexBuffer: {}, bytes: 64};
    const track = {key: "fire", group, frames: [], started: 100, timeline: animationTrack([60, 80], 0, null, []),
        locsAnimated: [{level: 0, seqId: 478}], opaqueStart: 0, opaqueCount: 9};
    const terrain = {};
    const oldDoor = {};
    const oldLoc = {};
    const square = Object.assign(Object.create(WebGLMapSquare.prototype), {host, terrainBuffer: terrain,
        doors: {nativeScenery: {buffer: oldDoor}, bytes: 36}, nativeScenery: {buffer: oldLoc}, tileBytes: 0, locBytes: 36,
        sceneryAnimations: [track], sceneryBuffers: [group], sceneryStarts: new Map([["fire", 100]])});
    LocAnimated.update(track, 110);
    assert.equal(track.frame, 0);
    square.refreshDoorGeometry({doors: {}});
    assert.equal(square.sceneryAnimations[0], track);
    assert.deepEqual(released, [oldDoor]);
    square.refreshLocGeometry({terrainEnd: 0, opaqueEnd: 18}, [{...track, opaqueStart: 9}]);
    const refreshed = square.sceneryAnimations[0];
    assert.equal(refreshed.group, group);
    assert.equal(refreshed.started, 100);
    assert.equal(square.terrainBuffer, terrain);
    assert.deepEqual(released, [oldDoor, oldLoc]);
    assert.deepEqual(square.animatedOpaqueStarts, new Set([9]));
    LocAnimated.update(refreshed, 170);
    assert.equal(refreshed.frame, 1);
});

const settle = () => new Promise(resolve => setImmediate(resolve));

function residentScene(t) {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const installed = [], work = [];
    const renderer = {
        locMapRevisions: new Map(), locReloadVersions: new Map(), pendingLocReloadMaps: new Map(),
        pendingDoorLocUpdates: new Set(), pendingLocGeometryUpdates: new Set(), pendingLocUpdates: new Set(),
        nextLocReloadBatchId: 1, pendingLocReloadBatches: new Map(), queuedLocReloadBatchByMap: new Map(),
        activeLocReloads: new Map(), forceResize() {}, getPlayerRawPlane: () => 0,
        instanceHost: {sceneryVars: {varbits: {6: 1}}}, onLocAnimationReady() {}, registerMinimapSource() {},
        minimapIcons: new Map(), registerMinimapData() {},
        reloadMultiLocSquare: (...args) => scheduleLocGeometryUpdate(renderer, ...args),
    };
    const manager = renderer.mapManager = new MapManager(null, {
        client: {worldRenderer: renderer}, signal: new AbortController().signal, completedSquares: true,
        getLocRevision: key => renderer.locMapRevisions.get(key) ?? 0,
        canReuseMap: (key, source, mesh) => mesh.reloadVersion === renderer.locReloadVersions.get(key),
        hasTerrain: (x, z) => x === 50 && z === 50,
        onDraw() {}, releaseMesh() {}, installSquare() {assert.fail("unexpected ordinary build");},
    });
    const uploadHost = {mapManager: manager, mapsToLoad: [], pendingStreamMapsByGeneration: new Map(), scheduleDraw() {}};
    const host = renderer.mapLoadHost = {
        renderer, mapManager: manager, uploadHost, getSquareNpcBundles: () => [], uploadMaterials() {},
        loadVisibleNpcModels() {},
        installLocAnimations: (mesh, tracks, data) => mesh.refreshLocGeometry(data),
        squareBuildInput: (key, scene) => ({square: scene.square, sceneryVars: renderer.instanceHost.sceneryVars,
            locUpdates: {locAnimationOverrides: []}}),
        worker: {queueLoad(op, input, signal) {
            assert.equal(op, "map");
            const task = Promise.withResolvers();
            work.push({...task, signal, input, finish(reads = []) {
                task.resolve({reads, resident: {compact: true, square: input.square}});
            }});
            return task.promise;
        }},
    };
    renderer.beginLocReloadBatch = batch => beginLocReloadBatch(host, batch);
    renderer.cancelLocReload = key => cancelLocReload(host, key);
    for (const x of [50, 51]) {
        const key = x + ",50";
        const install = group => { installed.push([key, group]); return 2; };
        manager.activeViewKeys.add(key);
        manager.addMap(key, {sceneryAnimations: [], bytes: 10,
            refreshDoorGeometry: () => install("door"), refreshLocGeometry: () => install("loc"),
            refreshSceneGeometry: () => install("full")}, {compact: true, square: [x, 50], locRevision: 0});
    }
    const end = {endFrame() {}};
    const frame = async () => {
        render({renderer, uploadHost, draw() {}, groundItems: end, spotAnimCache: end, playerRenderer: end});
        await settle();
    };
    const edit = (x, group) => {
        const key = x + ",50";
        renderer.locMapRevisions.set(key, manager.getLocRevision(key) + 1);
        scheduleLocGeometryUpdate(renderer, x, 50, group);
    };
    const flush = () => t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    return {host, manager, renderer, work, installed, frame, edit, flush};
}

test("fractional movement before flush cannot admit a stale resident or declare it ready", async t => {
    const {manager, renderer, work, installed, frame, edit, flush} = residentScene(t);
    manager.update({x: 3225, z: 3225});
    edit(50, "door");
    manager.update({x: 3225.125, z: 3225});
    assert.equal(manager.loadingMapIds.size, 0);
    assert.equal(manager.isTargetMapReady("50,50"), false);
    assert.equal(work.length, 0);
    flush();
    assert.ok(work[0].input.doorOnly);
    assert.ok(renderer.pendingDoorLocUpdates.has("50,50"));
    work[0].finish();
    await settle();
    assert.equal(manager.isTargetMapReady("50,50"), false);
    await frame();
    assert.deepEqual(installed, [["50,50", "door"]]);
    assert.ok(manager.isTargetMapReady("50,50"));
    assert.equal(renderer.activeLocReloads.size + renderer.pendingDoorLocUpdates.size, 0);
});

test("only the latest locally queued geometry update can publish", async t => {
    const {manager, renderer, work, installed, frame, edit, flush} = residentScene(t);
    const square = manager.terrain.get("50,50"), untouched = manager.terrain.get("51,50");
    edit(50, "door");
    flush();
    edit(50, "loc");
    flush();
    assert.equal(work[0].signal.aborted, true);
    assert.equal(work[1].input.doorOnly || work[1].input.locOnly, false);
    work[0].finish();
    await settle();
    assert.equal(renderer.activeLocReloads.get("50,50").revision, 2);
    work[1].finish();
    await settle();
    await frame();
    assert.deepEqual(installed, [["50,50", "full"]]);
    assert.equal(manager.terrain.get("50,50"), square);
    assert.equal(manager.terrain.get("51,50"), untouched);
    assert.equal(manager.squares.get("50,50").locRevision, 2);
    assert.equal(manager.terrainBytes, 22);
});

test("loc batch installs together after every square is ready", async t => {
    const {host, renderer, work, installed, frame, edit, flush} = residentScene(t);
    edit(51, "door");
    edit(50, "door");
    flush();
    assert.deepEqual(work.map(task => task.input.square[0]), [50, 51]);
    work[1].finish();
    await settle();
    assert.deepEqual(host.uploadHost.mapsToLoad, []);
    work[0].finish();
    await settle();
    assert.deepEqual(installed, []);
    assert.equal(renderer.queuedLocReloadBatchByMap.size, 2);
    await frame();
    assert.deepEqual(installed, [["50,50", "door"], ["51,50", "door"]]);
    assert.equal(renderer.queuedLocReloadBatchByMap.size + renderer.pendingLocReloadBatches.size, 0);
});

for (const reason of ["failure", "cancelled", "selector"]) {
    test("TSPS gate publishes available leaves after " + reason + " and recovers on a later edit", async t => {
        const {host, renderer, work, installed, frame, edit, flush} = residentScene(t);
        const warn = t.mock.method(console, "warn", () => {});
        edit(50, "door");
        edit(51, "door");
        flush();
        work[0].finish();
        await settle();
        assert.deepEqual(host.uploadHost.mapsToLoad, []);
        if (reason === "failure") work[1].reject(new Error("missing model"));
        else {
            work[1].finish([[0, 6, 1]]);
            await settle();
            if (reason === "cancelled") cancelLocReload(host, "51,50");
            else renderer.instanceHost.sceneryVars.varbits[6] = 0;
        }
        await settle();
        await frame();
        assert.deepEqual(installed, [["50,50", "door"]]);
        assert.equal(warn.mock.callCount(), Number(reason === "failure"));
        assert.equal(renderer.activeLocReloads.size + renderer.pendingLocReloadBatches.size, 0);
        edit(51, "door");
        edit(50, "door");
        flush();
        work[2].finish();
        work[3].finish();
        await settle();
        await frame();
        assert.deepEqual(installed.slice(1), [["50,50", "door"], ["51,50", reason === "selector" ? "full" : "door"]]);
        assert.equal(renderer.queuedLocReloadBatchByMap.size, 0);
    });
}

test("teardown settles waiting members and a late reply cannot consume the next session", async t => {
    const {host, renderer, work, installed, frame, edit, flush} = residentScene(t);
    edit(50, "loc");
    edit(51, "loc");
    flush();
    work[1].finish();
    await settle();
    edit(51, "door");
    clearMaps(host);
    assert.equal(renderer.pendingLocReloadFlushTimer, undefined);
    assert.equal(renderer.locReloadVersions.size + renderer.pendingLocReloadMaps.size + renderer.pendingLocReloadBatches.size, 0);
    edit(50, "loc");
    flush();
    work[0].finish();
    work[2].finish();
    await settle();
    await frame();
    assert.deepEqual(installed, [["50,50", "loc"]]);
    assert.equal(renderer.activeLocReloads.size, 0);
});

test("only diagnostic batches label mixed door and loc causes separately from full refreshes", t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const host = {};
    const old = globalThis.sceneProbe;
    t.after(() => { globalThis.sceneProbe = old; });
    globalThis.sceneProbe = undefined;
    scheduleLocGeometryUpdate(host,50,50,"door");
    scheduleLocGeometryUpdate(host,50,50,"loc");
    assert.deepEqual(host.pendingLocReloadMaps.get("50,50"),{revision:2,group:"full"});
    globalThis.sceneProbe = {};
    scheduleLocGeometryUpdate(host,51,50,"door");
    scheduleLocGeometryUpdate(host,51,50,"loc");
    scheduleLocGeometryUpdate(host,52,50,"full");
    assert.deepEqual(host.pendingLocReloadMaps.get("51,50"),{revision:2,group:"full",groups:3});
    assert.deepEqual(host.pendingLocReloadMaps.get("52,50"),{revision:1,group:"full",groups:0});
});

test("ordinary installs start the original timer and cannot expire a newer fireplace override", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const {ordinaryBuild} = await import("../web/render/render/streaming2.js");
    const {snapshotMapInput} = await import("../web/render/loader/SdMapLoaderInput.js");
    const key = "3205,3221,0,10,0";
    const override = {x:3205, y:3221, level:0, shape:10, rotation:0, seqId:-1, duration:2400, geometryGroup:"loc"};
    const host = {locAnimationOverrides:new Map([[key,override]]),locAnimTimers:new Map()};
    const live = [override];
    const input = snapshotMapInput({locUpdates:{locAnimationOverrides:live}});
    const build = ordinaryBuild(input,live);
    assert.notEqual(input.locUpdates.locAnimationOverrides[0],override);
    onLocAnimationReady(host,build.locAnimationOverrides.values());
    assert.equal(host.locAnimTimers.size,1);
    t.mock.timers.tick(2400);
    assert.equal(host.locAnimationOverrides.size,0);
    assert.equal(host.pendingLocReloadMaps.get("50,50").group,"loc");
    host.locAnimationOverrides.set(key,{...override});
    onLocAnimationReady(host,build.locAnimationOverrides.values());
    assert.equal(host.locAnimTimers.size,0);
});

function installedTile(t) {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const tile = {x: 3169, y: 3487};
    const entries = [];
    const map = {
        getRenderBaseTileX: () => 3136, getRenderBaseTileY: () => 3456,
        getLocIdsAtLocal: (level, x, y) => level || x !== 33 || y !== 31 ? [] : entries.map(e => e[0]),
        getLocTypeRotsAtLocal: level => level ? [] : entries.map(e => e[1]),
    };
    const host = {addedLocs: new Map(), locOverrides: new Map(), locAnimationOverrides: new Map(),
        locAnimTimers: new Map(), locMapRevisions: new Map(), locRevision: 0,
        mapManager: {getMapForWorldTile: () => map},
        osrsClient: {locTypeLoader: {load: id => ({seqId: -1, name: id === 1540 ? "Door" : "Tree"})}}};
    return {host, tile, entries,
        add: (id, rotation = 0) => onLocAddChange(host, id, tile, 0, 10, rotation),
        del: (rotation = 0) => onLocDel(host, tile, 0, 10, rotation),
        suppressed: (id, rotation = 0, input = getLocUpdates(host)) =>
            isLocSuppressed(locOverridesBySlot(input, 3136, 3456), id, 33, 31, 0, 10, rotation)};
}

test("fire replay reconciles a late exact slot, preserves paving and restores inherited IDs", t => {
    const {host, entries, add, del, suppressed} = installedTile(t);
    entries.push([16010, 74]);
    add(26185);
    assert.equal(suppressed(16010, 1), false);
    entries.push([123, 10], [0, 10], [55, 22]);
    add(26185);
    assert.equal(host.locRevision, 2);
    assert.deepEqual([...host.addedLocs.values()][0].replacedIds, [123, 0]);
    const snapshot = structuredClone(getLocUpdates(host));
    assert.equal(suppressed(55), false);
    assert.equal(suppressed(0), true);
    entries.splice(1, 3, [26185, 10]);
    add(26185);
    assert.equal(host.locRevision, 2);
    host.locOverrides.clear();
    add(26185);
    assert.equal(host.locRevision, 3);
    assert.equal(suppressed(123), true);
    add(5000);
    assert.deepEqual([...host.addedLocs.values()][0].replacedIds, [123, 0, 26185]);
    del();
    assert.equal(suppressed(123), false);
    assert.equal(suppressed(0), false);
    assert.equal(suppressed(26185), false);
    assert.equal(suppressed(5000), true);
    assert.equal(suppressed(123, 0, snapshot), true);
    assert.equal(suppressed(16010, 1), false);
});

test("tree deletion survives the entire stump lifetime before an index refresh", t => {
    const {host, entries, add, del, suppressed} = installedTile(t);
    entries.push([1276, 10], [16010, 74]);
    del();
    add(1342);
    add(1342);
    del();
    assert.equal(suppressed(1276), true);
    assert.equal(suppressed(16010, 1), false);
    assert.equal(host.pendingLocReloadMaps.get("49,54").group, "loc");
    add(1276);
    assert.equal(getLocUpdates(host).extraLocs[0].locId, 1276);
    clearLocUpdates(host, {x:3168, y:3480, level:0});
    assert.equal(suppressed(1276), false);
    assert.equal(host.addedLocs.size, 0);
});

test("a replay of the original door hides only its own cache copy when removed", t => {
    const {host, entries, add, del, suppressed} = installedTile(t);
    entries.push([1540, 10], [16010, 74]);
    add(1540);
    add(1540);
    assert.deepEqual([...host.addedLocs.values()][0].replacedIds, [1540]);
    del();
    assert.equal(suppressed(1540), true);
    assert.equal(suppressed(16010, 1), false);
    assert.equal(host.pendingLocReloadMaps.get("49,54").group, "door");
});

test("two explicit rotations of one ID survive a replacement and reset independently of other zones", t => {
    const {host, entries, add, del, suppressed} = installedTile(t);
    entries.push([123, 10], [123, 74]);
    del();
    del(1);
    add(26185);
    del();
    assert.equal(suppressed(123), true);
    assert.equal(suppressed(123, 1), true);
    assert.equal(suppressed(123, 2), false);
    clearLocUpdates(host, {x: 3168, y: 3480, level: 1});
    assert.equal(suppressed(123, 1), true);
    clearLocUpdates(host, {x: 3168, y: 3480, level: 0});
    assert.equal(suppressed(123), false);
    assert.equal(suppressed(123, 1), false);
});

test("moving a transformed gate across X=3264 and mixing edits preserves both group decisions", t => {
    const {host} = installedTile(t);
    const gate = {transforms: [44050], transform: () => ({name: "Gate", seqId: -1})};
    host.osrsClient.varManager = {};
    host.osrsClient.locTypeLoader.load = id => id === 44598 ? gate : {name: "Fire", seqId: 478};
    const west = {x: 3263, y: 3225}, east = {x: 3264, y: 3225};
    onLocAddChange(host, 44598, west, 0, 0, 0);
    onLocDel(host, west, 0, 0, 0);
    onLocAddChange(host, 44598, east, 0, 0, 1);
    assert.deepEqual([...host.pendingLocReloadMaps.values()].map(r => r.group), ["door", "door"]);
    onLocAddChange(host, 26185, west, 0, 10, 0);
    assert.equal(host.pendingLocReloadMaps.get("50,50").group, "full");
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    onLocDel(host, west, 0, 10, 0);
    onLocAddChange(host, 44598, west, 0, 0, 0);
    assert.equal(host.pendingLocReloadMaps.get("50,50").group, "full");
});

test("removing a forced animation clears its timer without losing the underlying delete", t => {
    const {host, tile, entries, add, del, suppressed} = installedTile(t);
    entries.push([1276, 10]);
    del();
    add(1342);
    onLocAnim(host, tile, 0, 10, 0, 497);
    onLocAnimationReady(host, host.locAnimationOverrides.values());
    assert.equal(host.locAnimTimers.size, 1);
    del();
    assert.equal(host.locAnimTimers.size, 0);
    assert.equal(host.locAnimationOverrides.size, 0);
    const revision = host.locRevision;
    t.mock.timers.tick(10000);
    assert.equal(host.locRevision, revision);
    assert.equal(suppressed(1276), true);
});

test("native rotation-one fire displaces matching paving only until removal", t => {
    const {entries, add, del, suppressed} = installedTile(t);
    entries.push([16010, 74], [123, 10]);
    add(26185, 1);
    entries[0] = [26185, 74];
    add(26185, 1);
    assert.equal(suppressed(16010, 1), true);
    assert.equal(suppressed(123), false);
    del(1);
    assert.equal(suppressed(16010, 1), false);
    assert.equal(suppressed(123), false);
});

test("two gate leaves and adjacent lighting share group selection with selector changes", async t => {
    const {WebGLOsrsRenderer} = await import("../web/render/WebGLOsrsRenderer.js");
    const {host} = installedTile(t);
    host.osrsClient.manifest = {source: "cache"};
    host.mapManager.gridMapIdSet = new Set(["50,50", "51,50"]);
    host.mapManager.terrain = new Map([["50,50", {}], ["51,50", {}]]);
    host.beginLocReloadBatch = batch => batch.forEach((_, key) => clearLocGroup(host, key));
    const west = {x:3263, y:3225}, east = {x:3264, y:3225};
    const groups = () => [...host.pendingLocReloadMaps.values()].map(r => r.group);
    onLocAddChange(host, 1540, west, 0, 0, 0);
    assert.deepEqual(groups(), ["door", "loc"]);
    onLocAddChange(host, 1540, east, 0, 0, 2);
    assert.deepEqual(groups(), ["full", "full"]);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    onLocDel(host, west, 0, 0, 0);
    onLocDel(host, east, 0, 0, 2);
    onLocAddChange(host, 1540, west, 0, 0, 1);
    onLocAddChange(host, 1540, east, 0, 0, 3);
    assert.deepEqual(groups(), ["full", "full"]);
    assert.deepEqual(getLocUpdates(host).extraLocs.map(loc => loc.rotation), [1,3]);
    t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
    WebGLOsrsRenderer.prototype.reloadMultiLocSquare.call(host, 51, 50, "loc");
    assert.deepEqual([...host.pendingLocReloadMaps.keys()], ["51,50"]);
    assert.deepEqual(groups(), ["loc"]);
    assert.equal(host.locRevision, 6);
});

test("a newer version before the timer flush retries inside the original batch", async t => {
    const {renderer, work, installed, frame, edit, flush} = residentScene(t);
    edit(50, "door");
    edit(51, "door");
    flush();
    edit(50, "loc");
    work[1].finish();
    work[0].finish();
    await settle();
    assert.equal(renderer.activeLocReloads.get("50,50").batchId, 1);
    assert.equal(work[2].input.doorOnly || work[2].input.locOnly, false);
    flush();
    await frame();
    assert.deepEqual(installed, []);
    work[2].finish();
    await settle();
    await frame();
    assert.deepEqual(installed, [["50,50", "full"], ["51,50", "door"]]);
    assert.equal(work.length, 3);
});

test("an explicit whole load and an edit on the same revision install only once", async t => {
    const {host, manager, renderer, work, installed, frame, edit, flush} = residentScene(t);
    const {queueLoadMap} = await import("../web/render/render/streaming2.js");
    edit(50, "loc");
    flush();
    const ordinary = queueLoadMap(host, "50,50", {current: () => true, signal: manager.signal,
        scene: {square: [50, 50], locRevision: 1, pendingBuild: true}});
    assert.ok(work[0].input.locOnly && !work[1].input.locOnly && !work[1].input.doorOnly);
    work[0].finish();
    work[1].finish();
    await settle();
    await frame();
    assert.ok(await ordinary);
    assert.deepEqual(installed, [["50,50", "full"]]);
    assert.equal(renderer.activeLocReloads.size, 0);
});

for (const mismatch of ["group", "missing source", "missing resident"]) {
    test("a partial with " + mismatch + " requests one whole product", async t => {
        const {host, manager, renderer, work, installed, frame, edit, flush} = residentScene(t);
        edit(50, "door");
        flush();
        work[0].finish();
        await settle();
        if (mismatch === "group") renderer.pendingLocUpdates.add("50,50");
        else if (mismatch === "missing source") manager.recentSquares.delete("50,50");
        else {
            manager.terrain.delete("50,50");
            manager.terrainBytes -= 10;
        }
        await frame();
        assert.deepEqual(installed, []);
        assert.equal(work.length, 2);
        assert.ok(!work[1].input.locOnly && !work[1].input.doorOnly);
        Object.assign(host.uploadHost, {createBuffer: () => ({}), createIndexBuffer: () => ({}),
            gl: {createTexture: () => ({}), bindTexture() {}, texParameteri() {}, texImage3D() {}, activeTexture() {}}});
        work[1].resolve({resident: {compact: true, square: [50, 50]}, animatedLocations: [],
            heightMapTextureData: new Int16Array(1)});
        await settle();
        await frame();
        assert.equal(work.length, 2);
        assert.equal(renderer.activeLocReloads.size + renderer.pendingLocUpdates.size, 0);
        assert.ok(manager.isTargetMapReady("50,50"));
        if (mismatch === "missing resident") assert.ok(manager.terrain.get("50,50") instanceof WebGLMapSquare);
        else assert.deepEqual(installed, [["50,50", "full"]]);
    });
}

test("a missing compact source forces reconstruction without a narrow request", async t => {
    const {manager, work, edit, flush, installed, frame} = residentScene(t);
    manager.recentSquares.delete("50,50");
    edit(50, "door");
    flush();
    assert.ok(!work[0].input.doorOnly && !work[0].input.locOnly);
    work[0].finish();
    await settle();
    await frame();
    assert.deepEqual(installed, [["50,50", "full"]]);
    assert.equal(manager.recentSquares.get("50,50").locRevision, 1);
});

test("eviction during upload invalidates the old group and preserves a successor's token", async t => {
    const {host, manager, renderer, work, edit, flush, installed, frame} = residentScene(t);
    const gate = Promise.withResolvers();
    host.uploadMaterials = () => gate.promise;
    edit(50, "loc");
    flush();
    work[0].finish();
    await settle();
    manager.removeSquare("50,50", "grid");
    const job = {controller: new AbortController()};
    manager.loadingMapIds.set("50,50", job);
    edit(50, "door");
    flush();
    gate.resolve();
    await settle();
    await frame();
    assert.equal(work.length, 1);
    assert.equal(manager.loadingMapIds.get("50,50"), job);
    assert.equal(renderer.pendingLocReloadBatches.size + renderer.activeLocReloads.size, 0);
    assert.deepEqual(installed, []);
});
