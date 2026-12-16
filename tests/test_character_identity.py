"""Identity is applied before slot assignment and survives JSON saves and reconnect."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import config
from api.account.character.character_repository import CharacterRepository
from api.account.character.main.character_account_applier import CharacterAccountApplier
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.loader.account_loader import AccountLoader
from api.account.saver.account_saving_service import AccountSavingService
from api.game_process.player.player_login_process import PlayerLoginProcess
from api.player.player import Player
from engine.game.entity.player_list import PlayerList
from engine.module.injector import Injector
from engine.process.player_logout_process import PlayerLogoutProcess
from game_server import OsrsServer, PlayerSession
from net.native_client_r243 import LoginRejected, NativeClientR243
from net.player_registry import PlayerRegistry
from server.app.modules.game_module import GameModule


def account_world(directory):
    graph = Injector()
    with patch.object(config, "SAVES_DIR", directory):
        GameModule.bind(graph)
        graph.get(CharacterRepository)
    return graph


class CharacterIdentityTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory()))
        self.world = account_world(self.path)
        self.repo = self.world.get(CharacterRepository)
        self.loader = self.world.get(AccountLoader)
        self.saver = self.world.get(AccountSavingService)

    def test_one_repository_and_segment_registry_per_injector(self):
        other = account_world(self.path / "other")
        for service in (CharacterRepository, CharacterAccountApplier, AccountLoader,
                        PersistenceRegistry, AccountSavingService):
            self.assertIsNot(self.world.get(service), other.get(service))
        self.assertIs(self.loader.account_applier, self.world.get(CharacterAccountApplier))
        for service in (self.loader, self.saver):
            self.assertIs(service.repository, self.repo)
            self.assertIs(service.persistence_registry, self.world.get(PersistenceRegistry))

    def test_legacy_save_alias_and_restart(self):
        self.repo.save("Prior", {"character_id": 11})
        self.repo.save("Aa", {"username": "Aa", "cur_x": 3213, "varps": {64480: 24}})
        session = PlayerSession("aa", -1, None, None, None, None)
        player = session.player
        data = self.loader.load("aa")
        self.loader.apply_account(player, "aa", data)
        self.assertFalse(player.is_slot_assigned)
        self.assertEqual(player.username, "Aa")
        self.assertGreater(player.character_id, 0)
        self.assertNotEqual(player.character_id, 11)
        self.assertEqual(player.user_hash, 2112)
        self.assertEqual(player.account_hash, player.character_id * ((1 << 32) + 1))
        self.assertEqual(player.uuid, player.character_id)
        self.assertEqual(player.observer_uuid, player.user_id)
        self.assertNotIn("character_id", self.repo.load("aa"))
        self.loader.apply_entity(session, data)
        self.assertEqual(player.cur_x, 3213)
        self.assertEqual(player.avatar.x, 3213)
        player.coords = player.coords.copy(z=3280, level=2)
        player.slot_id = 42
        player.observer_uuid = 888
        self.assertTrue(self.saver.save(session))
        saved = self.repo.load("aa")
        self.assertTrue({"slot_id", "uid", "uuid", "observer_uuid", "user_id"}.isdisjoint(saved))
        self.assertTrue({"coords", "avatar", "previous_coords"}.isdisjoint(saved))
        fresh = account_world(self.path).get(AccountLoader)
        reconnected = PlayerSession("AA", -1, None, None, None, None)
        fresh.apply_entity(reconnected, fresh.load("AA"))
        self.assertEqual(reconnected.player.coords, player.coords)
        self.assertIsNot(reconnected.player.avatar, player.avatar)
        returning = Player("AA", 17)
        fresh.apply_account(returning, "AA", fresh.load("AA"))
        self.assertEqual(returning.character_id, player.uuid)
        self.assertEqual(returning.observer_uuid, player.uuid)
        # Java String.hashCode collides for Aa and BB. It cannot identify a character.
        another = Player()
        fresh.apply_account(another, "BB", None)
        self.assertEqual(another.user_hash, returning.user_hash)
        self.assertNotEqual(another.user_id, returning.user_id)

    def test_unsaved_aliases_share_identity_and_failed_admission_never_saves(self):
        session = PlayerSession("Test User", 1, None, None, None, None)
        self.loader.apply_account(session.player, session.username, None)
        alias = Player()
        self.loader.apply_account(alias, "test_user", None)
        self.assertEqual(alias.uuid, session.player.uuid)
        players = {1: session}
        logout = PlayerLogoutProcess(players, PlayerRegistry(), self.saver)
        login = PlayerLoginProcess(None, players, None, None, None, None, None, logout, None, None)
        logout.queue_logout(session)
        self.assertTrue(login.is_online(alias.user_id))
        logout.process()
        self.assertFalse(login.is_online(alias.user_id))
        self.assertFalse(players)
        self.assertFalse(self.repo.exists("test_user"))

    def test_invalid_or_ambiguous_ids_cannot_identify_a_character(self):
        for invalid in (True, -1, 0, 2**31, None, "1"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.loader.apply_account(Player(), "Test", {"character_id": invalid})
        self.repo.save("A", {"character_id": 4})
        self.repo.save("B", {"character_id": 4})
        loader = account_world(self.path).get(AccountLoader)
        with self.assertRaises(ValueError):
            loader.apply_account(Player(), "B", loader.load("B"))

        fresh = Player()
        loader.apply_account(fresh, "C", None)
        self.assertNotEqual(fresh.uuid, 4)

    def test_slot_wrap_and_exhaustion(self):
        players = {i: object() for i in range(1, PlayerList.CAPACITY)}
        login = PlayerLoginProcess(None, players, None, None, None, None, None, None, None, None)
        self.assertIsNone(login.allocate_player_index())
        del players[PlayerList.CAPACITY - 1]
        self.assertEqual(login.allocate_player_index(), 2046)
        del players[2]
        self.assertEqual(login.allocate_player_index(), 2)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Requires the revision 243 server cache")
class NativeCharacterIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_aliases_password_logout_and_relogin(self):
        from api.grand_exchange import ge_price_manager

        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(config, "SAVES_DIR", root / "players"))
        self.enterContext(patch.object(ge_price_manager, "PRICE_FILE", str(root / "prices.json")))
        server = OsrsServer(Path(os.environ["OSRS_CACHE_2796"]), host="127.0.0.1",
                            port=0, rsa_key_path=root / "rsa.pem")
        await server.start()
        self.addAsyncCleanup(server.stop)
        game = server.game
        repo = game.character_repository
        repo.save("Test User", {"username": "Test User", "cur_x": 3224, "cur_z": 3219})
        saves = self.enterContext(patch.object(repo, "save", wraps=repo.save))

        async def connect(name, password="local-test"):
            port = server._server.sockets[0].getsockname()[1]
            client = await NativeClientR243.connect(
                server.host, port, server.rsa_key.public_key().public_numbers().n, name, password)
            self.addAsyncCleanup(client.close)
            return client

        async def wait_until(predicate):
            async with asyncio.timeout(6):
                while not predicate():
                    await asyncio.sleep(0.03)

        results = await asyncio.gather(connect("Test User"), connect("test_user"),
                                       return_exceptions=True)
        self.assertEqual([r.code for r in results if isinstance(r, LoginRejected)], [5])
        first, = [r for r in results if isinstance(r, NativeClientR243)]
        self.assertEqual(await first.initial_position(), (3224, 3219, 0))
        await wait_until(lambda: game._players[first.player_index].fully_ready)
        player = game._players[first.player_index].player
        self.assertEqual(player.username, "Test User")
        saves.assert_not_called()
        await first.close()
        await wait_until(lambda: not game._players)
        saves.assert_called_once()
        self.assertEqual(repo.load("Test User")["character_id"], player.uuid)
        with self.assertRaises(LoginRejected) as wrong:
            await connect("Test User", "invalid")
        self.assertEqual(wrong.exception.code, 3)
        self.assertFalse(game._players)
        saves.assert_called_once()
        second = await connect("test_user")
        await second.initial_position()
        await wait_until(lambda: game._players[second.player_index].fully_ready)
        self.assertNotEqual(first.player_index, second.player_index)
        self.assertEqual(game._players[second.player_index].player.uuid, player.uuid)
        await second.close()
        await wait_until(lambda: not game._players)
        self.assertEqual(saves.call_count, 2)
