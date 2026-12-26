import assert from "node:assert/strict";
import { test } from "node:test";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { handleInboundWorld } from "../web/network/serverConnection/handlers/inboundWorld.js";
import { clearLocUpdates, getLocUpdates, onLocAddChange } from "../web/render/render/locs.js";
import { LocAnimated } from "../web/render/loc/LocAnimated.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { LOC_RELOAD_FLUSH_DELAY_MS } from "../web/render/render/constants.js";
import { beginLocReloadBatch } from "../web/render/render/map.js";
import { applyWorldEntityLoc } from "../web/render/render/worldEntity.js";
import { MapManager } from "../web/game/MapManager.js";
import { animationTrack } from "../web/scene_actor.js";
import { scheduleLocReload, getLocAnimationDurationMs, onLocAnim, onLocAnimationReady, onLocDel } from "../web/render/render/locs2.js";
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
        locRevision: 0, refreshLocGeometry: () => rebuilds++};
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
        osrsClient: {locTypeLoader: {load: id => types.get(id)}}, refreshLocGeometry: batch => batches.push(batch)};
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

test("only the latest locally queued geometry update can publish", async () => {
    const square = {};
    const untouched = {};
    let revision = 1;
    let finishRead;
    const source = {square: [50, 50], locRevision: 0};
    const manager = new MapManager(source, {signal: new AbortController().signal,
        getLocRevision: () => revision, onDraw: () => {}});
    manager.terrain.set("50,50", square);
    manager.terrain.set("51,50", untouched);
    const installs = [];
    const install = async (id, resident, current, signal, mesh, group, locRevision) => {
        assert.equal(resident, source);
        if (locRevision === 1) await new Promise(resolve => {finishRead = resolve;});
        if (current()) {
            installs.push([locRevision, mesh, group]);
            return {...resident, locRevision};
        }
    };
    const first = manager.reloadLocGeometry("50,50", {revision, group: "door"}, () => revision, install);
    revision++;
    await manager.reloadLocGeometry("50,50", {revision, group: "loc"}, () => revision, install);
    finishRead();
    await first;
    assert.deepEqual(installs, [[2, square, "full"]]);
    assert.equal(manager.terrain.get("51,50"), untouched);
    assert.equal(manager.squares.get("50,50").locRevision, 2);
});

test("loc batch installs together after every square is ready", async () => {
    const slow = Promise.withResolvers();
    const fastReady = Promise.withResolvers();
    const nextFrame = Promise.withResolvers();
    const frameRequested = Promise.withResolvers();
    const installs = [];
    const pending = beginLocReloadBatch(new Map([["51,50", "door"], ["50,50", "door"]]),
        async (key, group, beforeApply) => {
            if (key === "50,50") await slow.promise;
            const apply = beforeApply();
            if (key === "51,50") fastReady.resolve();
            await apply;
            installs.push([key, group]);
        }, () => {
            frameRequested.resolve();
            return nextFrame.promise;
        });
    await fastReady.promise;
    assert.deepEqual(installs, []);
    slow.resolve();
    await frameRequested.promise;
    assert.deepEqual(installs, []);
    nextFrame.resolve();
    await pending;
    assert.deepEqual(installs, [["50,50", "door"], ["51,50", "door"]]);
});

test("a gate cannot publish one prepared half on failure or a superseded selector", async () => {
    for (const reason of ["failure", "cancelled", "selector"]) {
        const installed = [];
        let current = true;
        const result = beginLocReloadBatch(new Map([["50,50","door"],["51,50","door"]]),
            async (key, group, ready) => {
                if (key === "51,50") {
                    if (reason === "failure") throw new Error("missing model");
                    if (reason === "cancelled") return false;
                }
                if (await ready(() => key === "50,50" || current)) installed.push(key);
            }, () => { current = false; });
        if (reason === "failure") await assert.rejects(result,/missing model/);
        else await result;
        assert.deepEqual(installed,[]);
    }
});

test("only diagnostic batches label mixed door and loc causes separately from full refreshes", t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const host = {};
    const old = globalThis.sceneProbe;
    t.after(() => { globalThis.sceneProbe = old; });
    globalThis.sceneProbe = undefined;
    scheduleLocReload(host,3200,3200,"door");
    scheduleLocReload(host,3200,3200,"loc");
    assert.deepEqual(host.pendingLocReloadMaps.get("50,50"),{revision:2,group:"full"});
    globalThis.sceneProbe = {};
    scheduleLocReload(host,3264,3200,"door");
    scheduleLocReload(host,3264,3200,"loc");
    scheduleLocReload(host,3328,3200,"full");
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
