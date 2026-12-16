"""Revision 243 social packet fixtures, using a deterministic test text codec."""
from engine.plugin.scripts.script_context import script_context
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.social import social
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from net.player_info import PlayerInfoState


class SocialPackets(TestCase):
    def setUp(self):
        self.sent = []
        self.registry = PacketHandlerRegistry()
        social.SocialPlugin(self.registry, Mock()).startup(script_context(Mock()))

        def player(name):
            def record(packet, payload, context):
                self.sent.append((name, packet, payload))
                return payload
            return SimpleNamespace(username=name, fully_ready=True, writer=Mock(),
                                   packet_writer=SimpleNamespace(send_raw=record))

        self.sender, self.target = player("A"), player("Bob")
        self.inputs = PlayerInputProcess(MapClock(), None, Mock(handles=lambda _: False), None, None, None,
                                         players_dict={1: self.sender, 2: self.target},
                                         packet_registry=self.registry)

    def send(self, opcode, data):
        self.inputs._handle_client_packet(self.sender, opcode, data)

    def test_login_presence_and_deletions(self):
        self.send(88, b" Bob \0")
        self.send(88, b"bob\0")
        self.assertEqual(self.sent, [("A", (29, -2), b"\1Bob\0\0\0\1\0\0rsprox-py 1\0\x08" + bytes(5))])
        self.send(48, b"Test\0")
        self.assertEqual(self.sent[-2:], [("A", (74, 0), b""), ("A", (121, -2), b"\0Test\0\0\0")])
        self.send(49, bytes([3, 2, 1]))
        self.assertEqual(self.sent[-2:], [("A", (21, 2), b"\xfd\1"), ("A", (66, 1), b"\2")])
        login = []
        social.send_social_login(self.sender, lambda p, b, ctx: login.append((p, b)))
        self.assertEqual(login, [((74, 0), b""), ((66, 1), b"\2"),
                                 ((29, -2), b"\0Bob" + bytes(7)), ((121, -2), b"\0Test\0\0\0")])
        self.send(70, b"BOB\0")
        self.send(89, b"test\0")
        self.assertFalse(social.get_social(self.sender).friends)
        self.assertEqual(self.sent[-1], ("A", (121, -2), b""))

    def test_private_delivery_ignore_and_failed_decode(self):
        codec = Mock(decode=lambda data: data.decode("ascii"), encode=lambda text: text.encode("ascii"))
        with patch.object(PlayerInfoState, "huffman", codec), patch.object(social, "_pm_counter", 0xffffff):
            self.send(27, b"Bob\0 hi ")
            self.assertEqual(self.sent, [
                ("Bob", (69, -2), b"A\0\0\1\0\0\2\0hi"),
                ("A", (6, -2), b"Bob\0hi"),
            ])
            social.get_social(self.target).ignores["a"] = True
            self.send(27, b"Bob\0two")
            self.assertEqual(self.sent[2:], [("A", (6, -2), b"Bob\0two")])
            with self.assertLogs("rsprox.social", "WARNING"):
                self.send(27, b"Bob\0\xff")
            self.assertEqual(len(self.sent), 3)
