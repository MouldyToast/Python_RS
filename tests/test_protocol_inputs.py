"""Revision 243 inputs through the native producer and gameplay dispatcher."""
from engine.plugin.scripts.script_context import script_context
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from content.interfaces import worldmap
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from net.huffman import HuffmanCodec
from net.input_codecs import decode_message_public, decode_teleport
from net.native_client_r243 import NativeClientR243
from net.player_info import PlayerInfoState


class InputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        registry = PacketHandlerRegistry()
        worldmap.WorldMapPlugin().startup(script_context(Mock()), SimpleNamespace(packet_registry=registry))
        from api.net.rsprot.handlers.client_cheat_handler import ClientCheatHandler
        from engine.game.cheat.cheat_command_map import CheatCommandMap
        from engine.game.cheat.cheat_handler import CheatHandler
        self.commands = CheatCommandMap()
        self.action = Mock()
        self.commands["test"] = CheatHandler("test", self.action, self, "test")
        self.process = PlayerInputProcess(MapClock(), None, Mock(handles=lambda op: False), None, None,
                                          None, packet_registry=registry, client_cheat_handler=ClientCheatHandler(self.commands))
        self.session = SimpleNamespace(username="test", cur_x=3200, cur_z=3201,
                                       cur_level=0, player_info_state=Mock())
        self.codec = HuffmanCodec(bytes([8]) * 256)
        self.enterContext(patch.object(PlayerInfoState, "huffman", self.codec))
        self.jump = self.enterContext(patch.object(worldmap, "telejump"))
        self.enterContext(patch.object(worldmap, "mes"))
        self.client = NativeClientR243(None, Mock(drain=AsyncMock()), [1, 2, 3, 4], 1)
        self.client._outbound = Mock()

    def receive(self, opcode, payload):
        self.process._handle_client_packet(self.session, opcode, payload)

    def relay(self, expected):
        packet, payload = self.client._outbound.send_raw.call_args.args
        self.assertEqual(packet, expected)
        self.receive(packet[0], payload)
        return payload

    async def test_worldmap_click_and_level_policy(self):
        await self.client.clickworldmap(0x23200c81)
        self.assertEqual(self.relay((8, 4)), bytes.fromhex("2023810c"))
        self.jump.assert_called_once_with(self.session, 3200, 3201, 2)
        with patch.object(worldmap, "TELEPORT_USE_PACKET_LEVEL", False):
            self.relay((8, 4))  # Current tile on current level.
        with patch.object(worldmap, "TELEPORT_ENABLED", False):
            self.relay((8, 4))
        self.jump.assert_called_once()

    def test_teleport_and_invalid_destinations(self):
        payload = bytes.fromhex("000c810c0102030403")
        self.assertEqual(decode_teleport(payload).oculus_sync_value, 0x01020304)
        self.receive(35, payload)
        self.jump.assert_called_once_with(self.session, 3200, 3201, 3)
        with self.assertLogs("rsprox.worldmap", "WARNING") as logs:
            self.receive(35, payload[:-1])
            self.receive(35, payload[:-1] + b"\x04")
            self.receive(8, b"\0" * 3)
            self.receive(8, b"\0" * 4)
        self.assertEqual(len(logs.output), 4)
        self.jump.assert_called_once()

    async def test_public_chat_patterns(self):
        for colour in (12, 13, 20):
            pattern = bytes(range(colour - 12))
            await self.client.message_public(0, colour, 2, pattern, self.codec.encode("Hi"))
            self.relay((20, -1))
            self.session.player_info_state.set_chat.assert_called_with("Hi", colour, 2, pattern or None)

    def test_clan_trailer_and_incomplete_chat(self):
        payload = bytes([3, 13, 1, 35]) + self.codec.encode("Hello") + b"\x07"
        message = decode_message_public(payload, self.codec)
        self.assertEqual((message.message, message.pattern, message.clan_type), ("Hello", b"#", 7))
        for end in range(5):
            self.receive(20, payload[:end])
        with self.assertLogs("rsprox.input", "WARNING"):
            self.receive(20, payload[:-1])
        self.session.player_info_state.set_chat.assert_not_called()

    async def test_command_and_autocomplete(self):
        self.receive(91, b"test\0\1")
        self.receive(91, b"test")
        self.action.assert_not_called()
        await self.client.client_cheat(" test ")
        self.relay((91, -1))
        from engine.game.cheat.cheat import Cheat
        self.action.assert_called_once_with(Cheat(self.session, "test", []))
