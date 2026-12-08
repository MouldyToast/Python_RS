import assert from "node:assert/strict";
import { test } from "node:test";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { handleInboundWorld } from "../web/network/serverConnection/handlers/inboundWorld.js";
import { clearLocUpdates, getLocUpdates, onLocAddChange } from "../web/render/render/locs.js";
import { onLocDel } from "../web/render/render/locs2.js";
import { isLocSuppressed, locOverridesBySlot } from "../web/rs/scene/LocOverride.js";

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
});

test("replayed add preserves the cache replacement, and a delete restores the other cache loc", async () => {
    let rebuilds = 0;
    const host = {addedLocs: new Map(), locOverrides: new Map(), locMapRevisions: new Map(),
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
