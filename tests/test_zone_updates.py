"""Shared scenery follows OpenRune LateZoneUpdateTest and revision 243 framing."""
from collections.abc import Set
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from api.core.core_module import CoreModule
from api.game_process.player.player_post_tick_process import PlayerPostTickProcess
from api.game_process.player.player_zone_update_processor import PlayerZoneUpdateProcessor
from api.player.hook.player_post_tick_hook import PlayerPostTickHook
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.entity.player_persistence_hints import PlayerPersistenceHints
from engine.game.loc.loc_info import LocInfo
from engine.game.loc_world import LocWorld
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from net import zone_codecs as zones
from net.protocol_defs_r243 import ServerProt


def make_world():
    bindings = Injector()
    CoreModule.bind(bindings)
    world = LocWorld(bindings.get(CollisionFlagMap), {}, updates=bindings.get(ZoneUpdateMap))
    bindings.bind_instance(LocWorld, world)
    return bindings, world, bindings.get(PlayerZoneUpdateProcessor)


def observer():
    session = SimpleNamespace(
        cur_x=3200, cur_z=3200, cur_level=0, build_center_x=3200, build_center_z=3200,
        player=object(), logged_in=True, username="observer", last_processed_zone=ZoneKey.NULL,
        visible_zone_keys=[], writer=Mock(), packet_writer=Mock(), player_info_state=Mock(),
    )
    session.writer.transport.get_write_buffer_size.return_value = 0
    session.packet_writer.send_raw.side_effect = lambda prot, body, **kw: (prot[0], body)
    return session


def packets(session):
    return [entry.args[0] for entry in session.writer.write.call_args_list]


