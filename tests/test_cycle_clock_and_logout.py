import unittest
from tests.movement_fixture import session_player
from unittest.mock import AsyncMock, Mock

from api.instances.instance_manager import InstanceManager
from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from api.instances.hook.instance_tick_script import InstanceTickScript
from engine.events.event_bus import EventBus
from engine.plugin.scripts.script_context import script_context
from engine.process.player_logout_process import PlayerLogoutProcess


class CycleClockAndLogoutTest(unittest.IsolatedAsyncioTestCase):
    async def test_logout_precedes_clock_advance_and_observer_updates(self):
        events = []
        observer = session_player(
            username="observer", logged_in=True, fully_ready=True, slot_id=1)
        leaving = session_player(
            username="leaving", logged_in=True, fully_ready=True, slot_id=2,
            writer=Mock())
        players = {1: observer, 2: leaving}
        registry = Mock()
        logout = PlayerLogoutProcess(players, registry)
        registry.unregister.side_effect = lambda index: events.append(
            ("logout", index, cycle.map_clock.cycle))

        def player_input(session):
            events.append(("input", session.username, cycle.map_clock.cycle))
            if session is leaving:
                logout.queue_logout(session, reason="test")

        async def player_main(session):
            events.append(("player_main", session.username, cycle.map_clock.cycle))

        async def player_post_tick(active, tick, npc_updates):
            events.append(("player_post", [player.username for player in active], tick))

        cycle = GameCycle(
            MapClock(),
            npc_world=Mock(
                pre_tick=lambda tick: events.append(("npc_pre_tick", tick)),
                process_tick=lambda: events.append(("npc", cycle.map_clock.cycle)),
            ),
            loc_world=Mock(process_reverts=lambda tick, active: events.append(
                ("world_post", tick))),
            logout_process=logout,
            input_process=Mock(process=player_input),
            main_process=Mock(process=player_main),
            post_tick_process=Mock(process=player_post_tick),
            players=players,
        )
        await cycle.tick()
        await cycle.tick()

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

    async def test_due_instance_controller_runs_after_npc_main_before_player_main(self):
        events = []
        player = session_player(logged_in=True, fully_ready=True)
        npc_world = Mock(process_tick=lambda: events.append(("npc", cycle.map_clock.cycle)))

        async def player_main(session):
            events.append(("player", cycle.map_clock.cycle))

        cycle = GameCycle(
            MapClock(),
            npc_world, Mock(), Mock(), Mock(), Mock(process=player_main),
            Mock(process=AsyncMock()), {1: player},
        )
        cycle.bus = EventBus()
        manager = InstanceManager(Mock(), {1: player}, cycle.bus, cycle.map_clock,
                                  npc_world, Mock(), Mock(), Mock())
        InstanceTickScript(cycle.map_clock, manager).startup(script_context(cycle.bus))
        expiring_instance = Mock()
        expiring_instance.is_expired.side_effect = lambda tick: tick == 1
        expiring_instance.occupants = set()
        manager.sessions[1] = expiring_instance
        manager._enter_coord = Mock(return_value=(3200, 3200, 0))

        def destroy(instance):
            self.assertIs(instance, expiring_instance)
            events.append(("expire", cycle.map_clock.cycle))
            del manager.sessions[1]

        manager.destroy = destroy
        manager.schedule(1, lambda: events.append(("callback", cycle.map_clock.cycle)))
        for _ in range(3):
            await cycle.tick()

        self.assertEqual(events, [
            ("npc", 0), ("player", 0), ("expire", 1),
            ("npc", 1), ("callback", 1), ("player", 1),
            ("npc", 2), ("player", 2),
        ])
