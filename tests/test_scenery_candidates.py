"""Stage 7B offline experiments compared with the production Stage 7A loader."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import enumerate as threads
import unittest
from unittest.mock import patch

import config
import gc_probe
from api.cache.cache_store import CacheStore
from api.instances.instance_region import InstanceRegionManager
from engine.game.loc_world import LocWorld
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from engine.routefinder.loc_collision import toggle_loc
from tests.test_parallel_world import sample, snapshot, square
from tests.test_static_world import disk_fixture, fixture_loader, terrain
from tools import scenery_candidates as candidates


class SceneryTests(unittest.TestCase):
    def test_isolated_bindings_and_restoration_on_interrupt(self):
        def bindings():
            return (maps.GameMapLoader._apply_locs, maps.toggle_loc, maps.ZoneLocMap.add)

        apply, toggle, store = bindings()
        for name, expected in {
            'stage7a': (apply, toggle, store),
            'definitions': (candidates.apply_definitions, toggle, store),
            'collision': (apply, candidates.add_collision, store),
            'index': (apply, toggle, candidates.add_record),
            'combined': (candidates.apply_definitions, candidates.add_collision, candidates.add_record),
        }.items():
            with self.subTest(variant=name):
                with self.assertRaises(KeyboardInterrupt), gc_probe.preparation_variant(name):
                    self.assertEqual(bindings(), expected)
                    raise KeyboardInterrupt
                self.assertEqual(bindings(), (apply, toggle, store))
                self.assertIsInstance(vars(maps.GameMapLoader)['_apply_locs'], staticmethod)

    def test_every_shape_angle_and_blocking_mode_preserves_order_and_all_masks(self):
        for shape, angle, walk, projectiles, route, dimensions in product(
                range(64), range(4), (0, 1, 2), (False, True), (False, True),
                ((1, 1), (2, 3), (0, 1))):
            args = 127, 127, 3, *dimensions, shape, angle, walk, projectiles, route
            expected, actual = maps.CollisionFlagMap(), maps.CollisionFlagMap()
            toggle_loc(expected, *args)
            candidates.add_collision(actual, *args)
            self.assertEqual(list(actual._zones.items()), list(expected._zones.items()), args)

    def test_id_runs_count_every_missing_placement_even_below_ground(self):
        definitions = {1: maps._decode_loc_type(b'\0'), 3: maps._decode_loc_type(b'\x11\0')}
        # The bridge at (0,0) skips the first placement. The level-1 placement
        # lowers to ground. Two placements of missing ID 2 must both be counted.
        locs = maps.decode_locs(bytes([2, 1, 40, 0x90, 1, 40, 0,
                                      1, 1, 40, 1, 40, 0, 1, 2, 40, 0, 0]))
        self.assertEqual([loc[0] for loc in locs], [1, 1, 2, 2, 3])
        bridges = bytearray(4096)
        bridges[0] = flags.TILE_LINK_BELOW
        calls = []

        def lookup(loc_id):
            calls.append(loc_id)
            return definitions.get(loc_id)

        for variant in gc_probe.SCENERY_VARIANTS:
            calls.clear()
            with self.subTest(variant=variant), gc_probe.preparation_variant(variant):
                collision = maps.CollisionFlagMap()
                result = maps.GameMapLoader._apply_locs(
                    (1, 1), bridges, locs, collision, maps.ZoneLocMap(), lookup)
                self.assertEqual(result, (2, 2))
                self.assertEqual(calls, [1, 2, 3] if variant in ('definitions', 'combined')
                                 else [1, 1, 2, 2, 3])
                self.assertTrue(collision.get_static(64, 64, 0) & flags.LOC)
                self.assertEqual(collision.get_static(64, 65, 0), 0)

    def test_interleaved_duplicates_keep_all_collision_and_independent_last_geometry(self):
        locs = [(1, 63, 0, 0, 10, 0), (2, 63, 0, 0, 0, 0),
                (1, 63, 0, 0, 0, 2), (1, 63, 0, 0, 9, 3), (1, 63, 0, 0, 11, 1)]
        for variant in gc_probe.SCENERY_VARIANTS:
            loader = fixture_loader({})
            loader._loc_types[2] = dict(loader._loc_types[1], block_range=False)
            with self.subTest(variant=variant), gc_probe.preparation_variant(variant):
                self.assertEqual(loader.apply_square(maps.DecodedMap(1, 1, bytearray(16384), locs)), 5)
                self.assertEqual(loader.loc_angles[127, 64, 0, 1], (11, 1))
                self.assertEqual(loader.static_locs[127, 64, 0, 1], dict(id=1, shape=9, angle=3))
                self.assertEqual(list(loader._loc_squares[1, 1].walls), [1, 0])
                self.assertEqual(loader.collision.get_static(128, 64, 0),
                                 flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)
                if variant == 'stage7a':
                    expected = snapshot(loader)
                self.assertEqual(snapshot(loader), expected)

    def test_ordered_world_and_runtime_edits_after_pool_shutdown(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, sample())))
        for n, variant in product((0, 4), gc_probe.SCENERY_VARIANTS):
            with self.subTest(workers=n, variant=variant):
                cache = CacheStore(root)
                self.addCleanup(cache.close)
                loader = maps.GameMapLoader(cache)
                loader._ensure_loc_types()[1].update(width=2, break_route_finding=True)
                c = loader.collision
                c.change_occupancy(128, 65, 0, 1, flags.BLOCK_NPCS, 2)
                with gc_probe.preparation_variant(variant):
                    loader.prepare_world(workers=n)
                self.assertTrue(loader.world_ready)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
                if n == 0 and variant == 'stage7a':
                    expected = snapshot(loader)
                self.assertEqual(snapshot(loader), expected)
                self.assertTrue(loader.is_water(129, 66, 0))
                with patch.object(cache, 'read_group', side_effect=AssertionError):
                    world = LocWorld(c, loader._loc_types)
                    world.loc_del(127, 65, 0, 1, 10, 0)
                    self.assertEqual(c.get(128, 65, 0), flags.ROOF | flags.BLOCK_NPCS)
                    world.loc_add(127, 65, 0, 1, 10, 0)
                    self.assertTrue(c.get(128, 65, 0) & flags.LOC_ROUTE_BLOCKER)
                    manager = InstanceRegionManager(loader)
                    for rotation in range(4):
                        room = manager.allocate_zoned([(0, 0, rotation, 15, 8, 0, rotation)], 1, 1)
                        self.assertEqual(room.slot, 0)
                        manager.free(room)
                    self.assertEqual(snapshot(loader), expected)

    def test_malformed_and_missing_definitions_block_readiness(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        groups = {257: square(terrain(), bytes([3, 1, 2, 1, 2, 0, 0])),
                  258: square(terrain(), b'\x01'), 259: square(terrain())}
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, groups)))
        for n, variant in product((0, 4), gc_probe.SCENERY_VARIANTS):
            with self.subTest(workers=n, variant=variant):
                result = gc_probe.world_trial(root, n, variant)
                self.assertIn('error', result)
                c = result['coverage']
                self.assertEqual((c['failed'], c['missing_definitions'], c['malformed']), (2, 2, 1))
                self.assertEqual((c['ready_squares'], c['world_ready']), (1, 0))
                self.assertNotIn('scenery_sha256', c)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
