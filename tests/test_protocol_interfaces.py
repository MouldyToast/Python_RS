"""Synthetic 243 fixtures from RsProt e780c51 IfOpenSub/IfSetEventsV2 encoders."""
from pathlib import Path
import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.player_output import ui_api
from api.player_output.interfaces import IfEvent, InterfaceState
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from engine.events.event_bus import EventBus
from net import client_encoders, interface_codecs, interface_output
from content.interfaces import welcome_screen
from content.skills.sailing.sailing_cargo_hold import INV_CARGOHOLD, _on_main_withdraw
from engine.game.inv import INV_INVENTORY, Inv
from engine.process.player_login_process import send_login_packets
from net.browser_server import relay_input, relay_ticks
from net.browser_widget_actions import BrowserWidgetActions
from net.protocol_defs_r243 import ClientProt, ServerProt

OPEN = bytes.fromhex("12 ab 23 45 01 89 7f")
MASK = 0x89ABCDEF12345678
FLAGS = bytes.fromhex("56 78 12 34 01 03 89 01 45 23 56 04 ef cd ab 89")
MUSIC = bytes.fromhex("00 00 00 00 00 80 0b 00 ef 00 ff 0f 1f 00 00 00")


class InterfacePackets(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.packets = []

        def record(packet, payload, context):
            self.packets.append((packet, payload))
            return b""

        self.session = SimpleNamespace(ui=InterfaceState(), writer=Mock(),
                                       packet_writer=SimpleNamespace(send_raw=record, byte_offset=0))

    def test_payload_helpers(self):
        self.assertEqual(interface_codecs.open_sub(0x12ab, 0x2345, 0x189, 1), OPEN)
        self.assertEqual(interface_codecs.set_events(0x2345, 0x189, 0x183, 0x456, MASK), FLAGS)
        self.assertEqual(interface_codecs.set_events(0xffff, -1, -1, -1, -1),
                         bytes.fromhex("ffffffff ff7f ffffffff ffff ffffffff"))

    async def test_sailing_widgets_follow_mount_event_ranges_and_native_pause_packet(self):
        ui = BrowserWidgetActions()
        bus = EventBus()
        cargo = (943 << 16) | 10
        boat = (934 << 16) | 5
        bus.subscribe("if_button", cargo, Mock())
        native = SimpleNamespace(if_buttonx=AsyncMock(), resume_pause_button=AsyncMock())
        ui.record("if_open_sub", interface_codecs.open_sub(943, 161, 18, 0))
        ui.record("if_set_events_v2", interface_codecs.set_events(943, 10, 0, 239, IfEvent.Op3))

        async def click(*messages):
            async def stream():
                for message in messages:
                    yield json.dumps(message)
            await relay_input(stream(), native, self.session, SimpleNamespace(bus=bus), ui)

        action = {"type": "widget_action", "uid": cargo, "op": 3, "slot": 239, "itemId": 995}
        await click(action, {**action, "slot": 240}, {**action, "op": 2})
        native.if_buttonx.assert_awaited_once_with(cargo, 3, 239, 995)
        ui.record("if_open_sub", interface_codecs.open_sub(934, 161, 18, 0))
        ui.record("if_set_events_v2", interface_codecs.set_events(934, 5, 1, 5, IfEvent.PauseButton))
        with patch.dict(PAUSEBUTTON_HANDLERS, {934: Mock()}):
            await click(action, {"type": "resume_pause_button", "uid": boat, "slot": 4})
            ui.record("if_close_sub", interface_output.close_sub(161, 18)[1])
            await click({"type": "resume_pause_button", "uid": boat, "slot": 4})
        native.if_buttonx.assert_awaited_once()
        native.resume_pause_button.assert_awaited_once_with(boat, 4)
        self.assertEqual(client_encoders.resume_pause_button(boat, 4),
                         (ClientProt.RESUME_PAUSEBUTTON, bytes.fromhex("0500a6038400")))
        self.assertEqual(interface_codecs.decode_pause_button(bytes.fromhex("0500a6038400")), (934, 5, 4))

    def test_cargo_withdraw_uses_the_clicked_slot_and_updates_the_other_inventory(self):
        cargo = Inv(INV_CARGOHOLD, 240)
        cargo[0], cargo[1] = (995, 8), (995, 17)
        cargo.clear_modified()
        backpack = Inv(INV_INVENTORY, 28, stack="always")
        self.session.invs = {INV_CARGOHOLD: cargo, INV_INVENTORY: backpack}
        self.session.inv_transmitted = {INV_CARGOHOLD}
        self.session.varps = SimpleNamespace(get_varbit=lambda _: 0)
        self.session.username = "rider"
        _on_main_withdraw(self.session, SimpleNamespace(), op=3, sub=1)
        self.assertEqual(cargo[0], (995, 8))
        self.assertEqual(cargo[1], (995, 12))
        self.assertEqual(backpack[0], (995, 5))
        packet, payload = self.packets[0]
        self.assertEqual(packet[0], ServerProt.UPDATE_INV_PARTIAL[0])
        self.assertLess(int.from_bytes(payload[:4], "big", signed=True), -70000)
        self.assertEqual(int.from_bytes(payload[4:6], "big"), INV_CARGOHOLD)

    async def test_immediate_send_and_browser(self):
        target = (0x2345, 0x189)
        ui_api.if_open_overlay(self.session, 0x12ab, target)
        ui_api.if_set_events(self.session, target, 0x183, 0x456, MASK)
        ui_api.if_close_sub(self.session, target)
        self.assertEqual(self.packets[:2], [((1, 7), OPEN), ((46, 16), FLAGS)])
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *((packet[0], data) for packet, data in self.packets),
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        packets = json.loads(socket.send.await_args.args[0])["serverPackets"]
        script = """
import assert from "node:assert/strict";
import {decodeServerPacket} from "./web/network/packet/ServerBinaryDecoder.js";
const decoded = JSON.parse(process.argv[1]).map(({type, bytes}) =>
    decodeServerPacket(type, Buffer.from(bytes, "base64")).payload);
assert.deepEqual(decoded, [
    {action:"open_sub", groupId:0x12ab, targetUid:0x23450189, mode:1},
    {action:"set_flags_range", uid:0x23450189, fromSlot:0x183, toSlot:0x456,
     flags:0x12345678, opMask:0x89abcdef | 0},
    {action:"close_sub", targetUid:0x23450189}
]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    @patch("api.config.refs.build_component_events", return_value={(0x2345, 0x189): (0x183, 0x456, MASK)})
    def test_login_then_welcome_restore(self, grants):
        session = self.session
        session.varps = Mock(varps={}, dirty=set())
        session.varps.flush_changed.return_value = []
        session._gameframe = SimpleNamespace(toplevel_id=0x2345, overlays=[(0x12ab, 0x189, "test")])

        class MountsSent(Exception):
            pass

        def stop_after_mounts(event, **kwargs):
            if event == "player_login":
                raise MountsSent

        with self.assertRaises(MountsSent):
            send_login_packets(session, SimpleNamespace(publish_unbound=stop_after_mounts))
        self.assertEqual(self.packets[-3:], [((1, 7), OPEN), ((46, 16), MUSIC), ((46, 16), FLAGS)])
        self.assertEqual(session.ui.overlays, {0x23450189: 0x12ab})
        session.ui.open_modal(0x1234, 0x2345, 0x190)
        session.ui.set_events(0x2345, 0x189, 0x183, 0x183, MASK)
        session.ui.set_top_level(welcome_screen.ROOT)
        session.browser_welcome_root = 0x2345
        self.packets.clear()
        self.assertTrue(welcome_screen.play(session, welcome_screen.PLAY, 1, -1))
        self.assertEqual(session.ui.top_level, 0x2345)
        self.assertEqual(session.ui.modals, {0x23450190: 0x1234})
        self.assertEqual(self.packets[0][0], ServerProt.IF_OPENTOP)
        self.assertEqual(self.packets[1:], [
            ((1, 7), OPEN), ((1, 7), bytes.fromhex("12 34 23 45 01 90 80")),
            ((46, 16), FLAGS), ((46, 16), FLAGS[:10] + b"\x83\x01" + FLAGS[12:]),
        ])
        self.assertFalse(welcome_screen.play(session, welcome_screen.PLAY, 1, -1))

    def test_modal_tracking_and_close_order(self):
        session = self.session
        bus = Mock()
        ui_api.if_open_main_side_pair(session, 0x1234, 0x5678)
        self.assertEqual(session.open_modal_ifaces, [0x1234, 0x5678])
        self.assertEqual(self.packets[0][0], ServerProt.RUNCLIENTSCRIPT)
        self.assertEqual(self.packets[1:], [
            ((1, 7), bytes.fromhex("12 34 00 a1 00 10 80")),
            ((1, 7), bytes.fromhex("56 78 00 a1 00 4a 80")),
        ])
        ui_api.if_close_modals(session, bus)
        self.assertEqual(session.open_modal_ifaces, [])
        self.assertEqual([call.args for call in bus.publish.call_args_list],
                         [("if_close", 0x1234), ("if_close", 0x5678)])
        self.assertEqual(self.packets[-2:], [
            (ServerProt.IF_CLOSESUB, bytes.fromhex("00 a1 00 10")),
            (ServerProt.IF_CLOSESUB, bytes.fromhex("00 a1 00 4a")),
        ])
