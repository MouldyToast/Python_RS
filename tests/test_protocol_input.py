"""Synthetic vectors from the 243 desktop decoders in RsProt e780c51 and rsprox ff7f31d0."""
from collections import deque
from pathlib import Path
import subprocess
from types import SimpleNamespace
from tests.ui_fixture import modal_ui
import unittest
from api.inv_plugin.held_op_script import HeldOpScript
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from engine.plugin.scripts.script_context import script_context
from engine.events.event_bus import EventBus
from unittest.mock import Mock, AsyncMock, patch

from api.player_output import dialogs
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from net.browser_server import relay_input
from net.crypto import IsaacRandom
from net.native_client_r243 import NativeClientR243
from net.packet_framing import PacketReader
from net.protocol import register_interface_handler
from net.protocol_defs_r243 import ClientProt


class ProtocolInput(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.registry = PacketHandlerRegistry()
        self.world = InteractionDispatcher(Mock(), Mock())
        self.bus = Mock(publish_claimable=Mock(return_value=False))
        self.player = SimpleNamespace(is_delayed=False, username="test", invs={93: [(1323, 1)]})
        self.inputs = PlayerInputProcess(MapClock(), Mock(), self.world, self.bus, None, None,
                                         packet_registry=self.registry)
        self.flush = self.enterContext(patch("api.game_process.player.player_input_process._flush_varps"))

    def send(self, opcode, data):
        self.inputs._handle_client_packet(self.player, opcode, bytes.fromhex(data))

    def test_buttons_and_stale_inventory(self):
        self.send(28, "0123 0456")
        self.bus.publish.assert_called_once_with("if_button", 0x1230456, session=self.player, op=1, sub=-1)
        self.send(36, "0123 0456 ffff ffff 20")
        self.assertEqual(self.bus.publish.call_args.kwargs, dict(session=self.player, op=32, sub=-1))
        self.send(36, "0095 0000 0000 052b 03")
        self.assertEqual(self.bus.publish.call_args.kwargs, dict(session=self.player, op=3, sub=0))
        self.send(82, "0095 0000 0000 052b 06 13")
        self.assertEqual(self.bus.publish.call_args.kwargs,
                         dict(session=self.player, obj=1323, op=4, subop=20, sub=0))
        self.send(82, "0095 0000 0000 052b 06 14")
        self.player.invs[93][0] = (995, 1)
        self.send(36, "0095 0000 0000 052b 03")
        self.send(82, "0095 0000 0000 052b 06 13")
        self.assertEqual(self.bus.publish.call_count, 4)
        self.assertEqual(self.flush.call_count, 3)

    def test_distinct_drag_and_target_components(self):
        for opcode, event, data in [
            (14, "if_drag", "4523 8901 0103 56042301 ffff 00ff ab05"),
            (95, "if_button_t", "0301 89014523 7f00 01230456 ffff 052b"),
        ]:
            self.send(opcode, data)
            self.assertEqual(self.bus.publish.call_args.args[0], event)
            self.assertEqual(self.bus.publish.call_args.kwargs, dict(
                session=self.player, sel_comp=0x01230456, tgt_comp=0x23450189,
                sel_sub=127, sel_obj=1323, tgt_sub=387, tgt_obj=-1))
        self.assertEqual(self.flush.call_count, 2)

    def test_registered_dialog_callbacks_and_count(self):
        dialogs.register_dialog_packets(self.registry, None)
        pause = Mock()
        with patch.dict(dialogs.PAUSEBUTTON_HANDLERS, {291: pause}):
            self.send(12, "56042301 0301")
            pause.assert_called_once_with(self.player, 0x456, 387)
        count = self.player.pending_count_input = Mock()
        string = self.player.pending_string_input = Mock()
        for _ in range(2):
            self.send(58, "ffffff80")
            self.send(11, "636166e900")
        count.assert_called_once_with(128)
        string.assert_called_once_with("café")
        with self.assertRaises(ValueError):
            dialogs.register_dialog_packets(self.registry, None)

    def test_modal_and_unknown_registry_fallback(self):
        self.player.ui = modal_ui(12, 15)
        self.send(7, "")
        self.assertTrue(self.player.ui.close_modal)
        self.assertTrue(self.player.ui.contains_modal(12))
        self.flush.assert_not_called()
        fallback = Mock()
        self.registry.register(250, fallback)
        self.send(250, "dead")
        fallback.assert_called_once_with(self.player, b"\xde\xad", {})

    def test_loc_variants_and_delay_gate(self):
        self.world._handle_locobj = Mock()
        with patch.object(self.player, "is_delayed", True):
            self.send(6, "")
        self.world._handle_locobj.assert_not_called()
        for opcode, data, loc in [(0, "0c9a 0c97 b412 00 ff", 0x1234),
                                  (6, "80 0c9a 011170 01 170c", 70000)]:
            self.send(opcode, data)
            self.world._handle_locobj.assert_called_once_with(
                self.player, "loc", 1, dict(x=3226, z=3223, id=loc, op=1, subop=0, ctrl=True))
            self.world._handle_locobj.reset_mock()

    async def test_browser_vectors(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for method, args, opcode, data in [
            ("if_buttonx", (0x1230456, 32), 36, "01230456 ffff ffff 20"),
            ("if_subop", (149 << 16, 6, 0, 1323, 20), 82, "00950000 0000 052b 06 13"),
            ("if_buttond", (149 << 16, 127, 387, 1323, -1), 14, "95000000 0103 00009500 ffff 00ff ab05"),
            ("if_buttont", (149 << 16, 127, 387, 1323, -1), 95, "0301 00009500 7f00 00950000 ffff 052b"),
            ("close_modal", (), 7, ""),
            ("oploc", (1, 70000, 3226, 3223), 6, "80 0c9a 011170 00 170c"),
        ]:
            await getattr(NativeClientR243, method)(client, *args)
            expected = bytes.fromhex(data)
            client._outbound.send_raw.assert_called_once_with((opcode, len(expected)), expected)
            client._writer.drain.assert_awaited_once()
            client._outbound.reset_mock()
            client._writer.reset_mock()

    def test_registry_owns_script_trigger_and_obj_selection(self):
        trigger, obj = Mock(), Mock()
        register_interface_handler(self.registry, "IF_SCRIPT_TRIGGER", trigger)
        register_interface_handler(self.registry, "RESUME_P_OBJDIALOG", obj)
        self.send(52, "ffff ff7f ab031100 56781234 ac0201")
        trigger.assert_called_once_with(self.player, {
            "interface_id": 939, "component_id": 17, "obj": -1, "sub": -1,
            "crc": 0x12345678, "payload": bytes.fromhex("ac0201"), "trigger_args": [150, -1],
        }, {})
        self.send(10, "abcd")
        obj.assert_called_once_with(self.player, 0xabcd, {})

    def test_truncated_direct_input_preserves_logout_policy(self):
        self.inputs.logout_process = Mock()
        self.player.cur_x = self.player.cur_z = 3200
        self.player.logged_in = True
        self.player.incoming_packets = deque([(36, bytes(8)), (28, bytes(4))])
        with self.assertLogs("rsprox.input", "ERROR"):
            self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_called_once_with(self.player, reason="input_error")
        self.bus.publish.assert_not_called()
        self.assertEqual(len(self.player.incoming_packets), 1)

    async def test_widget_js_to_queue_revalidates_after_drag(self):
        script = """
import {sendInventoryMove, sendWidgetAction} from "./web/network/serverConnection/outgoing/widgets.js";
const socket = {readyState: WebSocket.OPEN, send: text => console.log(text)};
sendInventoryMove(socket, 0, 1, 1323, 995);
sendWidgetAction(socket, 149 << 16, 3, 0, 1323);
sendWidgetAction(socket, 149 << 16, 6, 1, 1323, 4);
"""
        messages = subprocess.check_output(["node", "--input-type=module", "-e", script],
                                          cwd=Path(__file__).resolve().parents[1], text=True)

        async def socket():
            for line in messages.splitlines():
                yield line

        from api.player.player import Player
        self.player = Player(username="test", invs=self.player.invs)
        self.player.ui.mount(161 << 16 | 65, 149, overlay=True)
        self.player.invs[93].append((995, 1))
        self.player.logged_in = True
        self.player.cur_x = self.player.cur_z = 3200
        bus = EventBus()
        HeldOpScript(bus, Mock(), ProtectedAccessLauncher()).startup(script_context(bus))
        self.enterContext(patch("api.player_output.ui_api.if_close"))
        self.bus.publish.side_effect = bus.publish
        seeds = [1, 2, 3, 4]
        writer = Mock(drain=AsyncMock())
        client = NativeClientR243(None, writer, seeds, 1)
        await relay_input(socket(), client, self.player, None)
        frames = b"".join(call.args[0] for call in writer.write.call_args_list)
        reader = PacketReader(IsaacRandom(seeds), ClientProt)
        packets = reader.decode_all(frames)
        self.assertEqual([op for op, _ in packets], [14, 36, 82])
        self.player.incoming_packets = deque(packets)
        with patch("api.player_output.output._send_inv") as resend:
            self.inputs.process(self.player)
        resend.assert_called_once()
        self.assertEqual(self.player.invs[93], [(995, 1), (1323, 1)])
        self.assertEqual([call.args[0] for call in self.bus.publish.call_args_list],
                         ["if_drag", "if_subop"])
        self.assertEqual(self.bus.publish.call_args.kwargs["subop"], 4)

    def test_reference_target_and_examine_names(self):
        from net.protocol import interaction_binding
        for opcode, name, size in [
            (37, "EXAMINE_NPC", 2), (83, "OPNPCT_V2", 11),
            (41, "EXAMINE_LOC", 2), (34, "EXAMINE_LOC_V2", 3),
            (109, "OPLOCT_V2", 15), (108, "OPLOCT_V3", 16),
            (55, "EXAMINE_OBJ_V2", 6), (29, "OPOBJT_V2", 15), (23, "OPPLAYERT_V2", 11),
        ]:
            self.assertEqual(getattr(ClientProt, name), (opcode, size))
            self.assertEqual(interaction_binding(opcode).name, name)

    def test_item_on_loc_both_id_widths_and_stale_source(self):
        self.world._handle_locobj = Mock()
        for opcode, data, loc in [
            (109, "2b05 9a0c 0c17 b412 00000095 0000 81", 0x1234),
            (108, "970c 00009500 052b ff 8000 9a0c 017011", 70000),
        ]:
            self.player.invs[93][0] = (1323, 1)
            self.send(opcode, data)
            self.world._handle_locobj.assert_called_once_with(
                self.player, "loc", "t", dict(component=149 << 16, sub=0, obj=1323, id=loc,
                                              x=3226, z=3223, ctrl=True, subop=0, op="t"))
            self.player.invs[93][0] = None
            self.send(opcode, data)
            self.world._handle_locobj.assert_called_once()
            self.world._handle_locobj.reset_mock()
