"""Revision 243 text controls from the original injected readers and constructors."""

import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from api.cache import enum_type
from api.cache.cache_store import name_hash
from api.cache.db_repository import _DbBuffer, load_db_row, load_db_table
from api.cache.definition_reader import read_params
from api.cache.text import decode_cp1252, encode_cp1252, encode_string, read_string, skip_string
from api.cache.world_entity_repository import _Buffer, load_world_entity_type
from engine.game.npc_type_decoder import decode_all_npcs, decode_npc
from engine.game.obj_type_decoder import decode_all_objs, decode_obj
from engine.map.map_loader import _decode_loc_type
from net import client_encoders, input_codecs, interface_codecs, social_codecs
from net.browser_gateway import LOGIN, decode_login, packet
from net.huffman import HuffmanCodec
from net.packet_buffer import PacketBuffer
from net.packet_framing import JagBuf
from net.script_codecs import run_client_script


# mh.at and go.ac, expressed independently of the Python codec tables.
EXTENSION = (
    0x20ac, 63, 0x201a, 0x192, 0x201e, 0x2026, 0x2020, 0x2021,
    0x2c6, 0x2030, 0x160, 0x2039, 0x152, 63, 0x17d, 63,
    63, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2013, 0x2014,
    0x2dc, 0x2122, 0x161, 0x203a, 0x153, 63, 0x17e, 0x178,
)
FIELD = bytes.fromhex("80 81 9f 00")


class TextTests(unittest.TestCase):
    def test_every_byte_and_character(self):
        points = [*range(1, 128), *EXTENSION, *range(160, 256)]
        expected = "".join(map(chr, points))
        self.assertEqual(decode_cp1252(bytes(range(256))), expected)
        self.assertEqual(decode_cp1252(b"A\0\0B\0C"), "ABC")
        for byte, char in enumerate(expected, 1):
            self.assertEqual(read_string(bytes((42, byte, 0, 1)), 1), (char, 3))
        # The first '?' is byte 63. Undefined entries must never win the inverse.
        inverse = {point: 1 + points.index(point) for point in points}
        for code in range(65536):
            byte = inverse.get(code, 63)
            self.assertEqual(encode_cp1252(chr(code)), bytes([byte]))
            self.assertEqual(name_hash(chr(code)), byte if byte < 128 else byte - 256)

    def test_java_char_units_and_wrapping(self):
        for text, value in (("", 0), ("huffman", 1258058669), ("€", -128), ("Ÿ", -97),
                            ("é", -23), ("ZZZZZZZZ", -1127396096), ("A\0B", 64484),
                            ("😀", 2016), ("Rune€Ÿé界😀", -1533614001)):
            self.assertEqual(name_hash(text), value)
        self.assertEqual(encode_string("Rune€Ÿé界😀"), b"Rune\x80\x9f\xe9???\0")
        self.assertEqual(encode_cp1252("\0\x80\ud800\udfff\U0010ffff"), b"??????")
        self.assertEqual(encode_string(""), b"\0")
        with self.assertRaises(ValueError):
            encode_string("A\0B")

    def test_cursor_and_context(self):
        data = b"*\0" + FIELD + b"X\0"
        self.assertEqual(read_string(data, 1), ("", 2))
        self.assertEqual(read_string(data, 2), ("€?Ÿ", 6))
        self.assertEqual(skip_string(data, 2), 6)
        self.assertEqual(read_string(data, 6), ("X", 8))
        for pos in (-1, len(data), len(data) + 1):
            for fn in (skip_string, read_string):
                with self.assertRaises(ValueError):
                    fn(data, pos)
        for cut in range(len(FIELD)):
            prefix = b"*" + FIELD[:cut]
            for buf in (_Buffer(7, prefix), _DbBuffer(prefix, "DB row 7")):
                self.assertEqual(buf.integer(), 42)
                with self.assertRaisesRegex(ValueError, "7 at byte 1: unterminated string"):
                    buf.string()
                self.assertEqual(buf.offset, 1)
            for fn in (skip_string, read_string):
                with self.assertRaises(ValueError):
                    fn(prefix, 1)


