"""Revision 243 social packet fixtures, using a deterministic test text codec."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.social import social
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess


class SocialPackets(TestCase):
    def setUp(self):
        self.sent = []
        self.registry = PacketHandlerRegistry()
        social.SocialPlugin().startup(Mock(), SimpleNamespace(
            packet_registry=self.registry, persistence_registry=Mock()))

        def player(name):
            def record(packet, payload, context):
                self.sent.append((name, packet, payload))
                return payload
            store = VarbitStore()
            store.defs[13674] = (1054, 13, 15)
            return SimpleNamespace(username=name, varps=PlayerVarps(store), fully_ready=True, writer=Mock(),
                                   packet_writer=SimpleNamespace(send_raw=record))

        self.sender, self.target = player("A"), player("Bob")
        self.inputs = PlayerInputProcess(None, Mock(handles=lambda _: False), None, None, None,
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
        self.sender.player_info_state = SimpleNamespace(huffman=codec)
        with patch.object(social, "_pm_counter", 0xffffff):
            social.get_social(self.sender).friends.add("Bob")
            with self.assertNoLogs("rsprox.social"):
                self.send(27, b"b\xf3b\0 hi ")
            self.assertEqual(self.sent, [
                ("Bob", (69, -2), b"A\0\0\1\0\0\2\0hi"),
                ("A", (6, -2), b"Bob\0hi"),
            ])
            social.get_social(self.target).ignores.add("a")
            self.send(27, b"Bob\0two")
            self.assertEqual(self.sent[2:], [("A", (119, -1), b"\0\0That player is not online.\0")])
            with self.assertLogs("rsprox.social", "WARNING"):
                self.send(27, b"Bob\0\xff")
            self.assertEqual(len(self.sent), 3)

    def test_sender_and_recipient_gates(self):
        self.sender.player_info_state = SimpleNamespace(huffman=Mock(decode=bytes.decode, encode=str.encode))
        with self.assertRaises(ValueError):
            self.send(27, b"Bob")
        for data in (b"Bob\0", b"Bob\0  ", b"\0x"):
            self.send(27, data)
        self.assertFalse(self.sent)
        self.send(27, b"Bob\0hi")
        self.assertIn(b"Please add", self.sent.pop()[2])
        sender = social.get_social(self.sender)
        target = social.get_social(self.target)
        for name in ("Bob", "A", "Missing"):
            sender.friends.add(name)
        for mode, name in ((2, b"Bob"), (1, b"Bob"), (0, b"A"), (0, b"Missing")):
            target.private_filter = mode
            self.send(27, name + b"\0hi")
            self.assertEqual(self.sent, [("A", (119, -1), b"\0\0That player is not online.\0")])
            self.sent.clear()
        target.private_filter = 1
        target.friends.add("A")
        self.send(27, b"Bob\0hi")
        self.assertEqual([item[1][0] for item in self.sent], [69, 6])

    def test_filter_validation_and_write_failure(self):
        pv = self.sender.varps
        pv.set_varp(1054, 17)
        self.send(49, bytes([4, 2, 2]))
        self.assertEqual(pv.get_varp(1054), 17 | (2 << 13))
        self.sent.clear()
        for data in (b"", bytes(2), bytes(4), bytes([5, 0, 0]), bytes([0, 3, 0]), bytes([0, 0, 3])):
            self.send(49, data)
        self.assertFalse(self.sent)
        self.assertEqual(social.get_social(self.sender).private_filter, 2)
        self.send(49, bytes(3))
        self.sender.writer.write.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            social.handle_set_chatfiltersettings(self.sender, (0, 2, 0))
        self.assertEqual(social.get_social(self.sender).private_filter, 2)
        self.assertEqual(pv.get_varbit(13674), 2)

    def test_saved_private_mode_before_login_and_invalid_mode(self):
        for mode, expected in ((0, 0), (1, 1), (2, 2), (7, 2)):
            social.restore_private_filter(self.sender, {1054: 17 | (mode << 13)})
            login = []
            social.send_social_login(self.sender, lambda p, b, ctx: login.append((p, b)))
            self.assertEqual(login[1], ((66, 1), bytes([expected])))
