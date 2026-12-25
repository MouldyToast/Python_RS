"""Stage 7C comparisons with the previous Stage 7B control."""
from array import array
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from threading import enumerate as threads
import unittest
from unittest.mock import patch

import config
import gc_probe
from api.cache.cache_store import CacheStore
from api.instances.instance_region import InstanceRegionManager
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from engine.routefinder.collision_map import CollisionFlagMap
from tests.test_parallel_world import sample, snapshot, square
from tests.test_static_world import disk_fixture, terrain
from tools import merge_candidates


class MergeTests(unittest.TestCase):
    def test_isolation_and_restore(self):
        original = CollisionFlagMap.merge_static
        self.assertEqual(set(gc_probe.MERGE_VARIANTS) - {'packed_zero'}, set(merge_candidates.CANDIDATES))
        for name in gc_probe.MERGE_VARIANTS:
            with self.subTest(name=name), self.assertRaises(KeyboardInterrupt):
                with gc_probe.preparation_variant(name):
                    self.assertIs(CollisionFlagMap.merge_static,
                                  merge_candidates.CANDIDATES.get(name, original))
                    raise KeyboardInterrupt
            self.assertIs(CollisionFlagMap.merge_static, original)

    def test_empty_and_disjoint_transfer_with_walkable_zeros_and_occupancy(self):
        for name in gc_probe.MERGE_VARIANTS:
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                live, staged = CollisionFlagMap(), CollisionFlagMap()
                live.merge_static(staged)
                self.assertEqual(live.get(8, 0, 0), -1)
                live.set(0, 0, 0, flags.ROOF)
                staged.set(8, 0, 0, 0)
                staged.set(16, 0, 0, -2)
                staged.change_occupancy(8, 0, 0, 1, flags.BLOCK_PLAYERS, 1)
                live.change_occupancy(8, 0, 0, 1, flags.BLOCK_NPCS, 2)
                batch = staged._zones
                aliases = batch.copy()
                live.merge_static(staged)
                self.assertFalse(batch)
                self.assertIs(staged._zones, batch)
                for key, zone in aliases.items():
                    self.assertIs(live._zones[key], zone)
                self.assertEqual(list(live._zones), [0, 1, 2])
                self.assertEqual(live.get(16, 0, 0), -2)
                self.assertEqual(live.get_static(8, 0, 0), 0)
                self.assertEqual(live.get_static(24, 0, 0), -1)
                staged.set(8, 0, 0, flags.LOC)
                live.change_occupancy(8, 0, 0, 1, flags.BLOCK_NPCS, -1)
                self.assertEqual(live.get(8, 0, 0), flags.BLOCK_NPCS)
                self.assertEqual(staged.get(8, 0, 0), flags.LOC | flags.BLOCK_PLAYERS)
                live.change_occupancy(8, 0, 0, 1, flags.BLOCK_NPCS, -1)
                self.assertEqual(live.get(8, 0, 0), 0)

    def test_full_ordered_buffers_sparse_dense_high_bits_and_fallback_pairs(self):
        rng = Random(243)
        zeros = [0] * 64
        masks = [1 << bit for bit in range(32)] + [0xffffffff, 0xc03fffff] + [0] * 30
        dense = [rng.getrandbits(32) for _ in zeros]
        cases = [(zeros, zeros), (zeros, masks), (masks, zeros), (masks, masks),
                 (masks, masks[::-1]), (dense, dense[::-1]),
                 ([flags.ROOF] + zeros[1:], zeros[1:] + [flags.LOC_ROUTE_BLOCKER])]
        cases.extend(([a] + masks[1:], [b] + dense[1:])
                     for a, b in product((0, -1, ~flags.ROOF, 1 << 72), (1, -7, 1 << 32)))
        for name in gc_probe.MERGE_VARIANTS:
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                live, staged = CollisionFlagMap(), CollisionFlagMap()
                for zone, (left, right) in enumerate(cases):
                    for tile, (a, b) in enumerate(zip(left, right)):
                        pos = (zone * 8 + tile % 8, tile // 8, 0)
                        live.set(*pos, a)
                        staged.set(*pos, b)
                staged.set(512, 0, 0, 0)
                previous, inputs = live._zones.copy(), staged._zones.copy()
                live.merge_static(staged)
                self.assertFalse(staged._zones)
                self.assertEqual(list(live._zones), [*range(len(cases)), 64])
                for i, (a, b) in enumerate(cases):
                    out = live._zones[i]
                    self.assertEqual(list(out), [x | y for x, y in zip(a, b)])
                    self.assertEqual(list(previous[i]), a)
                    self.assertIsNot(out, previous[i])
                    if isinstance(previous[i], list) and isinstance(inputs[i], array):
                        self.assertIsInstance(out, list)
                        self.assertEqual(list(inputs[i]), b)
                    else:
                        self.assertIs(out, inputs[i])
                actual = list(live._zones.items())
                if name == 'stage7b':
                    expected = actual
                self.assertEqual(actual, expected)

    def test_exception_during_second_overlap_leaves_live_map_unpublished(self):
        class Interrupt(list):
            def __iter__(self):
                raise KeyboardInterrupt

        for name in gc_probe.MERGE_VARIANTS:
            with self.subTest(name=name), gc_probe.preparation_variant(name):
                live, staged = CollisionFlagMap(), CollisionFlagMap()
                live.set(0, 0, 0, flags.ROOF)
                live._zones[1] = Interrupt([0] * 64)
                staged.set(16, 0, 0, flags.LOC)
                staged.set(0, 0, 0, flags.LOC)
                staged.set(8, 0, 0, flags.LOC)
                original = live._zones[0]
                with self.assertRaises(KeyboardInterrupt):
                    live.merge_static(staged)
                self.assertIs(live._zones[0], original)
                self.assertEqual(live.get_static(0, 0, 0), flags.ROOF)
                self.assertEqual(live.get_static(16, 0, 0), -1)
                self.assertEqual(staged.zone_count, 3)

    def test_structure_counts_redundant_nonzero_and_both_zero(self):
        live, staged = CollisionFlagMap(), CollisionFlagMap()
        for x, (a, b) in enumerate(((1, 1), (3, 2), (0, 8), (8, 0), (1, 2))):
            live.set(x, 0, 0, a)
            staged.set(x, 0, 0, b)
        staged.set(8, 0, 0, 0)
        counts = Counter()
        merge_candidates.count_merge(counts, live, staged)
        self.assertEqual((counts['transferred'], counts['overlapping']), (1, 1))
        self.assertEqual((counts['existing_nonzero'], counts['incoming_nonzero']), (4, 4))
        self.assertEqual((counts['changed'], counts['both_zero']), (2, 59))
        lines = list(merge_candidates.structure_lines(dict(terrain=Counter(), scenery=counts)))
        self.assertIn('scenery changed=2 redundant=62 redundant_nonzero=2', lines)
        self.assertEqual(staged.zone_count, 2)

    def fixture(self, groups):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, groups)))
        return root

    def test_ordered_world_cross_square_walls_footprints_and_instance_reuse(self):
        root = self.fixture(sample())
        for n, name in product((0, 4), gc_probe.MERGE_VARIANTS):
            with self.subTest(workers=n, variant=name), gc_probe.preparation_variant(name):
                cache = CacheStore(root)
                self.addCleanup(cache.close)
                loader = maps.GameMapLoader(cache)
                loader._ensure_loc_types()[1].update(width=2, break_route_finding=True)
                loader.prepare_world(workers=n)
                self.assertTrue(loader.world_ready)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
                collision = loader.collision
                self.assertEqual(collision.get(128, 64, 0), flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)
                self.assertEqual(collision.get(128, 65, 0),
                                 flags.ROOF | flags.LOC | flags.LOC_PROJ_BLOCKER | flags.LOC_ROUTE_BLOCKER)
                if n == 0 and name == 'stage7b':
                    expected = snapshot(loader)
                self.assertEqual(snapshot(loader), expected)
                with patch.object(cache, 'read_group', side_effect=AssertionError):
                    manager = InstanceRegionManager(loader)
                    for rotation in range(4):
                        room = manager.allocate_zoned([(0, 0, rotation, 15, 8, 0, rotation)], 1, 1)
                        self.assertEqual(room.slot, 0)
                        manager.free(room)
                    self.assertEqual(snapshot(loader), expected)

    def test_bad_square_prevents_readiness(self):
        root = self.fixture({257: square(terrain(), b'\x01'), 258: square(terrain())})
        for n, name in product((0, 4), gc_probe.MERGE_VARIANTS):
            with self.subTest(workers=n, variant=name):
                result = gc_probe.world_trial(root, n, name)
                self.assertIn('error', result)
                self.assertEqual(result['coverage']['world_ready'], 0)
                self.assertEqual(result['coverage']['failed'], 1)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))

    def test_interrupt_scenery_merge_rolls_back_registration_and_joins_pool(self):
        root = self.fixture(sample())
        for n, name in product((0, 4), gc_probe.MERGE_VARIANTS):
            with self.subTest(workers=n, variant=name), gc_probe.preparation_variant(name):
                cache = CacheStore(root)
                self.addCleanup(cache.close)
                loader = maps.GameMapLoader(cache)
                merge = loader.collision.merge_static

                def interrupt(staged):
                    if loader._loc_squares:
                        raise KeyboardInterrupt
                    merge(staged)

                with patch.object(loader.collision, 'merge_static', interrupt), self.assertRaises(KeyboardInterrupt):
                    loader.prepare_world(workers=n)
                self.assertFalse(loader.world_ready or loader._loaded_squares)
                self.assertFalse(loader._loc_squares or loader._water_tiles or loader.loc_angles or loader.static_locs)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
