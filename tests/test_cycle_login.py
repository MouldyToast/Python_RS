import asyncio
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock

from api.account.character.character_repository import CharacterRepository
from api.account.loader.account_loader import AccountLoader
from api.account.saver.account_saving_service import AccountSavingService
from api.combat.combat_commons.types import CombatState
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv
from game_server import OsrsServer
from net.player_session import PlayerSession
from engine.game_cycle import GameCycle
from engine.game.movement import telejump
from engine.routefinder.collision_flags import BLOCK_NPCS
from engine.routefinder.collision_map import CollisionFlagMap
from engine.process.player_login_process import PlayerLoginProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_registry import PlayerRegistry


class CycleLoginTest(unittest.IsolatedAsyncioTestCase):
    async def test_reconnect_saves_once_before_reload_even_if_rebuild_disconnects(self):
        leaving = self.session("same", 1, ready=True)
        arriving = self.session("same", 2)
        leaving.cur_x, leaving.cur_z, leaving.hp = 3100, 3101, 7
        leaving.running = True
        leaving.target_x = 3102
        leaving.visible_zone_keys.add(42)
        leaving.combat = CombatState()
        leaving.combat.last_combat = 93
        leaving.password_hash = "verified"
        get_inv(leaving, INV_INVENTORY)[0] = (995, 52)
        self.assertFalse(arriving.invs)
        self.assertFalse(arriving.visible_zone_keys)
        self.assertIsNone(arriving.combat)
        self.assertEqual(arriving.target_x, -1)
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        accounts = Mock(wraps=repository)
        players = {1: leaving}
        registry = PlayerRegistry()
        registry.register(1, leaving.player_info_state)
        logout = PlayerLogoutProcess(players, registry, AccountSavingService(accounts))
        logout.queue_logout(leaving, reason="logout")
        rebuild = AsyncMock(side_effect=ConnectionResetError)
        login = PlayerLoginProcess(players, registry, Mock(), None, None, None, Mock(initialize=rebuild),
                                   logout, None, AccountLoader(accounts))
        with self.assertRaises(ConnectionResetError):
            await login.add_player(arriving)
        rebuild.assert_awaited_once_with(arriving, 3100, 3101, 0, registry)
        self.assertFalse(arriving.logged_in)
        logout.process()
        self.assertEqual([name for name, _, _ in accounts.method_calls], ["save", "load"])
        self.assertFalse(players)
        self.assertFalse(registry.infos)
        for session in (leaving, arriving):
            session.writer.close.assert_called_once()
        saved = repository.load("same")
        self.assertEqual(saved["password_hash"], "verified")
        restored = self.session("same", 1)
        AccountLoader(repository).apply_entity(restored, saved)
        self.assertEqual((restored.cur_x, restored.cur_z, restored.running), (3100, 3101, True))
        self.assertEqual(restored.hp, 7)
        self.assertIsNone(restored.combat)
        self.assertEqual(restored.debug_inv[0], (995, 52))
        self.assertIsNot(restored.debug_inv, leaving.debug_inv)
        self.assertNotIn("writer", saved)

    def session(self, name, index, ready=False):
        return PlayerSession(name, index, None, None, Mock(at_eof=lambda: False),
                             Mock(is_closing=lambda: False), fully_ready=ready,
                             player_info_state=object())

    def test_identity_survives_mutation_and_repeated_slot_assignment(self):
        first = self.session("same", 1)
        second = self.session("same", 1)
        second.reader, second.writer = first.reader, first.writer
        second.player_info_state = first.player_info_state
        observers = {first, second}
        first.hp -= 1
        self.assertEqual(len(observers), 2)
        self.assertIn(first, observers)
        self.assertEqual(hash(first), id(first))

    async def test_shutdown_drains_pending_and_live_sessions_once(self):
        leaving = self.session("same", 1, ready=True)
        pending = self.session("same", 2)
        active = self.session("other", 3, ready=True)
        players = {1: leaving, 2: pending, 3: active}
        registry = PlayerRegistry()
        registry.register(1, leaving.player_info_state)
        registry.register(3, active.player_info_state)
        accounts = Mock()
        accounts.save.return_value = True
        logout = PlayerLogoutProcess(players, registry, accounts)
        logout.bus = EventBus()
        handler = Mock(side_effect=[RuntimeError("logout failed"), None, None])
        logout.bus.subscribe_unbound("session_logout", handler)
        logout.save_before_relogin(leaving)
        server = OsrsServer.__new__(OsrsServer)
        server._server = server._fallback = None
        server._stopping = False
        server._handlers = set()
        server.cache = Mock()
        server.game = Mock(bots=[], instance_manager=None, stop_tick_loop=AsyncMock(), logout_process=logout)
        with self.assertLogs("rsprox.logout", level="ERROR"):
            await server.stop()
        self.assertEqual(handler.call_count, 3)
        self.assertEqual([call.args[0] for call in accounts.save.call_args_list], [leaving, active])
        self.assertFalse(players)
        self.assertFalse(registry.infos)
        for session in (leaving, pending, active):
            session.writer.close.assert_called_once()
        server.cache.close.assert_called_once()

    async def test_failed_engine_login_cannot_save_partial_character(self):
        arriving = self.session("same", 1)
        players = {1: arriving}
        registry = PlayerRegistry()
        accounts = Mock()
        logout = PlayerLogoutProcess(players, registry, accounts)
        bus = EventBus()

        collision = arriving._collision_ref = CollisionFlagMap()
        collision.set(3222, 3218, 0, 0)
        arriving.player_info_state = Mock()

        def fail(session, players):
            self.assertEqual(collision.get(3222, 3218, 0), BLOCK_NPCS)
            telejump(session, 3223, 3218)
            session.hp = 1
            raise RuntimeError("incomplete restore")

        bus.subscribe_unbound("session_engine_login", fail)
        reader = AsyncMock()
        login = PlayerLoginProcess(players, registry, bus, None, None, None, None,
                                   logout, reader)
        login._pending_logins.append(arriving)
        with self.assertLogs("rsprox.login", level="ERROR"):
            self.assertEqual(login.process(), [])
        self.assertEqual(arriving.hp, 1)
        self.assertEqual(collision.get(3222, 3218, 0), 0)
        self.assertEqual(collision.get(3223, 3218, 0), 0)
        self.assertFalse(registry.infos)
        logout.process()
        accounts.save.assert_not_called()
        self.assertFalse(arriving.fully_ready)
        self.assertFalse(players)
        reader.assert_not_called()

    async def test_admission_follows_logout_and_precedes_first_periodic_output(self):
        events = []
        leaving = self.session("leaving", 1, ready=True)
        arriving = self.session("arriving", 2)
        closed = self.session("closed", 3)
        collision = arriving._collision_ref = closed._collision_ref = CollisionFlagMap()
        collision.set(3222, 3218, 0, 0)
        closed.cur_x = 3223
        closed.writer.is_closing = lambda: True
        players = {1: leaving, 2: arriving, 3: closed}
        registry = PlayerRegistry()
        registry.register(1, object())
        logout = PlayerLogoutProcess(players, registry)
        logout.queue_logout(leaving)
        bus = Mock()
        reader = AsyncMock()
        login = PlayerLoginProcess(players, registry, bus, None, None, None, None,
                                   logout, reader)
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
        self.assertEqual(collision.get(3222, 3218, 0), 0)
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
        self.assertEqual(collision.get(3222, 3218, 0), BLOCK_NPCS)
        self.assertEqual(collision.get(3223, 3218, 0), 0)
        logout.shutdown()
        self.assertEqual(collision.get(3222, 3218, 0), 0)
