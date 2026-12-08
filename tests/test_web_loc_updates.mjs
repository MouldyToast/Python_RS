import assert from "node:assert/strict";
import { test } from "node:test";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { handleInboundWorld } from "../web/network/serverConnection/handlers/inboundWorld.js";
import { clearLocUpdates, getLocUpdates, onLocAddChange } from "../web/render/render/locs.js";
import { LocAnimated } from "../web/render/loc/LocAnimated.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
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
    assert.deepEqual(decode("loc_add_change_v2", [111,129,130,69,110,116,101,114,0,138,97,37,43], zone), {
        type: "loc_add_change", payload: {tile, level: 2, shape: 10, rotation: 3, locId: 24970, opFlags: 17, ops: [[2, "Enter"]]},
    });
    assert.deepEqual(decode("loc_add_change_v3", [217,91,255,127,80,105,99,107,0,238,1,0,63], zone), {
        type: "loc_add_change", payload: {tile, level: 2, shape: 22, rotation: 1, locId: 65599, opFlags: 18, ops: [[1, "Pick"]]},
    });
    assert.deepEqual(decode("loc_del", [43,219], zone), {type: "loc_del", payload: {tile, level: 2, shape: 10, rotation: 3}});
    assert.deepEqual(decode("loc_anim", [219,171,113,1], zone),
        {type: "loc_anim", payload: {tile, level: 2, shape: 10, rotation: 3, animId: 497}});
    assert.equal(decode("loc_anim", [219,171,127,255], zone).payload.animId, -1);
});

test("replayed add preserves the cache replacement, and a delete restores the other cache loc", async () => {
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
    await Promise.resolve();
    assert.equal(rebuilds, 1);

    handleInboundWorld(client, "loc_del", add);
    assert.equal(suppresses(999, 3), false);
    assert.equal(suppresses(0, 3), true);
    handleInboundWorld(client, "zone_full", zone);
    assert.equal(suppresses(0, 3), false);
    await Promise.resolve();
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

test("door and tree packets queue geometry only for their own squares", async () => {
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
    await Promise.resolve();
    batches.length = 0;
    onLocDel(host, door, 0, 0, 0);
    onLocAddChange(host, 1, door, 0, 0, 1);
    onLocDel(host, tree, 0, 10, 0);
    onLocAddChange(host, 3, tree, 0, 10, 0);
    await Promise.resolve();
    assert.equal(batches.length, 1);
    assert.deepEqual([...batches[0]].map(([id, request]) => [id, request.group]),
        [["50,50", "door"], ["51,50", "loc"]]);
});

test("a loc refresh keeps the square, terrain, and advancing animation buffers", () => {
    const released = [];
    const host = {createBuffer: () => ({}), releaseBuffer: buffer => released.push(buffer),
        gl: {deleteBuffer: () => assert.fail("resident animation index buffer was discarded")}};
    const group = {buffer: {}, indexBuffer: {}, bytes: 64};
    const track = {key: "fire", group, frames: [], started: 100, timeline: animationTrack([60, 80], 0, null, []),
        locsAnimated: [{level: 0, seqId: 478}], opaqueStart: 0, opaqueCount: 9};
    const terrain = {};
    const oldDoor = {};
    const oldLoc = {};
    const square = Object.assign(Object.create(WebGLMapSquare.prototype), {host, terrainBuffer: terrain,
        doors: {buffer: oldDoor, bytes: 36}, buffer: oldLoc, tileBytes: 0, locBytes: 36,
        sceneryAnimations: [track], sceneryBuffers: [group], sceneryStarts: new Map([["fire", 100]])});
    LocAnimated.update(track, 110);
    assert.equal(track.frame, 0);
    square.refreshDoorGeometry({doors: {geometry: new Float32Array(9)}});
    assert.equal(square.sceneryAnimations[0], track);
    assert.deepEqual(released, [oldDoor]);
    square.refreshLocGeometry({geometry: new Float32Array(18), terrainEnd: 0, opaqueEnd: 18,
        translucentLocations: []}, [{...track, opaqueStart: 9}]);
    const refreshed = square.sceneryAnimations[0];
    assert.equal(refreshed.group, group);
    assert.equal(refreshed.started, 100);
    assert.equal(square.terrainBuffer, terrain);
    assert.deepEqual(released, [oldDoor, oldLoc]);
    assert.deepEqual(square.opaqueRanges, [[0, 9]]);
    LocAnimated.update(refreshed, 170);
    assert.equal(refreshed.frame, 1);
});

test("only the latest locally queued geometry update can publish", async () => {
    const square = {};
    const untouched = {};
    let revision = 1;
    let finishRead;
    let pendingReads = 0;
    const source = {square: [50, 50], locRevision: 0};
    const manager = new MapManager(source, {signal: new AbortController().signal,
        getLocRevision: () => revision, onDraw: () => {},
        readSquare: (x, y, required, signal, resident) => {
            assert.deepEqual([x, y, required, resident], [50, 50, true, source]);
            if (++pendingReads === 1) return new Promise(resolve => {finishRead = resolve;});
            return {...source, locRevision: revision};
        }});
    manager.terrain.set("50,50", square);
    manager.terrain.set("51,50", untouched);
    const installs = [];
    const install = (id, changed, current, signal, mesh, group) => installs.push([changed.locRevision, mesh, group]);
    const first = manager.reloadLocGeometry("50,50", {revision, group: "door"}, () => revision, install);
    revision++;
    await manager.reloadLocGeometry("50,50", {revision, group: "loc"}, () => revision, install);
    finishRead({...source, locRevision: 1});
    await first;
    assert.deepEqual(installs, [[2, square, "full"]]);
    assert.equal(manager.terrain.get("51,50"), untouched);
    assert.equal(manager.squares.get("50,50").locRevision, 2);
});