class ZoneUpdatesTest(IsolatedAsyncioTestCase):
    async def test_last_callback_changes_reach_every_observer_in_only_its_world(self):
        bindings, world, processor = make_world()
        _, other, foreign = make_world()
        first, last, newcomer, outsider = (observer() for _ in range(4))
        for session, reader in ((first, processor), (last, processor), (outsider, foreign)):
            reader.process(session)
            session.writer.reset_mock()

        class LateChange:
            def __init__(self, locs: LocWorld):
                self.locs = locs

            def on_post_tick(self, player):
                if player is last.player:
                    self.locs.place_loc(3201, 3206, 0, 1187, 10, 2)

        bindings.add_set_binding(PlayerPostTickHook, LateChange)
        other.place_loc(3201, 3206, 0, 24970, 10, 2)
        foreign.compute_enclosed_buffers()
        post = PlayerPostTickProcess(processor, Mock(), Mock(), Mock(),
                                     post_tick_hooks=bindings.get(Set[PlayerPostTickHook]))
        post.update_protocol_info = Mock()
        post._encode_player = AsyncMock()
        await post.process([first, newcomer, last], 1, ())
        foreign.process(outsider)
        self.assertEqual(packets(first), packets(last))
        self.assertEqual(packets(first)[:-1], [(40, bytes.fromhex("d0d000096180a304162a"))])
        self.assertEqual(packets(outsider), [(40, bytes.fromhex("d0d0000961808a61162a"))])
        self.assertEqual([p for p in packets(newcomer)[:-1] if p[0] != 112],
                         [(4, bytes.fromhex("6180a304162a"))])
        self.assertFalse(processor.enclosed_buffers.buffers)
        self.assertFalse(world.updates.updated_zones)
        self.assertTrue(other.updates.updated_zones)
        first.writer.reset_mock()
        await post.process([first], 2, ())
        self.assertEqual(packets(first), [(ServerProt.SERVER_TICK_END[0], b"")])

    async def test_hook_failure_releases_player_context_and_continues_delivery(self):
        from engine.process.player_logout_process import PlayerLogoutProcess

        _, _, processor = make_world()
        failed, healthy = observer(), observer()
        seen = []

        def callback(player):
            seen.append((player, PlayerPersistenceHints.active_or_null()))
            if player is failed.player:
                raise RuntimeError("expected hook failure")

        logout = PlayerLogoutProcess({}, Mock())
        post = PlayerPostTickProcess(processor, Mock(), logout, Mock(),
                                     post_tick_hooks=(Mock(on_post_tick=callback),))
        post.update_protocol_info = Mock()
        post._encode_player = AsyncMock()
        with self.assertLogs("rsprox.posttick", "ERROR"):
            await post.process([failed, healthy], 1, ())
        self.assertEqual(seen, [(session.player, session.player) for session in (failed, healthy)])
        self.assertFalse(failed.logged_in)
        self.assertTrue(healthy.logged_in)
        self.assertFalse(packets(failed))
        self.assertEqual(packets(healthy)[-1][0], ServerProt.SERVER_TICK_END[0])
        self.assertIsNone(PlayerPersistenceHints.active_or_null())

    def test_moving_player_receives_retained_zones_in_view_order_then_reenters(self):
        _, world, processor = make_world()
        session = observer()
        processor.process(session)
        session.writer.reset_mock()
        world.place_loc(3211, 3221, 0, 70000, 10, 1)
        loc = LocInfo.from_parts(CoordGrid.from_coords(3211, 3221, 0), 70000, 10, 1)
        world.updates.loc_anim(loc, 0x1234)
        world.remove_loc(3211, 3221, 0, 70000, 10, 1)
        world.place_loc(3201, 3206, 0, 1187, 10, 2)
        processor.compute_enclosed_buffers()
        session.cur_x += 8
        processor.process(session)
        self.assertEqual([op for op, _ in packets(session)[:7]], [112] * 7)
        self.assertEqual(packets(session)[7:], [
            (40, bytes.fromhex("d0d000096180a304162a")),
            (40, bytes.fromhex("c0c80007a94b00e10111700ecba9b4120b29cb")),
        ])
        processor.clear_enclosed_buffers()
        processor.clear_pending_zone_updates()
        for level in (1, 0):
            session.cur_level = level
            session.writer.reset_mock()
            processor.process(session)
            self.assertEqual([op for op, _ in packets(session) if op != 112], [] if level else [4])

    def test_variable_ops_and_invalid_enclosed_frames(self):
        for loc_id in (65535, 65536):
            prot, body = zones.build_loc_add_change(loc_id, 1, 2, 10, 1, ops={1: "Open", 3: "Look"})
            data = zones.ZonePartialEnclosedCacheBuffer.compute_zone([zones.ZoneProt(prot, body)])
            frames = list(zones.enclosed_scenery(bytes(3) + data + bytes.fromhex("0b29cb")))
            self.assertEqual(frames[1:], [(prot[0], body), (15, bytes.fromhex("29cb"))])
        for data in ("00", "000000ff", "0000000e00", "0000000762", "00000009618180"):
            with self.assertRaises(ValueError):
                list(zones.enclosed_scenery(bytes.fromhex(data)))

    async def test_browser_relay_decodes_enclosed_v3_v4_animation_and_delete(self):
        from net.browser_server import relay_ticks

        events = [
            (40, bytes.fromhex("d0d0000f12b48581763507")),
            (40, bytes.fromhex("c0c802096180a304352907a94b00e10111700ecba9b4120b29cb")),
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]
        native = SimpleNamespace(npc_build_base=(3152, 3152), receive=AsyncMock(side_effect=events))
        socket = SimpleNamespace(send=AsyncMock())
        await relay_ticks(socket, native)
        frames = json.loads(socket.send.await_args.args[0])["serverPackets"]
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
const client = new OsrsClient(), events = [];
for (const method of ["onLocAddChange", "onLocAnim", "onLocDel"])
    client[method] = (...args) => events.push([method, ...args]);
const frames = JSON.parse(process.argv[1]);
assert.equal(frames.length, 5);
for (const frame of frames) client.applyServerPacket(frame, 0, 1);
const tile = {x:3211, y:3221};
assert.deepEqual(events, [
    ["onLocAddChange",1187,tile,2,10,1,31],
    ["onLocAddChange",70000,tile,2,10,1,31],
    ["onLocAnim",tile,2,10,1,4660],
    ["onLocDel",tile,2,10,1],
]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(frames)],
                       check=True, cwd=Path(__file__).resolve().parents[1])
