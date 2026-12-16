import asyncio
from tests.movement_fixture import session_player
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from api.game_process.player.player_login_process import PlayerLoginProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_registry import PlayerRegistry


class CycleLoginTest(unittest.IsolatedAsyncioTestCase):
    async def test_admission_follows_logout_and_precedes_first_periodic_output(self):
        events = []
        leaving = session_player(username="leaving", slot_id=1,
                                  logged_in=True, fully_ready=True, writer=Mock())
        arriving = session_player(
            username="arriving", slot_id=2, logged_in=True, fully_ready=False,
            writer=Mock(is_closing=lambda: False), reader=Mock(at_eof=lambda: False),
            player_info_state=object(),
        )
        closed = SimpleNamespace(
            username="closed", slot_id=3, logged_in=True, fully_ready=False,
            writer=Mock(is_closing=lambda: True), player_info_state=object(),
        )
        players = {1: leaving, 2: arriving, 3: closed}
        registry = PlayerRegistry()
        registry.register(1, object())
        logout = PlayerLogoutProcess(players, registry)
        logout.queue_logout(leaving)
        bus = Mock()
        reader = AsyncMock()
        clock = MapClock(17)
        login = PlayerLoginProcess(clock, players, registry, bus, None, None, None,
                                   logout, None, reader)
        login._pending_logins.extend((arriving, closed))

        def engine_login(event, *, session, players):
            self.assertEqual(event, "session_engine_login")
            self.assertIs(session, arriving)
            self.assertEqual(session.current_map_clock, clock.cycle)
            self.assertNotIn(1, players)
            self.assertIsNone(registry.get_info(1))
            self.assertIs(registry.get_info(2), arriving.player_info_state)
            events.append(("login", cycle.map_clock.cycle))

        async def post_tick(active, tick, npc_updates):
            self.assertEqual(active, [arriving])
            events.append(("output", tick))

        bus.publish_unbound.side_effect = engine_login
        inputs = Mock()
        main = Mock(process=AsyncMock())
        cycle = GameCycle(clock, Mock(), Mock(), logout, inputs, main,
                          Mock(process=post_tick), players, login)
        await cycle.tick()
        await asyncio.sleep(0)

        self.assertEqual(events, [("login", 17), ("output", 18)])
        self.assertTrue(arriving.fully_ready)
        self.assertFalse(closed.fully_ready)
        self.assertFalse(closed.logged_in)
        self.assertIsNone(registry.get_info(3))
        inputs.process.assert_not_called()
        main.process.assert_not_awaited()
        reader.assert_awaited_once_with(arriving)
