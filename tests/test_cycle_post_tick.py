from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from engine.events.event_bus import EventBus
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
        player_post = PlayerPostTickProcess(npc_world, zone_updates, registry, Mock(), bus)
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
