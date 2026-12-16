"""Independent revision 243 rebuild vectors and session transitions."""
from pathlib import Path
import subprocess
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from or_cache.types.object_server_type import ObjectServerType
from engine.map.zone.zone_key import ZoneKey
from engine.game.map_clock import MapClock
from api.cache.cache_store import ArchiveIndex
from engine.routefinder.flag.collision_flag import LOC
from engine.map.map_loader import GameMapLoader
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from game_server import GameServer
from net.native_client_r243 import NativeClientR243
from net.player_info import build_tick_packets
from net.rebuild import decode_login, rebuild_normal, rebuild_region, rebuild_world_entity, world_entity_payload


class RebuildTests(unittest.IsolatedAsyncioTestCase):
    async def test_restored_login_and_registry_skip_local_slot(self):
        slots = {1: 0x31234, 2: 0x2aaaa, 3: 0x12345, 2047: 0x3ffff}
        game = SimpleNamespace(player_registry=SimpleNamespace(
            get_low_res_packed=lambda index: slots.get(index, 0)), map_loader=Mock())
        writer = Mock(drain=AsyncMock())
        session = SimpleNamespace(slot_id=2, username="test", writer=writer,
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

        state = SimpleNamespace(tick_count=0, stage_tick=lambda: (b"actors", lambda: None))
        build_tick_packets(SimpleNamespace(send_raw=send), state, 3201, 4104, 2,
                           root_rebuild=(3201, 4104), include_tick_end=False)
        self.assertEqual(packets[:2], [(116, b"\0\0\2"), (25, bytes.fromhex("8000 0110 8102"))])
        self.assertEqual(packets[2][1], bytes([49, 48]))
        self.assertEqual(packets[3][1], b"actors")
        self.assertEqual(len(packets), 5)

    def test_teleport_to_instance_and_back(self):
        loader = Mock()
        manager = Mock()
        process = PlayerBuildAreaProcessor(loader, manager)
        session = SimpleNamespace(username="test", cur_x=6432, cur_z=32,
                                  build_center_x=3200, build_center_z=3200,
                                  visible_zone_keys=[1], last_processed_zone=ZoneKey(1),
                                  npc_info_state=Mock(), packet_writer=Mock(), writer=Mock(),
                                  worldentity_ride=(17, 3200, 3200, 0))
        process.process(session)
        session.writer.write.assert_not_called()
        session.worldentity_ride = None
        manager.zone_copy_at.return_value = None
        process.process(session)
        process.process(session)
        manager.zone_copy_at.assert_any_call(798, -2, 0)
        self.assertEqual(manager.zone_copy_at.call_count, 676)
        self.assertEqual(session.packet_writer.send_raw.call_args.args[0], (99, -2))
        self.assertEqual(session.visible_zone_keys, [])
        self.assertEqual(session.last_processed_zone, ZoneKey.NULL)
        session.npc_info_state.reset.assert_called_once()
        loader.load_area.assert_not_called()
        session.cur_x, session.cur_z = 3200, 3200
        process.process(session)
        self.assertEqual(session.packet_writer.send_raw.call_args.args[0], (25, -2))
        self.assertEqual(session.writer.write.call_count, 2)
        self.assertEqual(session.npc_info_state.reset.call_count, 2)
        loader.load_area.assert_called_once_with(3200, 3200, radius=80)

    def test_sparse_templates_rotations_and_first_seen_order(self):
        # Two zones share a square. The last present zone packs to zero.
        zones = {(394, 494, 0): (400, 800, 3, 1),
                 (394, 495, 0): (407, 807, 2, 2),
                 (395, 494, 1): (8, 16, 1, 3),
                 (406, 506, 3): (0, 0, 0, 0)}
        packet, payload = rebuild_region(3200, 4000, lambda x, z, p: zones.get((x, z, p)), reload=False)
        self.assertEqual(packet, (99, -2))
        self.assertEqual(payload[:7], bytes.fromhex("80 0110 01f4 0003"))
        bits = ["0"] * 676
        for index, (x, z, plane, rotation) in zip((0, 1, 182, 675), zones.values()):
            bits[index] = f"1{plane:02b}{x:010b}{z:011b}{rotation:02b}0"
        stream = "".join(bits)
        self.assertEqual(payload[7:], int(stream + "0" * (-len(stream) % 8), 2).to_bytes(98, "big"))
        script = """
import assert from "node:assert/strict";
import {decodeServerPacket} from "./web/network/packet/ServerBinaryDecoder.js";
const bytes = Buffer.from(process.argv[1], "hex");
const {payload} = decodeServerPacket("rebuild_region", bytes);
assert.deepEqual(payload.mapRegions, [50 * 256 + 100, 258, 0]);
assert.equal(payload.forceReload, false);
assert.equal(payload.templateChunks[3][12][12], 0);
assert.equal(payload.templateChunks[2][12][12], -1);
assert.throws(() => decodeServerPacket("rebuild_region", bytes.subarray(0, -1)), RangeError);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, payload.hex()],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_rectangular_deck_and_empty_instance(self):
        self.assertEqual(rebuild_region(3200, 4000, lambda *_: None)[1],
                         bytes.fromhex("7f 0110 01f4 0000") + bytes(85))
        lookup = Mock(side_effect=lambda x, z, p: (0, 0, 0, 0) if (x, z, p) == (801, 6, 3) else None)
        deck = world_entity_payload(6400, 32, 2, 3, lookup)
        self.assertEqual(lookup.call_count, 24)
        self.assertEqual(rebuild_world_entity(deck), ((20, -2), bytes.fromhex("1900 0020 0001 00000100000000")))

    def test_plain_archive_five_group_loads_loc_at_native_position(self):
        group = 0x3264
        terrain = bytes(4 * 64 * 64 * 2)
        # Loc 123, local tile (1, 2), plane 0, shape 10, rotation 3.
        locs = bytes((124, 67, (10 << 2) | 3, 0, 0))
        data = terrain + locs + struct.pack(">iiB", len(terrain), len(locs) - len(terrain), 1)
        cache = Mock()
        cache.read_group.return_value = bytes((0,)) + struct.pack(">I", len(data)) + data
        with patch("engine.map.map_loader.ArchiveIndex.parse",
                   return_value=ArchiveIndex({}, {group: [0, 1]})):
            loader = GameMapLoader(cache)
        loader._loc_types = {123: ObjectServerType(123, block_walk=1, block_range=False)}
        loader.load_square(50, 100)
        self.assertEqual(loader.loc_angles[(3201, 6402, 0, 123)], (10, 3))
        self.assertTrue(loader.collision.get(3201, 6402, 0) & LOC)
        cache.read_group.assert_called_once_with(5, group)

    async def test_login_aboard_first_observer_order(self):
        from api.game_process.player.player_login_process import PlayerLoginProcess
        from tests.ui_fixture import modal_ui

        sent = []

        def record(prot, payload, context):
            sent.append((prot[0], bytes(payload)))
            return b"packet"

        state = SimpleNamespace(tick_count=0, stage_tick=lambda: (b"actors", lambda: None),
                                set_move_speed=Mock(), clear_pending=Mock())
        session = SimpleNamespace(ui=modal_ui(), slot_id=1, username="test", ticks_sent=0, fully_ready=False,
                                  rebuild_sent=False, writer=Mock(drain=AsyncMock()),
                                  packet_writer=Mock(send_raw=record, packet_count=0),
                                  player_info_state=state)
        game = SimpleNamespace(player_registry=None, map_loader=Mock())

        async def login(*args, **kwargs):
            await GameServer._send_rebuild_login(game, *args, **kwargs)

        def board(player, **kwargs):
            from net.worldentity_info import seed_tracker
            self.assertEqual(player.current_map_clock, 23)
            seed_tracker(player, 7, 3222 << 7, 3218 << 7, 0, 12)
            self.assertEqual(player.we_tracker.order, [])
            player.worldentity_ride = (7, 3222, 3218, 0)
            player.cur_x, player.cur_z, player.cur_level = 6435, 36, 1
            state._we_pending = (b"add", b"deck", 7, None, [])

        process = PlayerLoginProcess(MapClock(23), {}, Mock(), Mock(), Mock(), SimpleNamespace(toplevel_id=161),
                                     SimpleNamespace(defs={}), Mock(), login, AsyncMock())
        with patch("api.game_process.player.player_login_process.send_login_packets", side_effect=board):
            await process.add_player(session)
        self.assertEqual([op for op, _ in sent[:2]], [25, 114])
        self.assertEqual(decode_login(*sent[0])[0], (3222, 3218, 0))
        first = next(i for i, (opcode, _) in enumerate(sent) if opcode == 116)
        block = sent[first:]
        self.assertEqual(block[0], (116, bytes(3)))
        self.assertEqual(block[1], (144, b"add"))
        self.assertEqual(block[2:5], [(75, bytes([54, 50])), (32, b"actors"), (147, bytes(1))])
        self.assertEqual(block[5:8], [(116, b"\0\7\1"), (75, bytes(2)), (20, b"deck")])
        self.assertEqual(block[8:], [(145, bytes(1)), (116, bytes(3)), (23, b"")])
        self.assertIsNone(state._we_pending)
        self.assertEqual(session.we_tracker.own_index, 7)
        self.assertEqual(session.we_tracker.last, {7: (3222 << 7, 3218 << 7, 0, 12)})
        state.clear_pending.assert_called_once()
        self.assertEqual(session.ticks_sent, 1)
