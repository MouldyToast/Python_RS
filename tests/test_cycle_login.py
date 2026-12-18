import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from engine.game_cycle import GameCycle
from engine.process.player_login_process import PlayerLoginProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_registry import PlayerRegistry


class CycleLoginTest(unittest.IsolatedAsyncioTestCase):
    async def test_reconnect_saves_once_before_reload_even_if_rebuild_disconnects(self):
        leaving = SimpleNamespace(username="same", player_index=1, logged_in=True,
                                  fully_ready=True, writer=Mock())
        arriving = SimpleNamespace(username="same", player_index=2, logged_in=True,
                                   fully_ready=False, rebuild_sent=False, writer=Mock())
        players = {1: leaving}
        registry = Mock()
        accounts = Mock()
        accounts.save.return_value = True
        accounts.load.return_value = None
        logout = PlayerLogoutProcess(players, registry, accounts)
        logout.queue_logout(leaving, reason="logout")
        login = PlayerLoginProcess(players, registry, Mock(), None, None, None, None,
                                   logout, AsyncMock(side_effect=ConnectionResetError), None, accounts)
        with self.assertRaises(ConnectionResetError):
            await login.add_player(arriving)
        logout.queue_logout(arriving, reason="login_setup_failed")
        logout.process()
        self.assertEqual([name for name, _, _ in accounts.method_calls], ["save", "load"])
        accounts.save.assert_called_once_with(leaving)
        self.assertFalse(players)

    async def test_admission_follows_logout_and_precedes_first_periodic_output(self):
        events = []
        leaving = SimpleNamespace(username="leaving", player_index=1,
                                  logged_in=True, fully_ready=True, writer=Mock())
        arriving = SimpleNamespace(
            username="arriving", player_index=2, logged_in=True, fully_ready=False,
            writer=Mock(is_closing=lambda: False), reader=Mock(at_eof=lambda: False),
            player_info_state=object(),
        )
        closed = SimpleNamespace(
            username="closed", player_index=3, logged_in=True, fully_ready=False,
            writer=Mock(is_closing=lambda: True), player_info_state=object(),
        )
        players = {1: leaving, 2: arriving, 3: closed}
        registry = PlayerRegistry()
        registry.register(1, object())
        logout = PlayerLogoutProcess(players, registry)
        logout.queue_logout(leaving)
        bus = Mock()
        reader = AsyncMock()
        login = PlayerLoginProcess(players, registry, bus, None, None, None, None,
                                   logout, None, reader)
        login._pending_logins.extend((arriving, closed))

        def engine_login(event, *, session, players):
            self.assertEqual(event, "session_engine_login")
            self.assertIs(session, arriving)
            self.assertNotIn(1, players)
            self.assertIsNone(registry.get_info(1))
            self.assertIs(registry.get_info(2), arriving.player_info_state)
            events.append(("login", cycle.tick))

        async def post_tick(active, tick, npc_updates):
            self.assertEqual(active, [arriving])
            events.append(("output", tick))

        bus.publish_unbound.side_effect = engine_login
        inputs = Mock()
        main = Mock(process=AsyncMock())
        cycle = GameCycle(Mock(), Mock(), logout, inputs, main,
                          Mock(process=post_tick), players, login)
        await cycle.run_cycle()
        await asyncio.sleep(0)

        self.assertEqual(events, [("login", 0), ("output", 1)])
        self.assertTrue(arriving.fully_ready)
        self.assertFalse(closed.fully_ready)
        self.assertFalse(closed.logged_in)
        self.assertIsNone(registry.get_info(3))
        inputs.process.assert_not_called()
        main.process.assert_not_awaited()
        reader.assert_awaited_once_with(arriving)
