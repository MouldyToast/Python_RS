"""Synthetic 243 vectors from RsProt e780c51 and rsprox ff7f31d0 click decoders."""
import asyncio
import unittest
from tests.movement_fixture import session_player
from engine.game.movement.move_speed import MoveSpeed
from engine.map.coord_grid import CoordGrid
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock, patch

from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from net.native_client_r243 import NativeClientR243
from net.packet_framing import PacketReader, PacketWriter
from engine.game.movement.route_request import RouteRequestCoord
from net.protocol_defs_r243 import ClientProt

# x=0x12ab, z=0x2305 (low byte +128 first), key=1 (+128).
CLICK = bytes.fromhex("12 ab 85 23 81")
TAIL = bytes.fromhex("01 02 03 04 39 00 00 59 12 34 56 78 3f")
FRAME = bytes.fromhex("30 05 12 ab 85 23 81")  # opcode 47 + cipher step 1


class MovementInput(unittest.TestCase):
    def setUp(self):
        self.interactions = Mock()
        self.interactions.handles.return_value = False
        self.process = PlayerInputProcess(MapClock(), None, self.interactions, None, None, Mock())
        self.player = session_player(
            username="test", cur_x=1, cur_z=2, running=False, cur_level=2,
            combat=SimpleNamespace(target_index=7, player_retaliate_queue=[7]),
            player_info_state=Mock(pending_face_entity=7))
        self.player.route_destination.add(CoordGrid.from_coords(4, 5, 2))
        self.clear = self.enterContext(patch("api.player_output.ui_api.clear_pending_action"))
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
                        self.clear.reset_mock()
                        with self.assertLogs("rsprox.input", "DEBUG") as log:
                            self.click(op, CLICK[:4] + bytes([(128 + key) % 256]) + tail)
                        self.assertIn(name, log.output[-1])
                        self.assertIn(f"key={key} ", log.output[-1])
                        self.clear.assert_called_once()
                        self.assertEqual(p.route_request.destination, CoordGrid.from_coords(0x12ab, 0x2305, 2))
                        ctrl = MoveSpeed.Walk if running else MoveSpeed.Run
                        self.assertIs(p.temp_move_speed, ctrl if key == 1 else None)
                        self.assertIs(p.running, running)
            self.click(op, bytes.fromhex("0000800080"))
            self.assertEqual(p.route_request.destination, CoordGrid.from_coords(0, 0, 2))

    def test_short_and_blocked(self):
        p = self.player
        for op in (47, 100):
            for delay, helm in ((False, False), (True, False), (False, True), (True, True)):
                p.sailing_boat = SimpleNamespace(at_helm=helm)
                p.delay = 1 if delay else -1
                with self.subTest(delay=delay, helm=helm):
                    for size in range(6 if delay or helm else 5):
                        self.flag.reset_mock()
                        self.click(op, CLICK[:size])
                        self.assertEqual(self.flag.call_count, int(delay or helm))
                        self.clear.assert_not_called()
                        self.assertIsNone(p.route_request)
                        self.assertEqual(p.route_destination.to_list(), [CoordGrid.from_coords(4, 5, 2)])
                        self.assertEqual(p.combat.player_retaliate_queue, [7])
                        self.assertEqual(p.player_info_state.pending_face_entity, 7)

    def test_reset_order_and_second_click(self):
        p = self.player
        events = []
        self.clear.side_effect = lambda *_: events.append("clear")
        p.player_info_state.set_face_entity.side_effect = lambda _: events.append("cancel")

        def route(dest, *, client_request):
            self.assertIsNone(p.combat.target_index)
            self.assertEqual(p.combat.player_retaliate_queue, [])
            self.assertEqual(p.player_info_state.pending_face_entity, -1)
            self.assertTrue(client_request)
            events.append("route")
            return RouteRequestCoord(dest, client_request=client_request)

        with patch("api.game_process.player.player_input_process.RouteRequestCoord", route):
            self.click(47, CLICK)
            self.assertIs(p.temp_move_speed, MoveSpeed.Run)
            self.assertTrue(p.route_destination.is_empty())
            self.assertIsInstance(p.route_request, RouteRequestCoord)
            self.click(100, CLICK[:4] + b"\x80")
            self.assertIsNone(p.temp_move_speed)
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
            self.clear.reset_mock()
            for packet in packets:
                self.click(*packet)
            self.assertEqual(self.clear.call_count, 2)

    def test_browser_writer(self):
        cipher = Mock(call_count=None)
        cipher.next_int.return_value = 1
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=PacketWriter(cipher))
        asyncio.run(NativeClientR243.move_gameclick(client, 0x12ab, 0x2305, ctrl=True))
        client._writer.write.assert_called_once_with(FRAME)
        client._writer.drain.assert_awaited_once()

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
            self.player.abort_route()
            with patch.object(protocol, "decode_movement", key_first):
                self.click(opcode, bytes.fromhex("01 12 ab 23 05"))
            self.assertEqual(self.player.route_request.destination, CoordGrid.from_coords(0x12ab, 0x2305, 2))
            self.assertIs(self.player.temp_move_speed, MoveSpeed.Run)

    def test_interaction_dispatch_still_owns_its_packets(self):
        self.interactions.handles.return_value = True
        self.click(77, b"other")
        self.interactions.handle.assert_called_once_with(self.player, 77, b"other")
        self.clear.assert_not_called()
