from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from engine.game_cycle import GameCycle
from engine.process.player_logout_process import PlayerLogoutProcess


class CycleClockAndLogoutTest(unittest.IsolatedAsyncioTestCase):
    async def test_logout_precedes_clock_advance_and_observer_updates(self):
        events = []
        observer = SimpleNamespace(
            username="observer", logged_in=True, fully_ready=True, player_index=1)
        leaving = SimpleNamespace(
            username="leaving", logged_in=True, fully_ready=True, player_index=2,
            writer=Mock())
        players = {1: observer, 2: leaving}
        registry = Mock()
        logout = PlayerLogoutProcess(players, registry)
        registry.unregister.side_effect = lambda index: events.append(
            ("logout", index, cycle.tick))

        def player_input(session):
            events.append(("input", session.username, cycle.tick))
            if session is leaving:
                logout.queue_logout(session, reason="test")

        async def player_main(session, tick):
            events.append(("player_main", session.username, tick))

        async def player_post_tick(active, tick, npc_updates):
            events.append(("player_post", [player.username for player in active], tick))

        cycle = GameCycle(
            npc_world=Mock(
                pre_tick=lambda tick: events.append(("npc_pre_tick", tick)),
                process_tick=lambda: events.append(("npc", cycle.tick)),
            ),
            loc_world=Mock(process_reverts=lambda tick, active: events.append(
                ("world_post", tick))),
            logout_process=logout,
            input_process=Mock(process=player_input),
            main_process=Mock(process=player_main),
            post_tick_process=Mock(process=player_post_tick),
            players=players,
        )
        await cycle.run_cycle()
        await cycle.run_cycle()

        self.assertEqual(events, [
            ("npc_pre_tick", 0),
            ("input", "observer", 0),
            ("input", "leaving", 0),
            ("npc", 0),
            ("player_main", "observer", 0),
            ("logout", 2, 0),
            ("world_post", 1),
            ("player_post", ["observer"], 1),
            ("npc_pre_tick", 1),
            ("input", "observer", 1),
            ("npc", 1),
            ("player_main", "observer", 1),
            ("world_post", 2),
            ("player_post", ["observer"], 2),
        ])
        self.assertEqual(players, {1: observer})
        leaving.writer.close.assert_called_once()
