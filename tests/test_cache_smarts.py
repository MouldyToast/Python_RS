"""Revision 243 large smarts, including non-minimal encodings."""
import struct
import unittest
from types import SimpleNamespace

from api.cache.cache_store import ArchiveIndex, read_smart2or4
from api.cache.world_entity_repository import _Buffer
from engine.game.npc_type_decoder import decode_all_npcs, decode_npc
from net.packet_framing import JagBuf


# Wire bytes, ordinary value, nullable value. Only the short sentinel is null.
VECTORS = (
    ("0000", 0, 0),
    ("0102", 258, 258),
    ("7ffe", 32766, 32766),
    ("7fff", 32767, -1),
    ("80000000", 0, 0),
    ("80007fff", 32767, 32767),
    ("80008000", 32768, 32768),
    ("81020304", 0x1020304, 0x1020304),
    ("ffffffff", 2147483647, 2147483647),
)


class LargeSmartTests(unittest.TestCase):
    def test_values_widths_and_following_byte(self):
        for wire, ordinary, nullable in VECTORS:
            with self.subTest(wire=wire):
                data = bytes.fromhex(f"aa {wire} bb")
                end = len(data) - 1
                self.assertEqual(read_smart2or4(data, 1), (ordinary, end))
                self.assertEqual(read_smart2or4(data, 1, nullable=True), (nullable, end))
                reader = _Buffer(31, data)
                reader.offset = 1
                self.assertEqual(reader.big_smart(), nullable)
                self.assertEqual(reader.offset, end)
                self.assertEqual(reader.integer(), 0xbb)

    def test_invalid_offsets_do_not_read_from_the_tail(self):
        for offset in (-2, -1, 2, 3):
            for nullable in (True, False):
                with self.subTest(offset=offset, nullable=nullable), self.assertRaises(IndexError):
                    read_smart2or4(b"\x00\x13", offset, nullable=nullable)

    def test_truncated_prefixes_do_not_commit_world_cursor(self):
        for wire, _, _ in VECTORS:
            value = bytes.fromhex(wire)
            for cut in range(len(value)):
                data = b"\xaa" + value[:cut]
                with self.subTest(wire=wire, cut=cut):
                    for nullable in (True, False):
                        with self.assertRaises(struct.error if cut else IndexError):
                            read_smart2or4(data, 1, nullable=nullable)
                    reader = _Buffer(31, data)
                    reader.offset = 1
                    with self.assertRaisesRegex(ValueError, "World entity 31 at byte 1: unexpected end"):
                        reader.big_smart()
                    self.assertEqual(reader.offset, 1)

    def test_protocol_seven_counts_and_deltas_are_not_nullable(self):
        # Two groups, then CRCs, versions, counts and delta lists reset per group.
        data = bytes.fromhex(
            "07 00000009 00 80000002 7fff 80000001"
            " ffffffff 00000002 00000000 00000000"
            " 80000002 0001 7fff 80000001 80007fff"
        )
        raw = struct.pack(">BI", 0, len(data)) + data
        store = SimpleNamespace(read_group=lambda a, g: raw)
        index = ArchiveIndex.parse(store, 2, include_crcs=True)
        self.assertEqual(list(index.group_file_ids.items()), [(32767, [32767, 32768]), (32768, [32767])])
        self.assertEqual(index.group_crcs, {32767: 0xffffffff, 32768: 2})

    def test_face_target_writer_has_its_own_canonical_encoding(self):
        for value, wire in ((-1, "7fff"), (0, "0000"), (32766, "7ffe"),
                            (32767, "80007fff"), (2147483647, "ffffffff")):
            with self.subTest(value=value):
                buf = JagBuf()
                buf.p_smart_2or4_null(value)
                self.assertEqual(buf.to_bytes(), bytes.fromhex(wire))


class NpcIconTests(unittest.TestCase):
    def test_sparse_and_repeated_masks(self):
        for wire, expected in (
            ("66027fff0100", [(-1, -1), (-1, 0)]),
            ("6601000501660000", []),
            ("66010005016602000a0000", [(-1, -1), (10, -1)]),
        ):
            with self.subTest(wire=wire):
                self.assertEqual(decode_npc(1, bytes.fromhex(wire)).head_icon_graphic, expected)

    def test_every_mask_preserves_slot_and_alignment(self):
        for mask in range(256):
            data = bytearray([102, mask])
            expected = []
            for slot in range(8):
                if mask & (1 << slot):
                    data.extend((0, slot, slot + 1))
                    expected.extend([(-1, -1)] * (slot - len(expected)))
                    expected.append((slot, slot))
            data.extend((12, 3, 0))
            with self.subTest(mask=mask):
                npc = decode_npc(1, bytes(data))
                self.assertEqual(npc.head_icon_graphic, expected)
                self.assertEqual(npc.size, 3)

    def test_sprite_and_minus_one_index_boundaries(self):
        for wire, _, sprite in VECTORS:
            for suffix, index in (("00", -1), ("7f", 126), ("8000", -1),
                                  ("8080", 127), ("ffff", 32766)):
                with self.subTest(wire=wire, suffix=suffix):
                    data = bytes.fromhex(f"66 01 {wire} {suffix} 67 0123 00")
                    npc = decode_npc(1, data)
                    self.assertEqual(npc.head_icon_graphic, [(sprite, index)])
                    self.assertEqual(npc.turn_speed, 291)

    def test_bad_icon_does_not_publish_partial_npc_or_hide_next_file(self):
        # One stripe containing a truncated wide graphic and a valid sparse pair.
        table = bytes.fromhex("07 00000001 00 0001 0009 00000000 00000000 0002 0002 0005")
        group = bytes.fromhex("660180 66027fff0100 00000003 00000003 01")
        groups = {key: struct.pack(">BI", 0, len(data)) + data
                  for key, data in (((255, 2), table), ((2, 9), group))}
        cache = SimpleNamespace(read_group=lambda *key: groups.get(key))
        with self.assertLogs("rsprox.npc_type_decoder", level="WARNING") as log:
            result = decode_all_npcs(cache)
        self.assertIn("NPC 2 decode error", log.output[0])
        self.assertEqual(list(result), [7])
        self.assertEqual(result[7].head_icon_graphic, [(-1, -1), (-1, 0)])

    def test_incomplete_mask_sprite_or_index_aborts_record(self):
        for wire, _, _ in VECTORS:
            data = bytes.fromhex(f"66 02 {wire} 8080")
            for cut in range(1, len(data)):
                wide_sprite = len(wire) == 8 and 2 < cut < 6
                with self.subTest(wire=wire, cut=cut):
                    with self.assertRaises(struct.error if wide_sprite else IndexError):
                        decode_npc(1, data[:cut])
