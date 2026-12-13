"""Independent revision 243 rebuild vectors and session transitions."""
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from game_server import GameServer
from net.native_client_r243 import NativeClientR243
from net.player_info import build_tick_packets
from net.rebuild import decode_login, rebuild_normal


class RebuildTests(unittest.IsolatedAsyncioTestCase):
    async def test_restored_login_and_registry_skip_local_slot(self):
        slots = {1: 0x31234, 2: 0x2aaaa, 3: 0x12345, 2047: 0x3ffff}
        game = SimpleNamespace(player_registry=SimpleNamespace(
            get_low_res_packed=lambda index: slots.get(index, 0)), map_loader=Mock())
        writer = Mock(drain=AsyncMock())
        session = SimpleNamespace(player_index=2, username="test", writer=writer,
                                  packet_writer=Mock(packet_count=1), rebuild_sent=False)
        session.packet_writer.send_raw.side_effect = lambda prot, payload, context: payload
        await GameServer._send_rebuild_login(game, session, 3201, 4104, level=3)
        packet, payload = session.packet_writer.send_raw.call_args.args
        self.assertEqual(packet, (25, -2))
        self.assertEqual(len(payload), 4614)
        position = (3 << 28) | (3201 << 14) | 4104
        bits = f"{position:030b}" + "".join(
            f"{slots.get(i, 0):018b}" for i in range(1, 2048) if i != 2)
        self.assertEqual(payload[:-6], int(bits + "0" * (-len(bits) % 8), 2).to_bytes(4608, "big"))
        self.assertEqual(payload[-6:], bytes.fromhex("8000 0110 8102"))
        writer.write.assert_called_once_with(payload)
        writer.drain.assert_awaited_once()
        self.assertTrue(session.rebuild_sent)
        game.map_loader.load_area.assert_called_once_with(3201, 4104, radius=80)
        native = SimpleNamespace(receive=AsyncMock(return_value=(25, payload)))
        self.assertEqual(await NativeClientR243.initial_position(native), (3201, 4104, 3))
        self.assertEqual(native.npc_build_base, (3152, 4056))
        for opcode, data in [(99, payload), (25, payload[:-1]), (25, payload[-6:])]:
            with self.assertRaises(ConnectionError):
                decode_login(opcode, data)

    def test_static_world_area_and_mid_sail_order(self):
        self.assertEqual(rebuild_normal(3201, 4104, -1), ((25, -2), bytes.fromhex("7fff 0110 8102")))
        packets = []

        def send(prot, payload, context):
            packets.append((prot[0], bytes(payload)))
            return b""

        state = SimpleNamespace(tick_count=0, encode_tick=lambda: b"actors")
        build_tick_packets(SimpleNamespace(send_raw=send), state, 3201, 4104, 2,
                           root_rebuild=(3201, 4104), include_tick_end=False)
        self.assertEqual(packets[:2], [(116, b"\0\0\2"), (25, bytes.fromhex("8000 0110 8102"))])
        self.assertEqual(packets[2][1], bytes([49, 48]))
        self.assertEqual(packets[3][1], b"actors")
        self.assertEqual(len(packets), 5)

    def test_teleport_to_instance_and_back(self):
        loader = Mock()
        process = PlayerBuildAreaProcessor(loader)
        session = SimpleNamespace(username="test", cur_x=6432, cur_z=32,
                                  build_center_x=3200, build_center_z=3200,
                                  visible_zone_keys={1}, last_processed_zone=1,
                                  npc_info_state=Mock(), packet_writer=Mock(), writer=Mock(),
                                  worldentity_ride=(17, 3200, 3200, 0))
        process.process(session)
        session.writer.write.assert_not_called()
        session.worldentity_ride = None
        manager = Mock()
        manager.zone_copy_at.return_value = None
        with patch("engine.process.player_build_area_processor.get_region_manager", return_value=manager):
            process.process(session)
            process.process(session)
        manager.zone_copy_at.assert_any_call(798, -2, 0)
        self.assertEqual(manager.zone_copy_at.call_count, 676)
        self.assertEqual(session.packet_writer.send_raw.call_args.args[0], (99, -2))
        self.assertEqual(session.visible_zone_keys, set())
        self.assertIsNone(session.last_processed_zone)
        session.npc_info_state.reset.assert_called_once()
        loader.load_area.assert_not_called()
        session.cur_x, session.cur_z = 3200, 3200
        process.process(session)
        self.assertEqual(session.packet_writer.send_raw.call_args.args[0], (25, -2))
        self.assertEqual(session.writer.write.call_count, 2)
        self.assertEqual(session.npc_info_state.reset.call_count, 2)
        loader.load_area.assert_called_once_with(3200, 3200, radius=80)
