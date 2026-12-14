import struct
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace

from api.cache.world_entity_repository import WorldEntityRepository, WorldEntityType, load_world_entity_type


def container(data):
    return b"\x00" + struct.pack(">I", len(data)) + data


class WorldEntityDecoderTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(load_world_entity_type(123, b"\x00"), WorldEntityType(123))

    def test_all_fields_and_opaque_opcodes(self):
        definition = load_world_entity_type(123, bytes.fromhex(
            "02 03 04 fffe 05 0005 06 8000 07 7fff 08 ffff 09 8000"
            " 0c 5465737420656e7469747900 0e"
            " 0f 55736500 10 48694464454e00 13 4c6f6f6b00"
            " 14 abcd 17 ab 18 cd 19 ffff 1a 80010001 1b 1234 00"
        ))
        self.assertEqual(definition, WorldEntityType(
            123, base_plane=3, base_x_offset=-2, base_y_offset=5,
            bounds_x=-32768, bounds_y=32767, bounds_width=65535, bounds_height=32768,
            name="Test entity", is_interactable=True,
            actions=("Use", None, None, None, "Look"), idle_animation_id=65535,
            sprite_id=65537, scene_tint_hsl=0x1234,
        ))
        with self.assertRaises(FrozenInstanceError):
            definition.bounds_width = 1

    def test_optional_fields_and_both_smart_widths(self):
        for encoded, expected in (("1a 0123 00", 291), ("1a 7fff 00", -1),
                                  ("1a 80007fff 00", 32767)):
            with self.subTest(encoded=encoded):
                self.assertEqual(load_world_entity_type(1, bytes.fromhex(encoded)).sprite_id, expected)
        entity = load_world_entity_type(1, b"\x0fhidden\x00\x00")
        self.assertTrue(entity.is_interactable)
        self.assertEqual(entity.actions, (None,) * 5)

    def test_invalid_records_have_file_and_byte_context(self):
        for encoded, message in (("ff", "byte 0: unknown opcode 255"),
                                 ("04 12", "byte 1: unexpected end of file"),
                                 ("0c 41", "byte 1: unterminated string"),
                                 ("1a 80 00", "byte 1: unexpected end of file"),
                                 ("02 01", "byte 2: unexpected end of file")):
            with self.subTest(encoded=encoded), self.assertRaisesRegex(ValueError, f"World entity 7 at {message}"):
                load_world_entity_type(7, bytes.fromhex(encoded))


class WorldEntityRepositoryTests(unittest.TestCase):
    def test_reads_sparse_file_ids_from_synthetic_archive(self):
        # JS5 protocol 5: one group, two sparse file IDs, one stripe.
        index = bytes.fromhex("05 00 0001 0048 00000000 00000000 0002 0005 0004")
        first = b"\x00"
        second = b"\x0cCustom object\x00\x00"
        group = first + second + struct.pack(">iiB", len(first), len(second) - len(first), 1)
        groups = {(255, 2): container(index), (2, 72): container(group)}
        cache = SimpleNamespace(cache_dir=Path("synthetic"), read_group=lambda *key: groups.get(key))
        repository = WorldEntityRepository(cache)
        self.assertEqual(set(repository.types), {5, 9})
        self.assertEqual(repository.get(9).name, "Custom object")
        self.assertIsNone(repository.get(6))
        with self.assertRaises(TypeError):
            repository.types[6] = WorldEntityType(6)

    def test_missing_group_is_not_silently_replaced(self):
        cache = SimpleNamespace(cache_dir=Path("synthetic"), read_group=lambda *_: None)
        with self.assertRaisesRegex(ValueError, "Cache synthetic: Cache archive 2 group 72"):
            WorldEntityRepository(cache)
