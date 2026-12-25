"""Stage 7A differential checks against the unmodified Stage 6 algorithms."""
from pathlib import Path
from random import Random
from struct import error, pack
from tempfile import TemporaryDirectory
from threading import enumerate as threads
import unittest
from unittest.mock import patch

import config
import gc_probe
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from engine.routefinder.collision_map import CollisionFlagMap
from tests.test_parallel_world import sample, square
from tests.test_static_world import disk_fixture
from tools import terrain_candidates as candidate


def words(*opcodes):
    return pack(f'>{len(opcodes)}H', *opcodes)


class TerrainTests(unittest.TestCase):
    def decode(self, data):
        expected, actual = bytearray(512), bytearray(512)
        control = maps.decode_terrain(data, water_tiles=expected)
        tiles = candidate.decode_terrain(data, water_tiles=actual)
        self.assertEqual(tiles, control)
        self.assertEqual(actual, expected)
        self.assertEqual(candidate.decode_terrain(data), control)
        return tiles, actual

    def test_all_rule_bits_unaligned_heights_and_plane_transitions(self):
        records = [words(0)] * 16384
        for rule in range(1, 33):
            records[rule] = words(49 + rule, 0)
        for i in (63, 4095, 8191, 12287, 16383):
            records[i] = words(50, 51, 53, 82, 1) + b'\xff'
        for i in (64, 4096, 8192, 12288):
            records[i] = words(0xffff, 81, 0)
        tiles, water = self.decode(b''.join(records))
        self.assertEqual(tiles[1:33], bytes(i & 7 for i in range(1, 33)))
        self.assertEqual(tiles[4095:4097], bytes([15, flags.TILE_COLOURED]))
        self.assertEqual(tiles[-1], 15)
        self.assertFalse(any(water))

    def test_last_signed_overlay_controls_water_only_on_ground(self):
        overlays = [0, 5, 6, 7, 8, 441, 442, 443, 444, 445, 625, 626, 0x8000, 0xffff]
        records = [words(0)] * 16384
        for index, overlay in enumerate(overlays):
            records[index] = words(2, 6, 49, overlay, 0)
        records[4095] = words(49, 625, 0)
        records[4096 + 32] = words(2, 6, 0)
        tiles, water = self.decode(b''.join(records))
        self.assertEqual(tiles[:len(overlays)], bytes([flags.TILE_COLOURED]) * len(overlays))
        self.assertEqual([i for i in range(4096) if water[i >> 3] & 1 << (i & 7)],
                         [2, 3, 6, 8, 9, 10, 4095])

    def test_malformed_opcodes_overlays_heights_and_final_tile(self):
        for raw in (b'', b'\0', words(1), words(2), words(49) + b'\x01', words(82),
                    bytes(8192) + words(50), bytes(32767), bytes(32766) + words(1)):
            with self.subTest(size=len(raw), tail=raw[-4:]):
                with self.assertRaises((ValueError, error)) as old:
                    maps.decode_terrain(raw)
                with self.assertRaises(type(old.exception)) as new:
                    candidate.decode_terrain(raw)
                self.assertEqual(str(new.exception), str(old.exception))

    def apply(self, tiles, mx=99, mz=255):
        def snapshot(apply):
            collision = CollisionFlagMap()
            collision.set(mx * 64, mz * 64, 0, flags.ROOF)
            collision.change_occupancy(mx * 64, mz * 64, 0, 1, flags.BLOCK_NPCS, 1)
            count = apply(mx, mz, tiles, collision)
            return count, collision

        expected, old = snapshot(maps.GameMapLoader._apply_terrain)
        actual, new = snapshot(candidate.apply_terrain)
        self.assertEqual(actual, expected)
        self.assertEqual(list(new._zones.items()), list(old._zones.items()))
        self.assertEqual(new._occupants, old._occupants)
        return actual, new

    def test_mixed_bridge_columns_plane_zero_skip_and_zone_edges(self):
        tiles = bytearray(16384)
        for x, z in ((0, 0), (7, 7), (7, 8), (8, 7), (8, 8), (63, 63)):
            i = x * 64 + z
            tiles[i] = flags.TILE_BLOCK_MAP_SQUARE
            tiles[4096 + i] = flags.TILE_LINK_BELOW
            tiles[8192 + i] = flags.TILE_REMOVE_ROOFS
            tiles[12288 + i] = flags.TILE_BLOCK_MAP_SQUARE
        tiles[8193] = flags.TILE_LINK_BELOW | flags.TILE_REMOVE_ROOFS
        count, collision = self.apply(tiles, 0, 0)
        self.assertEqual(count, 19)
        self.assertEqual(collision.get(0, 0, 0), flags.BLOCK_NPCS)
        self.assertEqual(collision.get_static(0, 1, 2), flags.ROOF)
        self.assertEqual([collision.get_static(63, 63, p) for p in range(4)],
                         [0, flags.ROOF, flags.BLOCK_WALK, -1])

    def test_sparse_dense_and_unusual_flags_preserve_all_masks_and_zone_order(self):
        for value in (0, flags.TILE_COLOURED, 255):
            self.apply(bytearray([value]) * 16384)
        random = Random(243)
        self.apply(bytearray(random.randbytes(16384)))
        sparse = bytearray(16384)
        sparse[::97] = random.randbytes(len(sparse[::97]))
        self.apply(sparse)

    def test_variants_are_independent_and_restore_static_method_after_interruption(self):
        decode, apply = maps.decode_terrain, maps.GameMapLoader._apply_terrain
        for name, decoder, writer in (
            ('stage6', decode, apply),
            ('decode', candidate.decode_terrain, apply),
            ('apply', decode, candidate.apply_terrain),
            ('both', candidate.decode_terrain, candidate.apply_terrain),
        ):
            with self.subTest(variant=name):
                with self.assertRaises(KeyboardInterrupt), gc_probe.terrain_variant(name):
                    self.assertIs(maps.decode_terrain, decoder)
                    self.assertIs(maps.GameMapLoader._apply_terrain, writer)
                    raise KeyboardInterrupt
                self.assertIs(maps.decode_terrain, decode)
                self.assertIs(maps.GameMapLoader._apply_terrain, apply)
                self.assertIsInstance(vars(maps.GameMapLoader)['_apply_terrain'], staticmethod)

    def test_failed_candidate_restores_control_joins_threads_and_blocks_readiness(self):
        original = maps.decode_terrain, vars(maps.GameMapLoader)['_apply_terrain']
        root = Path(self.enterContext(TemporaryDirectory()))
        groups = sample()
        groups[513] = square(words(1))
        with patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, groups)):
            for workers in (0, 4):
                control = gc_probe.world_trial(root, workers, 'stage6')
                result = gc_probe.world_trial(root, workers, 'both')
                self.assertEqual(control['coverage'], result['coverage'])
                self.assertIn('error', result)
                self.assertIn('missing terrain height', result['detail'])
                self.assertEqual(result['coverage']['world_ready'], 0)
                self.assertEqual(result['coverage']['ready_squares'], 4)
                self.assertEqual(result['coverage']['failed'], 1)
                self.assertNotIn('masks_sha256', result['coverage'])
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
                self.assertEqual(original, (maps.decode_terrain, vars(maps.GameMapLoader)['_apply_terrain']))
