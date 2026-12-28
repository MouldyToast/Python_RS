from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.instances.instance_manager import InstanceManager
from api.instances.instance_session import InstanceSession
from api.instances.instance_settings import InstanceSettings
from engine.events.event_bus import EventBus
from engine.game.npc_world import NpcWorld
from engine.game.player_queue import cancel_action, delay, queue_action, set_timer
from engine.game_cycle import GameCycle
from engine.process.player_logout_process import PlayerLogoutProcess


class CycleClockAndLogoutTest(unittest.IsolatedAsyncioTestCase):
    async def test_world_callbacks_run_before_input_and_defer_nested_work(self):
        events = []
        world = NpcWorld()
        bus = EventBus()
        bus.subscribe_unbound("start_cycle", lambda tick: events.append(("start", tick)))
        player = SimpleNamespace(logged_in=True, fully_ready=True, cur_x=3200, cur_z=3200, cur_level=0,
                                 npc_info_state=None)
        cycle = GameCycle(
            world, Mock(), Mock(),
            Mock(process=lambda _: events.append(("input", world.tick))),
            Mock(process=AsyncMock()), Mock(process=AsyncMock()), {1: player}, bus=bus,
        )

        def first(owner):
            events.append(("first", owner.tick))
            cancel_action(owner, "cancelled")
            queue_action(owner, 1, lambda w: events.append(("nested", w.tick)))
            raise ValueError("failed callback")

        queue_action(world, 1, first)
        queue_action(world, 1, lambda w: events.append(("cancelled", w.tick)), key="cancelled")
        queue_action(world, 1, lambda w: events.append(("second", w.tick)))
        queue_action(world, 2, lambda w: events.append(("later", w.tick)))
        with self.assertLogs("rsprox.player_queue", level="ERROR"):
            await cycle.run_cycle()
        await cycle.run_cycle()
        self.assertEqual(events, [
            ("start", 0), ("first", 0), ("second", 0), ("input", 0),
            ("start", 1), ("later", 1), ("nested", 1), ("input", 1),
        ])
        self.assertFalse(world._action_queue)

    def test_world_main_only_advances_relative_callbacks(self):
        world = NpcWorld()
        delay(world, 2)
        set_timer(world, "timer", 2, Mock())
        callback = Mock()
        queue_action(world, 1, callback)
        world.process_world_main(7)
        callback.assert_called_once_with(world)
        self.assertEqual(world._delay_ticks, 2)
        self.assertEqual(world._timers["timer"].remaining, 2)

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
                process_world_main=lambda tick: events.append(("world_main", tick)),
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
            ("world_main", 0),
            ("input", "observer", 0),
            ("input", "leaving", 0),
            ("npc", 0),
            ("player_main", "observer", 0),
            ("logout", 2, 0),
            ("world_post", 1),
            ("player_post", ["observer"], 1),
            ("world_main", 1),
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
        manager = InstanceManager(cycle)
        room = InstanceSession(1, "owner", "fixture", InstanceSettings("fixture", grace_ticks=0))
        room.enter_grace(0)
        manager.destroy = Mock(side_effect=[ValueError("deadline"), None])
        manager.sessions[1] = room
        with patch.object(cycle.world, "instance_manager", manager):
            with self.assertLogs("rsprox.instances.manager", level="ERROR"):
                await cycle.run_cycle()
            main.assert_awaited_once_with(player, 0)
            await cycle.run_cycle()
        self.assertEqual(manager.destroy.call_count, 2)
        manager.destroy.assert_called_with(room)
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
        manager = InstanceManager(cycle)
        expiring_instance = InstanceSession(1, "owner", "fixture", InstanceSettings("fixture", grace_ticks=1))
        expiring_instance.enter_grace(0)
        manager.sessions[1] = expiring_instance

        def destroy(instance):
            self.assertIs(instance, expiring_instance)
            events.append(("expire", cycle.tick))
            del manager.sessions[1]

        manager.destroy = destroy
        manager.schedule(1, lambda: events.append(("callback", cycle.tick)))
        with patch.object(cycle.world, "instance_manager", manager):
            for _ in range(3):
                await cycle.run_cycle()

        self.assertEqual(events, [
            ("npc", 0), ("player", 0),
            ("npc", 1), ("callback", 1), ("expire", 1), ("player", 1),
            ("npc", 2), ("player", 2),
        ])
