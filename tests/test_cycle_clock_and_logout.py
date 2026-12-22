from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.instances.instance_manager import InstanceManager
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
                process_tick=lambda players, pending: events.append(("npc", cycle.tick)),
            ),
            loc_world=Mock(process_reverts=lambda tick, active: events.append(
                ("world_post", tick))),
            logout_process=logout,
            input_process=Mock(process=player_input),
            main_process=Mock(process=player_main),
            post_tick_process=Mock(process=player_post_tick),
            players=players,
        )
        with patch.object(cycle.player_shuffle._random, "shuffle"):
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

    async def test_failed_expiry_check_still_runs_player_main_and_retries(self):
        player = SimpleNamespace(logged_in=True, fully_ready=True)
        main = AsyncMock()
        cycle = GameCycle(Mock(), Mock(), Mock(), Mock(), Mock(process=main),
                          Mock(process=AsyncMock()), {1: player})
        manager = InstanceManager(Mock(), cycle)
        room = Mock(id=1, occupants=set())
        room.is_expired.side_effect = [ValueError("deadline"), False]
        manager.sessions[1] = room
        with patch("engine.process.controller_main_process.get_instance_manager",
                   return_value=manager):
            with self.assertLogs("rsprox.instances.manager", level="ERROR"):
                await cycle.run_cycle()
            main.assert_awaited_once_with(player, 0)
            await cycle.run_cycle()
        self.assertEqual(room.is_expired.call_count, 2)
        main.assert_awaited_with(player, 1)

    async def test_due_instance_controller_runs_after_npc_main_before_player_main(self):
        events = []
        player = SimpleNamespace(logged_in=True, fully_ready=True)
        npc_world = Mock(process_tick=lambda players, pending: events.append(("npc", cycle.tick)))

        async def player_main(session, tick):
            events.append(("player", tick))

        cycle = GameCycle(
            npc_world, Mock(), Mock(), Mock(), Mock(process=player_main),
            Mock(process=AsyncMock()), {1: player},
        )
        manager = InstanceManager(Mock(), cycle)
        expiring_instance = Mock()
        expiring_instance.is_expired.side_effect = lambda tick: tick == 1
        expiring_instance.occupants = set()
        manager.sessions[1] = expiring_instance
        manager._enter_coord = Mock(return_value=(3200, 3200, 0))

        def destroy(instance):
            self.assertIs(instance, expiring_instance)
            events.append(("expire", cycle.tick))
            del manager.sessions[1]

        manager.destroy = destroy
        manager.schedule(1, lambda: events.append(("callback", cycle.tick)))
        with patch("engine.process.controller_main_process.get_instance_manager",
                   return_value=manager):
            for _ in range(3):
                await cycle.run_cycle()

        self.assertEqual(events, [
            ("npc", 0), ("player", 0),
            ("npc", 1), ("callback", 1), ("expire", 1), ("player", 1),
            ("npc", 2), ("player", 2),
        ])
