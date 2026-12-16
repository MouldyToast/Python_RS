import unittest
from tests.movement_fixture import session_player
from unittest.mock import AsyncMock, Mock, call, patch

from api.npc.npc_info import NpcInfoState
from engine.map.zone.zone_key import ZoneKey
from engine.game.npc_world import NpcWorld
from engine.events.event_bus import EventBus
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc_world import LocWorld
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_logout_process import PlayerLogoutProcess
from tests.zone_fixture import zone_processor
from net.protocol_defs_r243 import ServerProt
from api.game_process.game_lifecycle import GameLifecycle
from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from api.game_process.player.player_post_tick_process import PlayerPostTickProcess


class CyclePostTickTest(unittest.IsolatedAsyncioTestCase):
    async def test_world_durations_and_protocol_updates_follow_cycle_boundaries(self):
        calls = []
        bus = EventBus()
        clock = MapClock()
        for event, label in ((GameLifecycle.StartCycle, "start_cycle"),
                             (GameLifecycle.LateCycle, "late_cycle"),
                             (GameLifecycle.UpdateInfo, "update_info"),
                             (GameLifecycle.EndCycle, "end_cycle")):
            bus.subscribe_unbound(event, lambda _, label=label: calls.append((label, clock.cycle)))

        player = session_player(logged_in=True, fully_ready=True, username="observer")
        player.player_info_state = Mock(
            clear_pending=lambda: calls.append("player_cleanup"))
        player.writer = Mock()
        player.packet_writer = Mock()
        player.writer.transport.get_write_buffer_size.return_value = 0
        npc_world = Mock(
            prepare_updates=lambda: calls.append("prepare_npcs"),
            post_tick=lambda: calls.append("npc_cleanup"),
        )
        zone_updates = Mock(
            compute_enclosed_buffers=lambda: calls.append("freeze"),
            process=lambda session: calls.append("zone_output"),
            clear_enclosed_buffers=lambda: calls.append("release"),
            clear_pending_zone_updates=lambda: calls.append("zone_cleanup"),
        )
        registry = Mock(post_update=lambda: calls.append("registry_cleanup"))
        player.player = object()
        hook = Mock(on_post_tick=lambda entity: calls.append(("hook", entity)))
        player_post = PlayerPostTickProcess(zone_updates, registry, Mock(), Mock(), bus, post_tick_hooks=(hook,))
        player_post.update_protocol_info = Mock(side_effect=lambda active: calls.append(
            "prepare_protocol"))

        async def encode(session, tick, npc_updates):
            self.assertIs(session, player)
            calls.append(("actor_output", tick))

        player_post._encode_player = encode
        cycle = GameCycle(
            clock,
            npc_world,
            Mock(process_reverts=lambda tick, active: calls.append(("loc_expiry", tick))),
            Mock(), Mock(), Mock(process=AsyncMock()), player_post, {1: player},
            bus=bus,
        )
        grounds = Mock(tick=lambda tick, active: calls.append(("obj_expiry", tick)))
        with patch("engine.process.world_post_tick_process.get_ground_objs",
                   return_value=grounds):
            await cycle.tick()

        self.assertEqual(calls, [
            ("start_cycle", 0), ("late_cycle", 1),
            "prepare_npcs", "npc_cleanup", ("loc_expiry", 1), ("obj_expiry", 1),
            "prepare_protocol", ("update_info", 1), ("hook", player.player), "freeze",
            ("actor_output", 1), "zone_output",
            "player_cleanup", "release", "zone_cleanup", "registry_cleanup",
            ("end_cycle", 1),
        ])

    async def test_build_area_rebuild_precedes_actor_output_and_current_zone_replay(self):
        x, z = 3240, 3200
        output = Mock()
        player = session_player(
            player=object(), logged_in=True, fully_ready=True, username="observer", slot_id=1,
            cur_x=x - 1, cur_z=z, cur_level=0, running=False, ticks_sent=0,
            build_center_x=3200, build_center_z=z,
            last_processed_zone=ZoneKey.from_absolute(x, z, 0),
            visible_zone_keys=[ZoneKey.from_absolute(x, z, 0).packed],
            player_info_state=output.player_info, npc_info_state=output.npc_tracking,
            writer=output.writer, packet_writer=Mock(),
        )
        player.writer.transport.get_write_buffer_size.return_value = 0
        def encode_packet(prot, payload, **kwargs):
            return b"tick-end" if prot == ServerProt.SERVER_TICK_END else b"rebuild"

        player.packet_writer.send_raw.side_effect = encode_packet

        loc_world = LocWorld(Mock(), {}, updates=ZoneUpdateMap())
        loc_world.schedule_revert(
            (x, z, 0), lambda players: loc_world.loc_add(x, z, 0, 42, 10, 0), ticks=1,
        )
        zone_updates = zone_processor(loc_world)
        registry = Mock()
        npc_world = Mock()
        players = {1: player}
        logout = PlayerLogoutProcess(players, registry)
        map_loader = Mock()
        player_post = PlayerPostTickProcess(
            zone_updates, registry, logout, PlayerBuildAreaProcessor(map_loader, Mock()), post_tick_hooks=(),
        )

        async def main(session):
            session.cur_x += 1
            self.assertEqual(session.build_center_x, 3200)

        def actors(session, world, root_x, root_z, level, *, pending):
            self.assertEqual((session.build_center_x, session.build_center_z), (x, z))
            session.npc_info_state.reset.assert_called_once_with()
            self.assertFalse(session.visible_zone_keys)
            return b"npc"

        cycle = GameCycle(
            MapClock(),
            npc_world, loc_world, logout, Mock(), Mock(process=main),
            player_post, players,
        )
        post_tick = "api.game_process.player.player_post_tick_process"
        with (
            patch(f"{post_tick}.encode_npc_info_for", side_effect=actors),
            patch(f"{post_tick}.build_tick_packets", return_value=b"actors") as build_tick,
            patch(f"{post_tick}.build_worldentity_packets"),
            patch.object(zone_updates, "_send_zone_reset", output.zone_reset),
            patch("api.game_process.player.player_zone_update_processor.send", output.loc_replay),
        ):
            await cycle.tick()

        self.assertFalse(build_tick.call_args.kwargs["include_tick_end"])
        self.assertEqual([entry.args[0] for entry in player.packet_writer.send_raw.call_args_list],
                         [ServerProt.REBUILD_NORMAL_V3, ServerProt.SERVER_TICK_END])
        map_loader.load_area.assert_called_once_with(x, z, radius=80)
        self.assertEqual(player.ticks_sent, 1)
        calls = output.mock_calls
        self.assertLess(calls.index(call.writer.write(b"rebuild")),
                        calls.index(call.player_info.prepare_tick()))
        self.assertLess(calls.index(call.writer.write(b"actors")),
                        calls.index(call.zone_reset(player, ZoneKey.from_absolute(x, z, 0))))
        output.loc_replay.assert_called_once_with(player, (4, -2), bytes.fromhex("61802a000028"), "ZONE_PERSISTENT_LOC")
        self.assertLess(calls.index(call.zone_reset(player, ZoneKey.from_absolute(x, z, 0))),
                        calls.index(call.loc_replay(player, (4, -2), bytes.fromhex("61802a000028"), "ZONE_PERSISTENT_LOC")))
        self.assertLess(calls.index(call.loc_replay(player, (4, -2), bytes.fromhex("61802a000028"), "ZONE_PERSISTENT_LOC")),
                        calls.index(call.writer.write(b"tick-end")))

    async def test_observers_share_prepared_npc_updates_for_one_cycle(self):
        x, z = 3200, 3200
        world = NpcWorld()
        world._spawn(42, x, z, 0, stationary=True)
        npc = world.get(1)
        world.step_npc(npc, 1, 0)
        npc.visible_ops = 31
        npc.say_text = "Hello"
        npc.face_index = 1
        npc.anim_id = 10
        npc.anim_delay = 2
        npc.anim_priority = 2
        npc.hitsplats.append((1, 5, 0))
        npc.headbar = (0, 25)

        def tracker():
            state = NpcInfoState()
            state.high_res.append(npc.slot_id)
            return state

        expected = tracker().encode_tick(x, z, 0, world.prepare_updates())
        players = {}
        for index in (1, 2):
            writer = Mock()
            writer.transport.get_write_buffer_size.return_value = 0
            players[index] = session_player(
                player=object(), username=f"observer{index}", logged_in=True, fully_ready=True, slot_id=index,
                cur_x=x, cur_z=z, cur_level=0, running=False, ticks_sent=0,
                build_center_x=x, build_center_z=z, player_info_state=Mock(),
                npc_info_state=tracker(), writer=writer, packet_writer=Mock(),
            )

        post = PlayerPostTickProcess(Mock(), Mock(), Mock(), Mock(), post_tick_hooks=())
        cycle = GameCycle(MapClock(), world, Mock(), Mock(), Mock(), Mock(process=AsyncMock()), post, players)
        packets = []

        def build_packets(*args, npc_info, **kwargs):
            packets.append(npc_info)
            self.assertIsNone(npc.anim_id)
            self.assertFalse(npc.hitsplats)
            self.assertEqual(npc.anim_priority, 0)
            return b"actors"

        with (
            patch("api.game_process.player.player_post_tick_process.build_tick_packets",
                  side_effect=build_packets),
            patch("api.game_process.player.player_post_tick_process.build_worldentity_packets"),
        ):
            await cycle.tick()
            self.assertEqual(packets, [expected, expected])
            idle = tracker().encode_tick(x, z, 0, world.prepare_updates())
            self.assertNotEqual(idle, expected)
            await cycle.tick()

        self.assertEqual(packets, [expected, expected, idle, idle])
