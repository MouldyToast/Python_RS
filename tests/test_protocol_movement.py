"""Synthetic 243 vectors from RsProt e780c51 and rsprox ff7f31d0 click decoders."""
import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock, patch

from api.player_output.interfaces import InterfaceState
from api.combat.combat_commons import CombatState
from engine.game.npc_world import Npc
from engine.events.event_bus import EventBus
from engine.game.movement import set_route
from engine.process.player_input_process import PlayerInputProcess
from net.native_client_r243 import NativeClientR243
from net.packet_framing import PacketReader, PacketWriter
from net.protocol_defs_r243 import ClientProt

# x=0x12ab, z=0x2305 (low byte +128 first), key=1 (+128).
CLICK = bytes.fromhex("12 ab 85 23 81")
TAIL = bytes.fromhex("01 02 03 04 39 00 00 59 12 34 56 78 3f")
FRAME = bytes.fromhex("30 05 12 ab 85 23 81")  # opcode 47 + cipher step 1


class MovementInput(unittest.TestCase):
    def setUp(self):
        self.interactions = Mock()
        self.interactions.handles.return_value = False
        bus = EventBus()
        self.closed = Mock()
        bus.subscribe_unbound("dialog_close", self.closed)
        self.process = PlayerInputProcess(None, self.interactions, bus, None, Mock())
        self.player = SimpleNamespace(
            ui=InterfaceState(), packet_writer=Mock(), writer=Mock(),
            username="test", cur_x=1, cur_z=2, running=False, ctrl_run=True,
            target_x=4, target_z=5, _route=[1], route_loc_shape=9,
            combat=CombatState(target_index=7),
            player_info_state=Mock(pending_face_entity=7))
        self.player.combat.queue_retaliation(Npc(7, 10, None, 1, 3, 0), 0)
        self.queued = self.player.combat.player_retaliate_queue.copy()
        self.flag = self.enterContext(patch("api.player_output.output.clear_map_flag"))

    def click(self, opcode, payload):
        self.process._handle_client_packet(self.player, opcode, payload)

    def test_variants_keys_and_tails(self):
        p = self.player
        for op, name in [(47, "MOVE_GAMECLICK"), (100, "MOVE_MINIMAPCLICK")]:
            for running in (False, True):
                p.running = running
                for key in (1, 0, 2, 255):
                    for tail in (b"", b"x", TAIL, bytes(13)):
                        self.closed.reset_mock()
                        with self.assertLogs("rsprox.input", "DEBUG") as log:
                            self.click(op, CLICK[:4] + bytes([(128 + key) % 256]) + tail)
                        self.assertIn(name, log.output[-1])
                        self.assertIn(f"key={key} ", log.output[-1])
                        self.closed.assert_called_once()
                        self.assertEqual((p.target_x, p.target_z), (0x12ab, 0x2305))
                        self.assertIs(p.ctrl_run, (not running) if key == 1 else None)
                        self.assertIs(p.running, running)
            self.click(op, bytes.fromhex("0000800080"))
            self.assertEqual((p.target_x, p.target_z), (0, 0))

    def test_short_and_blocked(self):
        p = self.player
        for op in (47, 100):
            for delay, helm in ((False, False), (True, False), (False, True), (True, True)):
                p.sailing_boat = SimpleNamespace(at_helm=helm)
                with patch("engine.game.player_queue.is_delayed", return_value=delay):
                    for size in range(6 if delay or helm else 5):
                        self.flag.reset_mock()
                        self.click(op, CLICK[:size])
                        self.assertEqual(self.flag.call_count, int(delay or helm))
                        self.closed.assert_not_called()
                        self.assertEqual((p.target_x, p.target_z, p._route), (4, 5, [1]))
                        self.assertEqual(p.combat.player_retaliate_queue, self.queued)
                        self.assertEqual(p.player_info_state.pending_face_entity, 7)

    def test_reset_order_and_second_click(self):
        p = self.player
        events = []
        self.closed.side_effect = lambda **_: events.append("clear")
        p.player_info_state.set_face_entity.side_effect = lambda _: events.append("cancel")

        def route(session, x, z, *, client_request):
            self.assertIsNone(p.combat.target_index)
            self.assertEqual(p.combat.player_retaliate_queue, [])
            self.assertEqual(p.player_info_state.pending_face_entity, -1)
            self.assertTrue(client_request)
            events.append("route")
            set_route(session, x, z, client_request=client_request)

        p.ctrl_run = None
        with patch("engine.process.player_input_process.set_route", route):
            self.click(47, CLICK)
            self.assertTrue(p.ctrl_run)
            self.assertIsNone(p._route)
            self.assertEqual(p.route_loc_shape, -1)
            self.click(100, CLICK[:4] + b"\x80")
            self.assertIsNone(p.ctrl_run)
        self.assertEqual(events, ["clear", "cancel", "route", "clear", "route"])

    def test_frames(self):
        data = FRAME + bytes.fromhex("66 12") + CLICK + TAIL
        for split in range(len(data) + 1):
            cipher = Mock()
            cipher.next_int.side_effect = [1, 2]
            reader = PacketReader(cipher, ClientProt)
            packets = reader.decode_all(data[:split]) + reader.decode_all(data[split:])
            self.assertEqual(packets, [(47, CLICK), (100, CLICK + TAIL)])
            self.assertEqual(cipher.next_int.call_count, 2)
            self.closed.reset_mock()
            for packet in packets:
                self.click(*packet)
            self.assertEqual(self.closed.call_count, 2)

    def test_browser_writer(self):
        cipher = Mock(call_count=None)
        cipher.next_int.return_value = 1
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=PacketWriter(cipher))
        asyncio.run(NativeClientR243.move_gameclick(client, 0x12ab, 0x2305, ctrl=True))
        client._writer.write.assert_called_once_with(FRAME)
        client._writer.drain.assert_awaited_once()

    def test_minimap_gateway_and_native_frames(self):
        from net.browser_server import relay_input

        async def clicks():
            report = dict(dx=1, dy=2, yaw=0x304, fineX=0x1234, fineY=0x5678)
            for changes in ({}, {"shift": True, "dx": -1}, {"dx": 128}, {"fineX": True}, {"yaw": -1}):
                yield json.dumps(dict(type="walk", x=0x12ab, z=0x2305, ctrl=True, minimap=report | changes))

        cipher = Mock()
        cipher.next_int.return_value = 1
        writer = Mock(drain=AsyncMock())
        native = NativeClientR243(None, writer, [1, 2, 3, 4], 1)
        native._outbound = PacketWriter(cipher)
        asyncio.run(relay_input(clicks(), native, self.player, None))
        frames = [call.args[0] for call in writer.write.call_args_list]
        self.assertEqual(frames, [bytes.fromhex("65 12") + CLICK + TAIL,
                                  bytes.fromhex("65 12 12 ab 85 23 82 ff") + TAIL[1:]])

    def test_layout_change_only_replaces_decoder(self):
        from net import protocol
        from net.messages import MoveGameClick, MoveMinimapClick

        def key_first(kind, data):
            return kind(int.from_bytes(data[1:3], "big"), int.from_bytes(data[3:], "big"), data[0])

        for opcode, kind in ((47, MoveGameClick), (100, MoveMinimapClick)):
            _, bound = protocol.movement_binding(opcode)
            self.assertIs(bound, kind)
            self.assertEqual(protocol.decode_movement(bound, CLICK), kind(0x12ab, 0x2305, 1))
            self.assertIsNone(protocol.decode_movement(bound, CLICK[:4]))
            self.player.target_x = 0
            with patch.object(protocol, "decode_movement", key_first):
                self.click(opcode, bytes.fromhex("01 12 ab 23 05"))
            self.assertEqual((self.player.target_x, self.player.target_z), (0x12ab, 0x2305))
            self.assertTrue(self.player.ctrl_run)

    def test_interaction_dispatch_still_owns_its_packets(self):
        self.interactions.handles.return_value = True
        self.click(77, b"other")
        self.interactions.handle.assert_called_once_with(self.player, 77, b"other")
        self.closed.assert_not_called()
