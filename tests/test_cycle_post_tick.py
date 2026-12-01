from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from net.protocol_defs_r243 import ServerProt
from engine.game_cycle import GameCycle
from engine.process.player_post_tick_process import PlayerPostTickProcess


class CyclePostTickTest(unittest.IsolatedAsyncioTestCase):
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
        player.writer.transport.get_write_buffer_size.return_value = 0
        npc_world = Mock(post_tick=lambda: calls.append("npc_cleanup"))
        zone_updates = Mock(
            process=lambda session: calls.append("zone_output"),
            clear_pending_zone_updates=lambda: calls.append("zone_cleanup"),
        )
        registry = Mock(post_update=lambda: calls.append("registry_cleanup"))
        player_post = PlayerPostTickProcess(npc_world, zone_updates, registry, Mock(), Mock(), bus)
        player_post.update_protocol_info = Mock(side_effect=lambda active: calls.append(
            "prepare_protocol"))

        async def encode(session, tick):
            self.assertIs(session, player)
            calls.append(("actor_output", tick))

        player_post._encode_player = encode
        cycle = GameCycle(
            npc_world,
            Mock(process_reverts=lambda tick, active: calls.append(("loc_expiry", tick))),
            Mock(), Mock(), Mock(process=AsyncMock()), player_post, {1: player},
            bus=bus,
        )
        grounds = Mock(tick=lambda tick: calls.append(("obj_expiry", tick)))
        with patch("engine.process.world_post_tick_process.get_ground_objs",
                   return_value=grounds):
            await cycle.run_cycle()

        self.assertEqual(calls, [
            ("start_cycle", 0), ("late_cycle", 1),
            ("loc_expiry", 1), ("obj_expiry", 1),
            "prepare_protocol", ("update_info", 1),
            ("actor_output", 1), "zone_output",
            "player_cleanup", "npc_cleanup", "zone_cleanup", "registry_cleanup",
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
        player.packet_writer.send_raw.return_value = b"rebuild"

        loc_world = LocWorld(Mock(), {})
        loc_world.schedule_revert(
            (x, z, 0), lambda players: loc_world._changes.update({
                (x, z, 0, 2): {"id": 42, "shape": 10, "angle": 0},
            }), ticks=1,
        )
        zone_updates = PlayerZoneUpdateProcessor(loc_world)
        registry = Mock()
        npc_world = Mock()
        players = {1: player}
        logout = PlayerLogoutProcess(players, registry)
        map_loader = Mock()
        player_post = PlayerPostTickProcess(
            npc_world, zone_updates, registry, logout, PlayerBuildAreaProcessor(map_loader),
        )

        async def main(session, tick):
            session.cur_x += 1
            self.assertEqual(session.build_center_x, 3200)

        def actors(session, world, root_x, root_z, level):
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
            patch(f"{post_tick}.build_tick_packets", return_value=b"actors"),
            patch(f"{post_tick}.build_worldentity_packets"),
            patch("engine.game.loc_world._send_zone_reset_to", output.zone_reset),
            patch("engine.game.loc_world._send_loc_add_to", output.loc_replay),
        ):
            await cycle.run_cycle()

        player.packet_writer.send_raw.assert_called_once()
        self.assertEqual(player.packet_writer.send_raw.call_args.args[0],
                         ServerProt.REBUILD_NORMAL_V2)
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
