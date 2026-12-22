from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from api.npc.npc_info import NpcInfoState
from engine.game.npc_world import NpcWorld
from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry
from net.protocol_defs_r243 import ServerProt
from engine.game_cycle import GameCycle
from engine.process.player_post_tick_process import PlayerPostTickProcess


class CyclePostTickTest(unittest.IsolatedAsyncioTestCase):
    def test_failed_rebuild_removes_stale_player_before_next_logout_phase(self):
        registry = PlayerRegistry()
        players = {}
        for index in (1, 2, 3):
            info = PlayerInfoState(index, str(index), registry)
            registry.register(index, info)
            players[index] = SimpleNamespace(
                logged_in=True, player_index=index, username=str(index), player_info_state=info,
                cur_x=3200, cur_z=3200, cur_level=0, running=False,
                build_center_x=3200, build_center_z=3200,
            )
        logout = PlayerLogoutProcess(players, registry)
        area = Mock()
        post = PlayerPostTickProcess(Mock(), registry, logout, area)
        observer, failed, newcomer = players.values()
        post.update_protocol_info([observer, failed])
        observer.player_info_state.encode_tick()
        self.assertIn(2, observer.player_info_state._high_res_set)
        post.clean_up_pending_updates([observer, failed])
        registry.post_update()

        area.process.side_effect = [ValueError("rebuild"), None, None]
        with self.assertLogs("rsprox.posttick", "ERROR"):
            post.update_protocol_info([failed, observer, newcomer])
        self.assertEqual(failed._logout_reason, "build_area_error")
        self.assertIs(registry.get_info(2), failed.player_info_state)
        for session in (observer, newcomer):
            session.player_info_state.encode_tick()
            self.assertEqual(session.player_info_state._high_res_set, {1, 3})

    async def test_cleanup_failure_does_not_strand_other_masks_zones_or_deltas(self):
        failed, healthy = Mock(), Mock()
        failed.player_info_state.clear_pending.side_effect = ValueError("cleanup")
        post = PlayerPostTickProcess(Mock(), Mock(), Mock(), Mock())
        post.update_protocol_info = Mock()
        post.process_post_tick = AsyncMock()
        with self.assertLogs("rsprox.posttick", "ERROR"):
            await post.process([failed, healthy], 1, None)
        post.logout_process.queue_logout.assert_called_once_with(failed, reason="player_cleanup_error")
        healthy.player_info_state.clear_pending.assert_called_once_with()
        post.zone_processor.clear_pending_zone_updates.assert_called_once_with()
        post.player_registry.post_update.assert_called_once_with()

    async def test_world_durations_and_protocol_updates_follow_cycle_boundaries(self):
        calls = []
        bus = EventBus()
        for event in ("start_cycle", "late_cycle", "update_info", "end_cycle"):
            bus.subscribe_unbound(
                event, lambda tick, event=event: calls.append((event, tick)))

        player = SimpleNamespace(logged_in=True, fully_ready=True, username="observer")
        player.player_info_state = Mock(
            clear_pending=lambda: calls.append("player_cleanup"))
        player.writer = Mock()
        player.packet_writer = Mock()
        player.writer.transport.get_write_buffer_size.return_value = 0
        npc_world = Mock(
            prepare_updates=lambda views: calls.append("prepare_npcs"),
            post_tick=lambda: calls.append("npc_cleanup"),
        )
        zone_updates = Mock(
            process=lambda session: calls.append("zone_output"),
            clear_pending_zone_updates=lambda: calls.append("zone_cleanup"),
        )
        registry = Mock(post_update=lambda: calls.append("registry_cleanup"))
        player_post = PlayerPostTickProcess(zone_updates, registry, Mock(), Mock(), bus)
        player_post.update_protocol_info = Mock(side_effect=lambda active: calls.append(
            "prepare_protocol"))

        async def encode(session, tick, npc_updates):
            self.assertIs(session, player)
            calls.append(("actor_output", tick))

        player_post._encode_player = encode
        cycle = GameCycle(
            npc_world,
            Mock(process_reverts=lambda tick, active: calls.append(("loc_expiry", tick))),
            Mock(), Mock(), Mock(process=AsyncMock()), player_post, {1: player},
            bus=bus,
        )
        grounds = Mock(tick=lambda tick, active: calls.append(("obj_expiry", tick)))
        with patch("engine.process.world_post_tick_process.get_ground_objs",
                   return_value=grounds):
            await cycle.run_cycle()

        self.assertEqual(calls, [
            ("start_cycle", 0), ("late_cycle", 1),
            "prepare_npcs", "npc_cleanup", ("loc_expiry", 1), ("obj_expiry", 1),
            "prepare_protocol", ("update_info", 1),
            ("actor_output", 1), "zone_output",
            "player_cleanup", "zone_cleanup", "registry_cleanup",
            ("end_cycle", 1),
        ])

    async def test_build_area_rebuild_precedes_actor_output_and_current_zone_replay(self):
        x, z = 3240, 3200
        output = Mock()
        player = SimpleNamespace(
            logged_in=True, fully_ready=True, username="observer", player_index=1,
            cur_x=x - 1, cur_z=z, cur_level=0, running=False, ticks_sent=0,
            build_center_x=3200, build_center_z=z,
            last_processed_zone=(x >> 3, z >> 3, 0),
            visible_zone_keys={(x >> 3, z >> 3, 0)},
            player_info_state=output.player_info, npc_info_state=output.npc_tracking,
            writer=output.writer, packet_writer=Mock(),
        )
        player.writer.transport.get_write_buffer_size.return_value = 0
        def encode_packet(prot, payload, **kwargs):
            return b"tick-end" if prot == ServerProt.SERVER_TICK_END else b"rebuild"

        player.packet_writer.send_raw.side_effect = encode_packet

        loc_world = LocWorld(Mock(), {})
        loc_world.schedule_revert(
            (x, z, 0), lambda players: loc_world._changes.update({
                (x, z, 0, 2): {"id": 42, "shape": 10, "angle": 0},
            }), ticks=1, tiles=((x, z),),
        )
        zone_updates = PlayerZoneUpdateProcessor(loc_world)
        registry = Mock()
        npc_world = Mock()
        players = {1: player}
        logout = PlayerLogoutProcess(players, registry)
        map_loader = Mock()
        player_post = PlayerPostTickProcess(
            zone_updates, registry, logout, PlayerBuildAreaProcessor(map_loader),
        )

        async def main(session, tick):
            session.cur_x += 1
            self.assertEqual(session.build_center_x, 3200)

        def actors(session, world, root_x, root_z, level, *, pending):
            self.assertEqual((session.build_center_x, session.build_center_z), (x, z))
            session.npc_info_state.reset.assert_called_once_with()
            self.assertFalse(session.visible_zone_keys)
            return b"npc"

        cycle = GameCycle(
            npc_world, loc_world, logout, Mock(), Mock(process=main),
            player_post, players,
        )
        post_tick = "engine.process.player_post_tick_process"
        with (
            patch(f"{post_tick}.encode_npc_info_for", side_effect=actors),
            patch(f"{post_tick}.build_tick_packets", return_value=b"actors") as build_tick,
            patch(f"{post_tick}.build_worldentity_packets"),
            patch("engine.game.loc_world._send_zone_reset_to", output.zone_reset),
            patch("engine.game.loc_world._send_loc_add_to", output.loc_replay),
        ):
            await cycle.run_cycle()

        self.assertFalse(build_tick.call_args.kwargs["include_tick_end"])
        self.assertEqual([entry.args[0] for entry in player.packet_writer.send_raw.call_args_list],
                         [ServerProt.REBUILD_NORMAL_V3, ServerProt.SERVER_TICK_END])
        map_loader.load_area.assert_called_once_with(x, z, radius=80)
        self.assertEqual(player.ticks_sent, 1)
        calls = output.mock_calls
        self.assertLess(calls.index(call.writer.write(b"rebuild")),
                        calls.index(call.player_info.prepare_tick()))
        self.assertLess(calls.index(call.writer.write(b"actors")),
                        calls.index(call.zone_reset(player, x, z, 0)))
        output.loc_replay.assert_called_once_with(player, 42, x, z, 0, 10, 0)
        self.assertLess(calls.index(call.zone_reset(player, x, z, 0)),
                        calls.index(call.loc_replay(player, 42, x, z, 0, 10, 0)))
        self.assertLess(calls.index(call.loc_replay(player, 42, x, z, 0, 10, 0)),
                        calls.index(call.writer.write(b"tick-end")))

    async def test_observers_share_prepared_npc_updates_for_one_cycle(self):
        x, z = 3200, 3200
        world = NpcWorld()
        world.spawn(42, x, z, 0, stationary=True)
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
            state.encode_tick(x, z, 0, world)
            return state

        expected = tracker().encode_tick(x, z, 0, world)
        players = {}
        for index in (1, 2):
            writer = Mock()
            writer.transport.get_write_buffer_size.return_value = 0
            players[index] = SimpleNamespace(
                username=f"observer{index}", logged_in=True, fully_ready=True, player_index=index,
                cur_x=x, cur_z=z, cur_level=0, running=False, ticks_sent=0,
                build_center_x=x, build_center_z=z, player_info_state=Mock(),
                npc_info_state=tracker(), writer=writer, packet_writer=Mock(),
            )

        post = PlayerPostTickProcess(Mock(), Mock(), Mock(), Mock())
        cycle = GameCycle(world, Mock(), Mock(), Mock(), Mock(process=AsyncMock()), post, players)
        packets = []

        def build_packets(*args, npc_info, **kwargs):
            packets.append(npc_info)
            self.assertIsNone(npc.anim_id)
            self.assertFalse(npc.hitsplats)
            self.assertEqual(npc.anim_priority, 0)
            return b"actors"

        with (
            patch("engine.process.player_post_tick_process.build_tick_packets",
                  side_effect=build_packets),
            patch("engine.process.player_post_tick_process.build_worldentity_packets"),
        ):
            await cycle.run_cycle()
            self.assertEqual(packets, [expected, expected])
            idle = tracker().encode_tick(x, z, 0, world)
            self.assertNotEqual(idle, expected)
            await cycle.run_cycle()

        self.assertEqual(packets, [expected, expected, idle, idle])
