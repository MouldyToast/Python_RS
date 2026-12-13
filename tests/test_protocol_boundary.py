"""Revision 243 boundary checks and independent Phase 7 vectors."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from engine.packet_handler_registry import PacketHandlerRegistry
from net import protocol
from net.social_codecs import game_message, game_message_packets
from net.worldentity_codecs import add_local_boat, remove_shipyard_boat
from net.zone_codecs import diagnostic_sound


class ProtocolBoundary(unittest.TestCase):
    def test_gameplay_does_not_own_wire_layouts(self):
        root = Path(__file__).resolve().parents[1]
        files = [root / "game_server.py"]
        for folder in ("api", "engine", "content"):
            files.extend((root / folder).rglob("*.py"))
        violations = []
        for path in files:
            source = path.read_text(encoding="utf-8-sig")
            if not any(term in source for term in (
                "packet_framing", "packet_buffer", "_r243", "send_raw", "write_packet",
                "ClientProt", "ServerProt", "JagBuf", "encode_worldentity_info",
            )):
                continue
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or "", *(alias.name for alias in node.names)]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.Attribute):
                    names = [node.attr]
                else:
                    continue
                for name in names:
                    symbol = name.rsplit(".", 1)[-1]
                    if symbol.endswith("_r243") or symbol in {
                        "packet_framing", "packet_buffer", "send_raw", "write_packet",
                        "ClientProt", "ServerProt", "JagBuf", "encode_worldentity_info",
                    }:
                        violations.append((str(path.relative_to(root)), node.lineno, symbol))
        self.assertEqual(violations, [])

    def test_game_streams_bind_client_lengths_and_preserve_batch_order(self):
        from net.session_output import send
        decode, encode = Mock(), Mock()
        decode.next_int.return_value = encode.next_int.return_value = 0
        reader, writer = protocol.game_streams(decode, encode)
        self.assertEqual(reader.decode_all(b"\x0d"), [])
        self.assertEqual(reader.decode_all(b"\x78"), [(13, b"\x78")])
        decode.next_int.assert_called_once()
        session = SimpleNamespace(packet_writer=writer, writer=Mock())
        batch = bytearray()
        send(session, *game_message("A"), "chat", write=batch.extend)
        session.writer.write.assert_not_called()
        self.assertEqual(batch, bytes.fromhex("77 04 00004100"))
        send(session, *game_message("B"), "chat")
        session.writer.write.assert_called_once_with(bytes.fromhex("77 04 00004200"))
        self.assertEqual(writer.packet_count, 2)

    def test_heading_registry_and_helm_gates(self):
        from content.skills.sailing import sailing_boat as sailing

        registry = PacketHandlerRegistry()
        protocol.register_heading_handler(registry, sailing.handle_set_heading)
        with self.assertRaises(ValueError):
            protocol.register_heading_handler(registry, sailing.handle_set_heading)
        receive = registry.get(13)
        boat = SimpleNamespace(at_helm=True, target_angle=-1)
        varps = Mock()
        varps.get_varbit.side_effect = lambda key: (
            sailing.FACILITY_LOCKEDIN_NAVIGATING if key == sailing.VB_BOAT_FACILITY_LOCKEDIN else -1)
        session = SimpleNamespace(username="Test", sailing_boat=boat, varps=varps)
        for payload, angle in ((b"\x80", 0), (b"\x78", 1024), (b"\x71", 1920)):
            receive(session, payload, {})
            self.assertEqual(boat.target_angle, angle)
        for payload in (b"", b"\x70", b"\x81", b"\x80\x00"):
            receive(session, payload, {})
            self.assertEqual(boat.target_angle, 1920)
        boat.at_helm = False
        receive(session, b"\x80", {})
        self.assertEqual(boat.target_angle, 1920)
        boat.at_helm = True
        varps.get_varbit.side_effect = lambda key: 0
        receive(session, b"\x80", {})
        self.assertEqual(boat.target_angle, 1920)

    def test_local_boat_vectors_before_extraction(self):
        self.assertEqual(add_local_boat(42, 7, 2, 3, 3200 << 7, 3200 << 7, 0, 1536,
                                        3200, 3200),
                         bytes.fromhex("00 002a 02 80 0007 5d a2 1800 1800 0600"))
        self.assertEqual(remove_shipyard_boat(), b"\x01\x00")

    def test_diagnostic_sound(self):
        self.assertEqual(diagnostic_sound("01 020304050607"),
                         (bytes(range(1, 8)), [258, 515, 772, 1029, 1286, 1543]))
        for invalid in ("zz", "00", "ff" * 8):
            with self.assertRaises(ValueError):
                diagnostic_sound(invalid)

    def test_message_word_and_hard_splits(self):
        for text, chunks in (("", [""]), ("x" * 201, ["x" * 200, "x"]),
                             ("x" * 150 + "  " + "y" * 60, ["x" * 150 + " ", "y" * 60])):
            self.assertEqual(list(game_message_packets(text)), [game_message(c) for c in chunks])
