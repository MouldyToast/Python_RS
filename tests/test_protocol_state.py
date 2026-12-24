"""Revision 243 synthetic vectors from RsProt e780c51 and rsprox ff7f31d0."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from api.player_output.output import _flush_varps, _send_inv, _send_inv_partial, _send_inv_stop
from engine.game.inv import Inv, inv_send, inv_send_stop
from engine.game.varbits import PlayerVarps


class StatePackets(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.packets = []

        def capture(packet, payload, context):
            self.packets.append((packet, payload.hex()))
            return payload

        self.session = SimpleNamespace(packet_writer=SimpleNamespace(send_raw=capture),
                                       writer=Mock(), varps=PlayerVarps(SimpleNamespace(defs={})))

    def test_varps_first_write_order_final_value_and_forced_zero(self):
        pv = self.session.varps
        for key, value in [(0x1234, 1), (2, 127), (0x1234, -128), (3, 128),
                           (4, -129), (5, 0x80000000), (6, 0xffffffff), (2, 127)]:
            pv.set_varp(key, value)
        pv.resync_varp(7)
        _flush_varps(self.session)
        self.assertEqual(self.packets, [
            ((83, 3), "00b412"), ((83, 3), "ff8200"),
            ((90, 6), "000080000083"), ((90, 6), "ffff7fff0084"),
            ((90, 6), "008000000085"), ((83, 3), "7f8600"), ((83, 3), "808700"),
        ])
        self.assertEqual(pv.flush_changed(), [])
        pv.set_varp(2, 0)
        pv.reset()
        self.assertEqual(pv.flush_changed(), [])

    def test_full_partial_and_stop(self):
        _send_inv(self.session, 93, [None, (0x1234, 254), (127, 255), (0, 0xffffffff)])
        inv = [None] * 129
        inv[128] = (0x1234, 255)
        inv[0] = (0, 254)
        _send_inv_partial(self.session, 93, inv, [128, 127, 0, 127], other=True)
        _send_inv_stop(self.session, 0x1234)
        self.assertEqual(self.packets, [
            ((17, -2), "fffffad1005d0004" "008000" "02b512" "01000000ff0000" "01ffffffff8100"),
            ((24, -2), "fffeee32005d" "80801235ff000000ff" "7f0000" "000001fe" "7f0000"),
            ((67, 2), "3412"),
        ])

    def test_stop_forces_full_snapshot(self):
        inv = Inv(93, 3)
        inv[2] = (995, 5)
        inv_send(self.session, inv)
        inv[2] = None
        inv[0] = (995, 1)
        inv_send(self.session, inv)
        inv_send_stop(self.session, inv)
        inv[1] = (1, 1)
        inv_send(self.session, inv)
        self.assertEqual([packet[0] for packet, _ in self.packets], [17, 24, 67, 17])
        self.assertEqual(self.packets[1][1], "fffffad1005d0003e401020000")
        self.assertFalse(inv.modified)

    async def test_browser_transmit_lifecycle(self):
        import json
        from pathlib import Path
        import subprocess
        from unittest.mock import AsyncMock
        from net.browser_server import relay_ticks
        from net.protocol_defs_r243 import ServerProt

        _send_inv(self.session, 93, [(995, 255), None])
        _send_inv_partial(self.session, 93, [None, (42, 1)], [0, 1])
        _send_inv_stop(self.session, 93)
        _send_inv_stop(self.session, 0x8123)
        _send_inv(self.session, 93, [(1, 2), None])
        from engine.game.varbits import VarbitStore
        from tests.fixtures import DUMPS

        store = VarbitStore()
        store.load_names(DUMPS)
        self.session.varps = PlayerVarps(store)
        self.session.varps.set_varp(5753, 0x123456789abcdef0)
        _flush_varps(self.session)
        self.assertEqual(self.packets[-1], ((111, 10), "56781234def09abc7916"))
        self.session.varps.set_varp(5753, -1)
        _flush_varps(self.session)
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *((packet[0], bytes.fromhex(data)) for packet, data in self.packets),
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        packets = json.loads(socket.send.await_args.args[0])["serverPackets"]
        script = """
