import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.account.character.character_repository import CharacterRepository
from config import CURRENT_REVISION
from engine.process.player_login_process import PlayerLoginProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from game_server import OsrsServer
from net.native_client_r243 import LoginRejected, NativeClientR243
from net.player_registry import PlayerRegistry


class NativeLoginTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.players = {}
        self.registry = PlayerRegistry()
        self.logout = PlayerLogoutProcess(self.players, self.registry)
        self.login = PlayerLoginProcess(self.players, self.registry, Mock(), None, None,
                                        None, None, self.logout, AsyncMock())
        self.login._prepare = AsyncMock()
        directory = Path(self.enterContext(TemporaryDirectory()))
        with patch("game_server.CacheStore"), patch("game_server.GameServer") as game:
            self.server = OsrsServer(directory, "127.0.0.1", 0, rsa_key_path=directory / "key")
            game.return_value.configure_mock(
                bots=[], instance_manager=None, login_process=self.login, logout_process=self.logout,
                character_repository=CharacterRepository(directory),
                start_tick_loop=AsyncMock(), stop_tick_loop=AsyncMock(),
            )
        await self.server.start()
        self.port = self.server._server.sockets[0].getsockname()[1]
        self.modulus = self.server.rsa_key.public_key().public_numbers().n
        self.addAsyncCleanup(self.server.stop)

    async def connect(self, name="test"):
        client = await NativeClientR243.connect("127.0.0.1", self.port, self.modulus, name, "pass")
        self.addAsyncCleanup(client.close)
        return client

    async def test_login_uses_the_save_key_for_duplicates(self):
        await self.connect("First Test")
        with self.assertRaises(LoginRejected) as failure:
            await self.connect("first_test")
        self.assertEqual(failure.exception.code, 5)

    async def test_first_logout_keeps_registered_credentials_before_drain(self):
        client = await self.connect()
        player = self.players[client.player_index]
        player.fully_ready = True
        self.logout.queue_logout(player)
        with self.assertRaises(LoginRejected) as failure:
            await NativeClientR243.connect("127.0.0.1", self.port, self.modulus, "Test", "different")
        self.assertEqual(failure.exception.code, 3)
        self.assertEqual(list(self.players), [client.player_index])

    async def test_shutdown_closes_player_and_unfinished_handshake(self):
        await self.connect()
        await self.server.listen_fallback(0)
        port = self.server._fallback.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        self.addCleanup(writer.close)
        writer.write(b"\x0e")
        await reader.readexactly(9)
        await asyncio.wait_for(self.server.stop(), 2)
        self.assertEqual(await reader.read(), b"")
        self.assertFalse(self.players)

    async def test_cache_stream_controls_xor_and_container_boundaries(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        self.addCleanup(writer.close)
        writer.write(b"\x0f" + CURRENT_REVISION.to_bytes(4) + bytes(16))
        self.assertEqual(await reader.readexactly(1), bytes(1))
        data = b"\x00" + (510).to_bytes(4) + bytes(510)
        self.server.cache.read_group.return_value = data + b"vv"
        writer.write(bytes.fromhex("06000000 0455000000 0103123456"))
        expected = bytes.fromhex("03123456") + data[:508] + b"\xff" + data[508:]
        actual = await asyncio.wait_for(reader.readexactly(len(expected)), 2)
        self.assertEqual(actual, bytes(b ^ 0x55 for b in expected))
        self.server.cache.read_group.assert_called_once_with(3, 0x123456)
        writer.close()
        await writer.wait_closed()

    async def test_concurrent_players_and_relogin_before_logout_drain(self):
        first, second = await asyncio.gather(self.connect("one"), self.connect("two"))
        self.assertNotEqual(first.player_index, second.player_index)
        previous = self.players[first.player_index]
        previous.fully_ready = True
        self.logout.queue_logout(previous)
        again = await self.connect("one")
        self.logout.process()
        self.assertEqual(set(self.players), {again.player_index, second.player_index})
        self.assertEqual(self.players[again.player_index].password_hash, previous.password_hash)

    async def test_simultaneous_login_accepts_one_connection(self):
        results = await asyncio.gather(self.connect(), self.connect(), return_exceptions=True)
        self.assertEqual([r.code for r in results if isinstance(r, LoginRejected)], [5])
        client, = [r for r in results if isinstance(r, NativeClientR243)]
        self.assertEqual(client.staff_mod_level, 2)
        self.assertEqual(list(self.players), [client.player_index])
        self.login._prepare.assert_awaited_once_with(self.players[client.player_index])

    async def test_full_world_refuses_login_without_replacing_any_observer(self):
        for index in range(1, 2048):
            self.registry.register(index, object())
        with self.assertRaises(LoginRejected) as failure:
            await self.connect()
        self.assertEqual(failure.exception.code, 7)
        self.assertFalse(self.players)
        self.assertEqual(len(self.registry.infos), 2047)

    async def test_wrap_skips_live_observers_and_pending_logins(self):
        self.login._next_index = 2047
        self.registry.register(2047, object())
        self.players[1] = Mock(username="other", logged_in=True)
        try:
            client = await self.connect()
            self.assertEqual(client.player_index, 2)
        finally:
            self.players.pop(1)