class DefinitionTextTests(unittest.TestCase):
    def prefixes(self, decode, data):
        for cut in range(len(data)):
            with self.subTest(cut=cut), self.assertRaises((IndexError, ValueError, struct.error)):
                decode(data[:cut])
        return decode(data)

    def test_base_action_ignores_hidden_but_empty_clears(self):
        for action, visible in ((b"HiDdEn", {1: "A"}), (b"", {}), (b"\x80", {1: "€"})):
            data = b"\x1eA\0\x1e" + action + b"\0\x1fhidden\0\0"
            self.assertEqual(decode_npc(1, data).ops, visible)
            self.assertEqual(_decode_loc_type(data)["ops"], visible)
            self.assertEqual(decode_obj(1, data).op, {k - 1: v for k, v in visible.items()})
        # Inventory strings bypass pl.aa. World slots are assigned before filtering.
        self.assertEqual(decode_obj(1, b"#Hidden\0$\0\0").iop, {0: "Hidden", 1: ""})
        world = self.prefixes(lambda b: load_world_entity_type(1, b),
                              b"\x0c" + FIELD + b"\x0fA\0\x0fHidden\0\x10\0\x13" + FIELD + b"\0")
        self.assertEqual((world.name, world.actions, world.is_interactable),
                         ("€?Ÿ", (None, "", None, None, "€?Ÿ"), True))

    def test_names_descriptions_parameters_and_skips(self):
        params = b"\x01\x01\xff\xff\xff" + FIELD
        for dest in (None, {}):
            self.assertEqual(read_params(params, 0, dest), len(params))
            for cut in range(5, len(params)):
                with self.assertRaises(ValueError):
                    read_params(params[:cut], 0, dest)
        body = b"\2" + FIELD + b"\3" + FIELD + b"\xf9" + params
        for decode in (decode_obj, decode_npc):
            entity = self.prefixes(lambda b: decode(4, b), body + b"\0")
            self.assertEqual((entity.name, entity.desc, entity.params), ("€?Ÿ", "€?Ÿ", {0xffffff: "€?Ÿ"}))
        loc = self.prefixes(_decode_loc_type, body + b"\x0e\x03\0")
        self.assertEqual((loc["name"], loc["width"]), ("€?Ÿ", 3))
        item = self.prefixes(lambda b: decode_obj(1, b),
                             b"\x09" + FIELD + b"+\x01\x01" + FIELD + b"\0#" + FIELD + b"\0")
        self.assertEqual(item.iop, {0: "€?Ÿ"})

    def test_bulk_loaders_isolate_unterminated_records(self):
        # Independently framed, one stripe. The second name must never terminate the first.
        for group, load, logger in ((9, decode_all_npcs, "rsprox.npc_type_decoder"),
                                    (10, decode_all_objs, "rsprox.obj_type_decoder")):
            table = bytes.fromhex("07 00000001 00 0001") + group.to_bytes(2)
            table += bytes.fromhex("00000000 00000000 0002 0002 0005")
            data = bytes.fromhex("028081 0280819f0000 00000003 00000003 01")
            groups = {key: struct.pack(">BI", 0, len(b)) + b
                      for key, b in (((255, 2), table), ((2, group), data))}
            cache = SimpleNamespace(read_group=lambda *key: groups.get(key))
            with self.assertLogs(logger, "WARNING") as errors:
                result = load(cache)
            self.assertIn("2 decode error", errors.output[0])
            self.assertEqual(list(result), [7])
            self.assertEqual(result[7].name, "€?Ÿ")

    def test_condition_and_sub_action_text(self):
        for base, decode, tail in ((200, lambda b: decode_obj(2, b), b"\r\3"),
                                   (251, lambda b: decode_npc(2, b), b"\x0c\3"),
                                   (100, _decode_loc_type, b"\x0e\3")):
            record = (b"\x1fA\0" + bytes([base, 1, 1]) + FIELD
                      + bytes([base + 1, 1]) + bytes(12) + b"hidden\0"
                      + bytes([base + 2, 1, 0, 1]) + bytes(12) + FIELD + tail + b"\0")
            result = self.prefixes(decode, record)
            if base == 251:
                self.assertEqual(result.sub_ops[1, 1], "€?Ÿ")
                self.assertEqual(result.conditional_ops[1], [(0, 0, 0, 0, "hidden")])
                self.assertEqual(result.conditional_sub_ops[1, 1], [(0, 0, 0, 0, "€?Ÿ")])
                self.assertEqual(result.size, 3)
            else:
                self.assertEqual(result["width"] if base == 100 else result.wearpos1, 3)

    def test_db_types_and_enum_default(self):
        values = bytes([3, 36, 36, 42, 1]) + FIELD + b"\0\x80\0\0\0\xff\0"
        row = self.prefixes(lambda b: load_db_row(3, b), b"\3\1\0" + values)
        schema = self.prefixes(lambda b: load_db_table(3, b), b"\1\1\x80" + values)
        self.assertEqual(row.columns[0].values, (("€?Ÿ", "", -2147483648),))
        self.assertEqual(schema, row.columns)
        with (patch.object(enum_type.ArchiveIndex, "parse") as index,
              patch.object(enum_type, "read_group_files") as files):
            index.return_value.group_file_ids = {8: [1]}

            def decode(data):
                files.return_value = {1: data}
                return enum_type.load_enum(None, 1)

            data = b"\3" + FIELD + b"\5\0\1\xff\xff\xff\xff" + FIELD + b"\0"
            self.assertEqual(self.prefixes(decode, data), {-1: "€?Ÿ"})