import assert from "node:assert/strict";
import {OsrsClient} from "./web/game/OsrsClient.js";
import {decodeServerPacket} from "./web/network/packet/ServerBinaryDecoder.js";
import {handleInboundUi} from "./web/network/serverConnection/handlers/inboundUi.js";
import {VarManager} from "./web/rs/config/vartype/VarManager.js";
import {registerLongOps} from "./web/rs/cs2/handlers/LongOps.js";
const client = Object.assign(new OsrsClient(), {
    widgetInventories: new Map(), widgetInventorySizes: new Map(),
    pendingInventoryMovePredictions: [], widgetTransmitProcessor: {changedInventories: new Set()},
    clientState: {clearItemSelection() { this.selectedItem = undefined; }},
    enqueueWidgetWork: fn => fn(),
});
const packets = JSON.parse(process.argv[1]);
async function next() {
    const {type, bytes} = packets.shift();
    const decoded = decodeServerPacket(type, Buffer.from(bytes, "base64"));
    await handleInboundUi(client, decoded.type, decoded.payload);
}
await next();
assert.equal(client.widgetInventories.get(93)[0].count, 255);
await next();
const slots = client.widgetInventories.get(93);
assert.equal(slots[1].itemId, 42);
client.clientState.selectedItem = {itemId:42, slot:1};
client.pendingInventoryMovePredictions.push("stale");
client.widgetTransmitProcessor.changedInventories.clear();
await next();
assert.equal(client.widgetInventories.get(93), slots);
assert.equal(client.confirmedBackpack, slots);
assert.deepEqual(slots.map(s => [s.itemId, s.count]), [[-1,0],[-1,0]]);
assert.equal(client.widgetInventorySizes.get(93), 2);
assert.equal(client.clientState.selectedItem, undefined);
assert.equal(client.pendingInventoryMovePredictions.length, 0);
await next();
assert.deepEqual([...client.widgetTransmitProcessor.changedInventories], [93,0x123]);
assert.equal(client.widgetInventories.has(0x8123), false);
await next();
assert.equal(client.widgetInventories.get(93)[0].itemId, 1);
const vars = new VarManager();
const changes = [];
vars.onVarpChange = id => changes.push(id);
let price;
client.cs2Vm = {varManager: vars};
const ctx = {varManager: vars, pushLong: value => price = value, popLong: () => price};
const ops = new Map();
registerLongOps(ops);
await client.applyServerPacket(packets.shift());
ops.get(64)(ctx, 5753);
assert.equal(price, 0x123456789abcdef0n);
await client.applyServerPacket(packets.shift());
assert.equal(vars.varpLongs.get(5753), -1n);
assert.deepEqual(changes, [5753, 5753]);
ops.get(65)(ctx, 5753);
assert.equal(vars.varpLongs.get(5753), price);
vars.resetVarps();
assert.equal(vars.varpLongs.size, 0);
assert.throws(() => decodeServerPacket("varp_long", new Uint8Array(9)), RangeError);
assert.throws(() => decodeServerPacket("update_inv_stoptransmit", new Uint8Array(1)), RangeError);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_camera_controls_and_shake_order(self):
        from content.skills.sailing import sailing_spyglass as camera
        camera._cam_moveto_v3(self.session, 0x1234, 0x2385, 0x4567, 1, 2, True)
        camera._cam_lookat_v3(self.session, 0x1234, 0x2385, 0x4567, 1, 2, True)
        camera._cam_shake_reset(self.session)
        camera._cam_reset(self.session)
        camera._cam_unlock(self.session, True)
        self.assertEqual(self.packets, [
            ((133, 9), "fffe81341267452305"), ((128, 9), "238512344567028181"),
            *[((94, 4), f"0{axis}000000") for axis in range(5)],
            ((18, 0), ""), ((134, 1), "ff"),
        ])

    def test_zone_order_and_area_sound(self):
        from engine.game import loc_world as world
        s = self.session
        s.build_center_x = s.build_center_z = 3200
        world._send_zone_reset_to(s, 3211, 3221, 2)
        world._send_loc_add_to(s, 70000, 3211, 3221, 2, 10, 1)
        world._send_loc_anim_to(s, 3211, 3221, 2, 10, 1, 0x1234)
        world._send_loc_del_to(s, 3211, 3221, 2, 10, 1)
        world._send_sound_area_to(s, 0x1234, 3211, 3221, 2, 10, 0, 7, 5)
        self.assertEqual(self.packets, [
            ((112, 3), "c0b8fe"),
            ((42, 3), "82b840"), ((43, -2), "a94b00e1011170"),
            ((42, 3), "82b840"), ((26, 4), "cba9b412"),
            ((42, 3), "82b840"), ((15, 2), "29cb"),
            ((40, -2), "c0c8020f12b48581763507"),
        ])

    def test_entity_zone_groups_and_widths(self):
        from unittest.mock import patch
        from api.sailing import boat_scene
        from content.skills.sailing.sailing_defs import RAFT_TYPE
        self.session.sailing_boat_type = RAFT_TYPE
        region = SimpleNamespace(base_x=5000, base_z=6000)
        tile = (3843, 6460)
        with patch.object(boat_scene, "send_we_zone_block") as send:
            boat_scene.sail_block(self.session, region, [
                ("add", tile, 65535, 31), ("anim", tile, 0x1234),
                ("mapanim", tile, 0x5678), ("add", tile, 65536, 31),
            ])
        send.assert_called_once()
        self.assertEqual([(packet, data.hex()) for packet, data, _ in send.call_args.args[1]], [
            ((42, 3), "818080"), ((4, -2), "6180ffff3428"),
            ((26, 4), "cca8b412"), ((118, 6), "00f856cc0000"), ((43, -2), "a84c00e1010000"),
        ])

    def test_ground_object_count_and_coordinates(self):
        from engine.game.ground_obj import GroundObj
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
        obj = GroundObj(0x1234, 0x11223344, 4, 5, level=2)
        self.session.username = "observer"
        for kind in ("obj_add", "obj_del"):
            PlayerZoneUpdateProcessor._send_obj(self.session, obj, kind, 1)
        self.assertEqual(self.packets, [
            ((37, 17), "8000ffff00011122334420010005801234"),
            ((72, 10), "34120500012022114433"),
        ])
