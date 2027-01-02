"""Synthetic vectors from the 243 desktop decoders in RsProt e780c51 and rsprox ff7f31d0."""
import json
from collections import deque
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, AsyncMock, patch

from api.combat.combat_commons.types import CombatState
from api.inv_plugin.held_op_script import HeldOpScript
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import IfEvent, InterfaceState
from api.script.script_dsl import on_inventory_button, on_modal_button
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.player_queue import delay
from net import client_encoders
from net.protocol import encode_inv_full
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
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
        self.player = SimpleNamespace(username="test", invs={93: [(1323, 1)]})
        self.inputs = PlayerInputProcess(Mock(), self.world, self.bus, None, None,
                                         packet_registry=self.registry)
        self.flush = self.enterContext(patch("engine.process.player_input_process._flush_varps"))

    def send(self, opcode, data):
        self.inputs._handle_client_packet(self.player, opcode, bytes.fromhex(data))

    def test_buttons_and_inventory_submenu_range(self):
        self.send(28, "0123 0456")
        self.bus.publish.assert_called_once_with("if_button", 0x1230456, session=self.player, op=1, sub=-1)
        self.send(36, "0123 0456 ffff ffff 20")
        self.assertEqual(self.bus.publish.call_args.kwargs, dict(session=self.player, op=32, sub=-1))
        self.send(36, "0095 0000 0000 052b 03")
        self.bus.publish_claimable.assert_called_with("if_buttonx", 149 << 16, session=self.player, op=3, sub=0, obj=1323)
        self.bus.reset_mock()
        self.send(82, "0095 0000 0000 052b 06 13")
        self.send(82, "0095 0000 0000 052b 06 14")
        self.bus.publish.assert_called_once_with("if_subop", 149 << 16, session=self.player,
                                                 obj=1323, op=6, subop=20, sub=0)
        self.inputs.bus = EventBus()
        unrelated = Mock()
        self.inputs.bus.subscribe("if_buttonx", 150 << 16, unrelated)
        self.send(82, "0096 0000 0000 052b 06 13")
        unrelated.assert_not_called()
        self.assertEqual(self.flush.call_count, 4)

    def test_only_itemless_decline_reaches_the_plain_button(self):
        bus = self.inputs.bus = EventBus()
        self.player.ui = InterfaceState()
        self.player.open_modal_ifaces = [291]
        plain, inventory, fallback = Mock(), Mock(), Mock()
        on_modal_button(bus, (291, 1), (291,), plain, itemless=True)
        on_inventory_button(bus, (291, 2), (291,), _get_inv, inventory)
        bus.subscribe("if_button", 291 << 16 | 2, fallback)
        self.player.invs.clear()
        _get_inv(self.player)[0] = (1323, 1)
        self.player.ui.set_events(291, 2, 0, 0, IfEvent.Op1)

        self.send(36, "0123 0001 ffff 052b 01")
        plain.assert_not_called()
        self.send(36, "0123 0001 ffff ffff 01")
        plain.assert_called_once_with(self.player, 1)
        self.send(36, "0123 0002 0000 052c 01")
        inventory.assert_not_called()
        self.send(36, "0123 0002 0000 052b 01")
        inventory.assert_called_once_with(self.player, op=1, sub=0)
        fallback.assert_not_called()
        self.assertEqual(self.flush.call_count, 4)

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
        bus = self.inputs.bus = EventBus()
        dialogs.register_dialog_packets(bus, self.registry)
        pause = Mock()
        bus.subscribe("pause_button", 291, pause)
        self.send(12, "56042301 0301")
        pause.assert_called_once_with(session=self.player, child=0x456, sub=387)
        count = Mock()
        with patch.object(ui_api, "_runclientscript"):
            ui_api.count_dialog(self.player, "How many?", count)
        self.send(58, "ffffff80")
        string = Mock()
        with patch.object(ui_api, "_runclientscript"):
            dialogs.string_dialog(self.player, "Code", string)
        for _ in range(2):
            self.send(58, "ffffff80")
            self.send(11, "636166e900")
        count.assert_called_once_with(128)
        string.assert_called_once_with("café")
        with self.assertRaises(ValueError):
            dialogs.register_dialog_packets(bus, self.registry)

    def test_pause_handlers_are_unique_and_bound_to_the_receiving_registry(self):
        receivers = []
        for _ in range(2):
            bus, registry = EventBus(), PacketHandlerRegistry()
            dialogs.register_dialog_packets(bus, registry)
            original = Mock()
            bus.subscribe("pause_button", 291, original)
            with self.assertRaisesRegex(ValueError, "pause_button"):
                dialogs.register_modal_pausebutton(bus, 291, Mock())
            with self.assertRaisesRegex(ValueError, "pause_button"):
                dialogs.register_modal_selection(bus, dialogs.CHATMENU_OPTIONS, Mock())
            with self.assertRaisesRegex(ValueError, "Opcode"):
                dialogs.register_dialog_packets(EventBus(), registry)
            receivers.append((registry.get(ClientProt.RESUME_PAUSEBUTTON[0]), original))

        for receive, handler in receivers:
            receive(self.player, bytes.fromhex("56042301 0301"), {})
            handler.assert_called_once_with(session=self.player, child=0x456, sub=387)
        receivers[0][1].assert_called_once()

    def test_unknown_and_failing_pause_handlers_do_not_break_later_replies(self):
        bus = EventBus()
        dialogs.register_dialog_packets(bus, self.registry)
        self.send(12, "56042301 0301")
        handler = Mock(side_effect=[RuntimeError("failed reply"), None])
        bus.subscribe("pause_button", 291, handler)
        with self.assertLogs("rsprox.dialogs", "ERROR"):
            self.send(12, "56042301 0301")
        self.send(12, "56042301 0301")
        self.assertEqual(handler.call_count, 2)

    def test_modal_and_unknown_registry_fallback(self):
        with patch("api.player_output.ui_api.if_close") as close:
            self.send(7, "")
            close.assert_called_once_with(self.player, self.bus)
            self.flush.assert_called_once_with(self.player)
        fallback = Mock()
        self.registry.register(250, fallback)
        self.send(250, "dead")
        fallback.assert_called_once_with(self.player, b"\xde\xad", {})

    def test_loc_variants_and_delay_gate(self):
        self.world._handle_locobj = Mock()
        with patch("engine.game.player_queue.is_delayed", return_value=True):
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
            ("if_subop", (387 << 16 | 16, 3, -1, -1, 2), 82, "01830010 ffff ffff 03 01"),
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

    def test_script_trigger_dispatches_by_component_before_obj_selection(self):
        obj = Mock()
        register_interface_handler(self.registry, "RESUME_P_OBJDIALOG", obj)
        packet, payload = client_encoders.if_script_trigger(939 << 16 | 17, -1, 0x12345678, [150, -1])
        self.assertEqual(packet[0], 52)
        self.assertEqual(payload, bytes.fromhex("ffff ff7f ab031100 56781234 ac0201"))
        self.send(52, "ffff ff7f ab031100 56781234 ac0201")
        self.bus.publish.assert_called_once_with("if_script_trigger", 939 << 16 | 17,
            session=self.player, sub=-1, crc=0x12345678, args=[150, -1])
        self.bus.reset_mock()
        for malformed in ("", "ffff ff7f ab031100 56781234 80", "ffff ff7f ab031100 56781234 ffffffff10"):
            self.send(52, malformed)
        self.bus.publish.assert_not_called()
        self.send(10, "abcd")
        obj.assert_called_once_with(self.player, 0xabcd, {})

    def test_object_dialog_rejects_partial_or_extra_bytes_before_callback(self):
        dialogs.register_dialog_packets(EventBus(), self.registry)
        selected = Mock()
        prompt = self.player.pending_input = ui_api.InputDialog(self.player, "object", selected)
        for body in ("", "ab", "abcdef"):
            with self.assertRaisesRegex(ValueError, "RESUME_P_OBJDIALOG"):
                self.send(10, body)
            self.assertIs(self.player.pending_input, prompt)
            selected.assert_not_called()
        self.send(10, "abcd")
        selected.assert_called_once_with(0xabcd)
        self.assertIsNone(self.player.pending_input)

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

    async def test_browser_forwards_only_mounted_worn_slot_actions(self):
        uid = 387 << 16 | 16
        combat = SimpleNamespace(worn_slot_comps={1: (387, 16)})
        game = SimpleNamespace(bus=EventBus(), combat_system=combat)
        game.bus.subscribe("worn_subop4", 13342, Mock())
        game.bus.subscribe("worn_op3", 13342, Mock())
        game.bus.subscribe("if_subop", uid, Mock())
        game.bus.subscribe("if_buttonx", uid, Mock())
        native = AsyncMock()
        self.player.ui = InterfaceState()
        self.player.worn = [None, (13342, 1)]
        direct = {"type": "widget_action", "uid": uid, "op": 3, "slot": -1}
        submenu = direct | {"op": 4, "subOpId": 1}

        async def socket():
            yield json.dumps(direct)
            yield json.dumps(submenu)
            self.player.ui.open_overlay(387, 161, 80)
            for action in (direct, submenu):
                for changes in ({"uid": uid + 1}, {"slot": 1}, {"op": 5}, {"itemId": 65535},
                                {"itemId": False}, {"itemId": 13280}, {"subOpId": 21}, {"subOpId": -1}):
                    yield json.dumps(action | changes)
                yield json.dumps(action)
                yield json.dumps(action | {"itemId": 13342})
            yield json.dumps(submenu | {"op": 1})
            yield json.dumps(direct | {"op": 1})
            yield json.dumps(direct | {"op": 10})
            for item in (None, (9789, 1)):
                self.player.worn[1] = item
                yield json.dumps(direct)
                yield json.dumps(submenu)

        await relay_input(socket(), native, self.player, game)
        self.assertEqual([call.args for call in native.if_subop.await_args_list],
                         [(uid, 4, -1, 13342, 1)] * 2)
        self.assertEqual([call.args for call in native.if_buttonx.await_args_list],
                         [(uid, op, -1, 13342) for op in (3, 3, 1, 10)])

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

        self.player.ui = InterfaceState()
        self.player.ui.open_overlay(149, 161, 79)
        self.player.invs = {}
        inv = _get_inv(self.player)
        inv[:2] = [(1323, 1), (995, 1)]
        self.player.logged_in = True
        self.player.cur_x = self.player.cur_z = 3200
        self.player.combat = CombatState()
        self.player.hp = 10
        self.player.packet_writer = Mock()
        self.player.writer = Mock()
        bus = self.inputs.bus = EventBus()
        ctx = SimpleNamespace(server=SimpleNamespace(bus=bus))
        HeldOpScript().startup(bus, SimpleNamespace(combat_system=SimpleNamespace(inv_comp=(149, 0), equip_ctx=ctx)))
        equip, submenu = Mock(), Mock()
        bus.subscribe("held_op2", 1323, equip)
        bus.subscribe("held_subop4", 1323, submenu)
        seeds = [1, 2, 3, 4]
        writer = Mock(drain=AsyncMock())
        client = NativeClientR243(None, writer, seeds, 1)
        await relay_input(socket(), client, self.player, None)
        frames = b"".join(call.args[0] for call in writer.write.call_args_list)
        reader = PacketReader(IsaacRandom(seeds), ClientProt)
        packets = reader.decode_all(frames)
        self.assertEqual([op for op, _ in packets], [14, 36, 82])
        for ticks in (1, 0):
            with self.subTest(delay=ticks):
                delay(self.player, ticks)
                self.player.packet_writer.reset_mock()
                self.player.incoming_packets = deque(packets)
                self.inputs.process(self.player)
                sent = [c.args for c in self.player.packet_writer.send_raw.call_args_list]
                self.assertEqual(sent, [encode_inv_full(93, inv)[:2]] * (3 if ticks else 2))
                equip.assert_not_called()
                if ticks:
                    self.assertEqual(inv[:2], [(1323, 1), (995, 1)])
                    submenu.assert_not_called()
                else:
                    self.assertEqual(inv[:2], [(995, 1), (1323, 1)])
                    submenu.assert_called_once_with(session=self.player, container=inv, obj_id=1323, op=4, subop=4, slot=1)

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