class WireTextTests(unittest.TestCase):
    def test_terminated_and_circumfixed_cursors(self):
        for cut in range(len(FIELD)):
            prefix = b"*" + FIELD[:cut]
            jag = JagBuf(prefix)
            jag.g1()
            with self.assertRaises(ValueError):
                jag.gjstr()
            self.assertEqual(jag.pos, 1)
            packet_buf = PacketBuffer(prefix)
            packet_buf.g1()
            with self.assertRaises(BufferError):
                packet_buf.gjstr()
            self.assertEqual(packet_buf.reader_index, len(prefix))
        for cut in range(1 + len(FIELD)):
            buf = PacketBuffer((b"\0" + FIELD)[:cut])
            with self.assertRaises(BufferError):
                buf.gjstr2()
            self.assertEqual(buf.reader_index, cut)
        buf = PacketBuffer(b"X")
        buf.reader_index = 3
        with self.assertRaises(BufferError):
            buf.gjstr()
        self.assertEqual(buf.reader_index, 3)
        buf = PacketBuffer(b"\1X\0")
        with self.assertRaises(AssertionError):
            buf.gjstr2()
        self.assertEqual(buf.reader_index, 1)
        buf = PacketBuffer(b"\0\0\0" + FIELD + b"X")
        self.assertEqual((buf.gjstr2(), buf.gjstr2(), buf.reader_index, buf.g1()), ("", "€?Ÿ", 7, 88))
        for buf in (PacketBuffer(FIELD + b"X"), JagBuf(FIELD + b"X")):
            self.assertEqual((buf.gjstr(), buf.g1()), ("€?Ÿ", 88))

    def test_atomic_writes_and_payload_boundaries(self):
        for buf in (JagBuf(capacity=1), PacketBuffer()):
            buf.pjstr("€界Ÿ")
            with self.assertRaises(ValueError):
                buf.pjstr("a\0b")
            self.assertEqual(buf.to_bytes(), b"\x80?\x9f\0")
        buf = PacketBuffer()
        with self.assertRaises(ValueError):
            buf.pjstr2("a\0")
        buf.pjstr2("€?Ÿ")
        self.assertEqual(buf.to_bytes(), b"\0\x80?\x9f\0")
        self.assertEqual(run_client_script(1, "€", ["Ÿ"])[1], b"sX\0\1\x9f\0\x80\0\0\0\0\1")
        self.assertEqual(client_encoders.resume_namedialog("€")[1], b"\x80\0")
        self.assertEqual(interface_codecs.decode_string_dialog(FIELD + b"X"), "€?Ÿ")
        self.assertIsNone(input_codecs.decode_client_cheat(FIELD[:-1]))
        cmd = input_codecs.decode_client_cheat(FIELD + b"\1\0")
        self.assertEqual((cmd.command, cmd.autocomplete), ("€?Ÿ", True))
        self.assertEqual(social_codecs.decode_name(b" " + FIELD[:-1]), "€?Ÿ")
        self.assertEqual(social_codecs.decode_name(FIELD + b"X"), "€?Ÿ")
        with self.assertRaises(ValueError):
            social_codecs.decode_private(FIELD[:-1])
        chunks = [payload for _, payload in social_codecs.game_message_packets("😀" * 201)]
        self.assertEqual(chunks, [b"\0\0" + b"?" * n + b"\0" for n in (200, 200, 2)])

    def test_counted_huffman_and_private_recipient(self):
        codec = HuffmanCodec((Path(__file__).resolve().parents[1] / "data/osrs-dumps/binary/huffman").read_bytes())
        # kw.ao on literal bytes, including values the client cannot type.
        for raw in ("010000d8", "0111f228", "0111f230", "0111f234", "0111f268"):
            self.assertEqual(codec.decode(bytes.fromhex(raw)), "?")
        self.assertEqual(codec.decode(bytes.fromhex("01000000")), "")
        for text, wire in (("😀", "020707"), ("A\0B", "0306838600"),
                           ("Rune€Ÿé界😀", "0a11bd6c0003511f27047ce6070707")):
            data = bytes.fromhex(wire)
            self.assertEqual(codec.encode(text), data)
            for cut in range(len(data)):
                with self.assertRaises(IndexError):
                    codec.decode(data[:cut])
        message = input_codecs.decode_message_public(b"\0\0\0\x01\0\0\xd8", codec)
        self.assertEqual(message.message, "?")
        recipient, body = social_codecs.decode_private(FIELD + bytes.fromhex("0306838600"))
        self.assertEqual((recipient, codec.decode(body)), ("€?Ÿ", "A?B"))
        self.assertEqual(social_codecs.echo("€", "😀", codec)[1], bytes.fromhex("8000020707"))

    def test_preview_credential_bytes(self):
        raw = bytes(range(1, 256))
        frame = packet(LOGIN, b"User\0" + raw + b"\0\0\0\0\xf3", 2)
        self.assertEqual(decode_login(frame), ("User", raw))
        with self.assertRaises(ValueError):
            decode_login(frame[:-1])
