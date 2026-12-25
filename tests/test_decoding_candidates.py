"""Stage 7D equivalence and strict failure handling on small disk fixtures."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import enumerate as threads
import unittest
from unittest.mock import patch

import config
import gc_probe
from api.cache.cache_store import CacheStore
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from tests.test_parallel_world import sample, snapshot, square
from tests.test_static_world import disk_fixture, terrain


def smart(value):
    return bytes([value]) if value < 128 else (value + 32768).to_bytes(2, 'big')


def group(delta, *placements):
    extended, end = divmod(delta, 32767)
    data = bytearray(b'\xff\xff' * extended + smart(end))
    last = 0
    for pos, shape, angle in placements:
        data.extend(smart(pos - last + 1))
        data.append((shape << 2) | angle)
        last = pos
    return bytes(data) + b'\0'


# Repeated ID 1, a wall facing east across the square boundary, a duplicate
# wall, then a non-wall. The second tile remains a separate wall key.
EDGE = group(2, (4032, 0, 2), (4032, 9, 3), (4032, 10, 0), (4033, 0, 2))


class DecodingTests(unittest.TestCase):
    def fixture(self, groups):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, groups)))
        return root

    def loader(self, root):
        cache = CacheStore(root)
        self.addCleanup(cache.close)
        loader = maps.GameMapLoader(cache)
        loader._ensure_loc_types()[1].update(width=2, break_route_finding=True)
        return loader

    def test_production_cursor_uses_full_reader_only_for_long_coordinates(self):
        from tools import decoding_candidates
        production = maps.decode_locs
        data = group(32768, (126, 63, 3), (253, 1, 2), (253, 0, 0)) + b'\0'
        expected = decoding_candidates.stage7c(data)
        with patch.object(maps, 'read_short_smart', wraps=maps.read_short_smart) as reader:
            self.assertEqual(production(data), expected)
            reader.assert_called_once_with(data, 5)
        for name in ('standard', 'cursor', 'stage7c'):
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                self.assertIs(maps.decode_locs, decoding_candidates.stage7c if name == 'stage7c' else production)
                self.assertEqual(maps.decode_locs(data), expected)
            self.assertIs(maps.decode_locs, production)

    def test_empty_stream_empty_runs_and_all_below_ground(self):
        bridge = terrain((1, 0, 0, [51]))
        root = self.fixture({257: square(terrain(), b''), 258: square(terrain(), b'\0'),
                             259: square(terrain(), group(3) + b'\0'),
                             260: square(bridge, group(2, (0, 10, 0)) + b'\0')})
        for n, name in product((0, 4), gc_probe.DECODING_VARIANTS):
            with self.subTest(name=name, workers=n):
                result = gc_probe.world_trial(root, n, name)
                self.assertNotIn('error', result)
                c = result['coverage']
                self.assertEqual((c['empty_scenery'], c['decoded_locs'], c['below_ground']), (3, 1, 1))
                self.assertEqual((c['loc_squares'], c['placements'], c['ready_squares']), (1, 0, 4))

    def test_extended_id_smart_boundaries_all_attribute_bits_and_one_lookup_per_run(self):
        # 127 and 128 straddle the short-smart boundary. A multiple of
        # 32767 requires a final zero continuation, distinct from the file end.
        data = (group(2, (126, 10, 3), (253, 9, 2)) + group(32767, (0, 1, 1)) +
                group(4 * 32767 + 2, (16383, 63, 3), (16383, 0, 0)) + b'\0')
        decoded = maps.decode_locs(data)
        self.assertEqual(decoded[-2], (163838, 63, 63, 3, 63, 3))
        definition = maps._decode_loc_type(b'\0')
        calls = []

        def lookup(loc_id):
            calls.append(loc_id)
            return definition

        for name in gc_probe.DECODING_VARIANTS:
            calls.clear()
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                collision = maps.CollisionFlagMap()
                locs = maps._decode_scenery(1, 1, data)
                packed, count = maps._stage_locs((1, 1), bytes(4096), locs, collision,
                                                 maps.GameMapLoader._apply_locs, lookup)
                self.assertEqual(calls, [1, 32768, 163838])
                self.assertEqual(count, 5)
                actual = (list(collision._zones.items()), packed.records, packed.walls, list(packed.zones.items()))
                if name == 'stage7c':
                    expected = actual
                self.assertEqual(actual, expected)

    def test_every_truncation_and_bad_tail_reject_even_after_a_valid_run(self):
        valid = EDGE + group(32768, (16383, 63, 3)) + b'\0'
        bad = [valid[:i] for i in range(1, len(valid))]
        bad.extend([valid + b'\0', EDGE + b'\xff\xff', EDGE + b'\x80',
                    group(2, (16384, 1, 0)) + b'\0', b'\x02\x80', EDGE + b'\x01\x01'])
        for name in gc_probe.DECODING_VARIANTS:
            with gc_probe.preparation_variant(name):
                for data in bad:
                    with self.subTest(name=name, data=data), self.assertRaisesRegex(
                            maps.MapDataError, r'Invalid scenery \(1,1\)'):
                        locs = maps._decode_scenery(1, 1, data)
                        maps._stage_locs((1, 1), bytes(4096), locs, maps.CollisionFlagMap(),
                                         maps.GameMapLoader._apply_locs, lambda _: None)

    def test_truncated_two_byte_coordinate_keeps_production_error_and_offset(self):
        data = EDGE + b'\x01\x80'
        with self.assertRaises(maps.MapDataError) as original:
            maps._decode_scenery(1, 1, data)
        for name in gc_probe.DECODING_VARIANTS:
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                with self.assertRaises(maps.MapDataError) as raised:
                    locs = maps._decode_scenery(1, 1, data)
                    maps._stage_locs((1, 1), bytes(4096), locs, maps.CollisionFlagMap(),
                                     maps.GameMapLoader._apply_locs, lambda _: None)
                self.assertEqual(str(raised.exception), str(original.exception))

    def test_ordered_publication_bridges_duplicates_and_every_collision_contribution(self):
        groups = sample()
        groups[257] = square(terrain(), EDGE + b'\0')
        root = self.fixture(groups)
        for n, name in product((0, 4), gc_probe.DECODING_VARIANTS):
            with self.subTest(name=name, workers=n), gc_probe.preparation_variant(name):
                loader = self.loader(root)
                loader.collision.change_occupancy(128, 64, 0, 1, flags.BLOCK_NPCS, 2)
                loader.prepare_world(workers=n)
                self.assertTrue(loader.world_ready)
                self.assertEqual(loader.loc_angles[127, 64, 0, 1], (10, 0))
                self.assertEqual(loader.static_locs[127, 64, 0, 1], dict(id=1, shape=9, angle=3))
                self.assertEqual(list(loader._loc_squares[1, 1].walls), [0, 1])
                self.assertEqual(loader.loc_angles[129, 66, 0, 1], (0, 2))
                self.assertEqual(loader.collision.get(128, 64, 0),
                                 flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER | flags.LOC |
                                 flags.LOC_PROJ_BLOCKER | flags.LOC_ROUTE_BLOCKER | flags.BLOCK_NPCS)
                if name == 'stage7c' and not n:
                    expected = snapshot(loader)
                self.assertEqual(snapshot(loader), expected)

    def test_probe_counts_match_ordinary_probe_including_missing_and_skipped_placements(self):
        groups = sample()
        groups[257] = square(terrain(), EDGE + b'\0')
        groups[260] = square(terrain((1, 0, 0, [51])), group(3, (0, 0, 0), (0, 10, 0)) + b'\0')
        root = self.fixture(groups)
        expected = gc_probe.world_trial(root, 0)['coverage']
        self.assertEqual((expected['missing_definitions'], expected['below_ground']), (2, 1))
        for n, name in product((0, 4), gc_probe.DECODING_VARIANTS):
            with self.subTest(name=name, workers=n):
                result = gc_probe.world_trial(root, n, name)
                self.assertIn('error', result)
                self.assertEqual(result['coverage'], expected)

    def test_late_decode_failure_discards_private_collision_water_and_index(self):
        root = self.fixture({257: square(terrain((0, 0, 0, [2, 6])), EDGE + b'\x80')})
        for n, name in product((0, 4), gc_probe.DECODING_VARIANTS):
            with self.subTest(name=name, workers=n), gc_probe.preparation_variant(name):
                loader = self.loader(root)
                with self.assertRaisesRegex(maps.WorldPreparationError, 'Invalid scenery'):
                    loader.prepare_world(workers=n)
                self.assertFalse(loader._water_tiles or loader._loc_squares or loader._loaded_squares)
                self.assertFalse(loader.world_ready or loader.loc_angles or loader.static_locs)
                self.assertEqual(loader.collision.get_static(128, 64, 0), -1)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))

    def test_interrupt_after_first_run_restores_hooks_and_joins_workers(self):
        root = self.fixture({257: square(terrain(), EDGE + b'\0')})
        from tools import decoding_candidates
        read = maps.read_incr_short_smart
        original = maps.decode_locs, maps._stage_locs, maps.GameMapLoader._apply_locs, maps.ZoneLocMap

        def interrupt(data, pos):
            if pos:
                raise KeyboardInterrupt
            return read(data, pos)

        for n, name in product((0, 4), gc_probe.DECODING_VARIANTS):
            with (self.subTest(name=name, workers=n), patch.object(maps, 'read_incr_short_smart', interrupt),
                  patch.object(decoding_candidates, 'read_incr_short_smart', interrupt)):
                with self.assertRaises(KeyboardInterrupt):
                    gc_probe.world_trial(root, n, name)
                self.assertEqual((maps.decode_locs, maps._stage_locs, maps.GameMapLoader._apply_locs,
                                  maps.ZoneLocMap), original)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
