"""Bounded preparation, compared with the sequential control on tiny disk fixtures."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, enumerate as threads, get_ident
import unittest
from unittest.mock import patch

import config
import gc_probe
from api.cache.cache_store import CacheStore
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from tests.test_static_world import container, disk_fixture, group_data, terrain


def square(tiles, locs=b''):
    return [0, 1], container(group_data(tiles, locs))


def sample():
    # East-facing wall and a two-tile loc cross into the next square.
    # Plane 1 lowers the eastern column onto water. Include duplicated walls.
    west = terrain((0, 63, 0, [82]))
    east = terrain((0, 0, 0, [82]), (0, 0, 1, [53]), (0, 1, 2, [2, 6]), (1, 1, 2, [51]))
    return {
        513: square(east, bytes([2, 67, 40, 0x90, 1, 2, 0, 0])),
        257: square(west, bytes([2, 0x8f, 0xc1, 2, 2, 40, 0, 0])),
        259: square(west, bytes([2, 1, 2, 1, 2, 0, 0])),
        514: square(terrain()),
        515: square(west, b'\0'),
        25287: (list(range(38)), container(group_data(*([bytes(3)] * 38)))),
    }


def snapshot(loader):
    collision = loader.collision
    return (tuple((k, tuple(v)) for k, v in collision._zones.items()),
            tuple(loader.loc_angles.items()), tuple(loader.static_locs.items()),
            tuple(loader._water_tiles.items()), loader._loaded_squares.copy(),
            gc_probe.world_digests(loader))


class ParallelWorldTests(unittest.TestCase):
    def fixture(self, groups):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(root, groups)))
        return root

    def loader(self, groups):
        cache = CacheStore(self.fixture(groups))
        self.addCleanup(cache.close)
        loader = maps.GameMapLoader(cache)
        loader._ensure_loc_types()[1]['width'] = 2
        return loader

    def test_complete_terrain_and_scenery_agree_across_worker_counts(self):
        for n in (0, 1, 2, 4, 2):
            with self.subTest(workers=n):
                loader = self.loader(sample())
                collision = loader.collision
                collision.change_occupancy(128, 65, 0, 1, flags.BLOCK_NPCS, 1)
                loader.prepare_world(workers=n)
                self.assertTrue(loader.world_ready)
                self.assertIs(loader.collision, collision)
                self.assertEqual(collision.get(128, 64, 0), flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)
                self.assertEqual(collision.get(128, 65, 0),
                                 flags.ROOF | flags.LOC | flags.LOC_PROJ_BLOCKER | flags.BLOCK_NPCS)
                self.assertTrue(loader.is_water(129, 66, 0))
                self.assertEqual(loader.loc_angles[129, 66, 0, 1], (0, 2))
                self.assertEqual(list(loader._loc_squares), [(1, 1), (1, 3), (2, 1)])
                self.assertEqual(len(loader._loaded_squares), 5)
                with patch.object(loader._cache, 'read_group', side_effect=AssertionError):
                    loader.prepare_world(workers=n)
                    self.assertFalse(loader.load_square(8, 8))
                if not n:
                    expected = snapshot(loader)
                else:
                    self.assertEqual(snapshot(loader), expected)

    def test_bounded_admission_single_owner_and_out_of_order_completion(self):
        groups = {g: square(terrain((0, 0, 0, [82])), bytes([2, 1, 2, 0, 0]))
                  for g in range(257, 268)}
        loader = self.loader(groups)
        main = get_ident()
        reads, merges, published = [], [], []
        terrain_second, scenery_second = Event(), Event()
        read, merge, publish = loader._cache.read_group, loader.collision.merge_static, loader._complete_square
        build_ground, build_locs = maps._build_terrain, maps._build_scenery

        def read_group(archive, group):
            self.assertEqual(get_ident(), main)
            if archive == 5:
                reads.append(group)
                self.assertLessEqual(len(reads) - len(merges), 4)
            return read(archive, group)

        def ground(buffer, apply):
            self.assertNotEqual(get_ident(), main)
            if buffer.mz == 1:
                self.assertTrue(terrain_second.wait(5))
            result = build_ground(buffer, apply)
            if buffer.mz == 2:
                terrain_second.set()
            return result

        def merge_static(staged):
            self.assertEqual(get_ident(), main)
            self.assertIsNot(staged, loader.collision)
            self.assertFalse(loader.world_ready)
            merges.append(tuple(staged._zones))
            return merge(staged)

        def scenery(key, *args):
            self.assertNotEqual(get_ident(), main)
            self.assertGreaterEqual(len(merges), len(groups))
            if key == (1, 1):
                self.assertTrue(scenery_second.wait(5))
            result = build_locs(key, *args)
            if key == (1, 2):
                scenery_second.set()
            return result

        def complete(key, *args):
            self.assertEqual(get_ident(), main)
            self.assertFalse(loader.is_square_ready(*key))
            published.append(key)
            return publish(key, *args)

        with (patch.object(loader._cache, 'read_group', read_group),
              patch.object(loader.collision, 'merge_static', merge_static),
              patch.object(loader, '_complete_square', complete),
              patch.object(maps, '_build_terrain', ground),
              patch.object(maps, '_build_scenery', scenery)):
            loader.prepare_world(workers=2)
        self.assertEqual(reads, sorted(groups))
        self.assertEqual(published, [divmod(g, 256) for g in sorted(groups)])
        self.assertEqual(len(merges), 2 * len(groups))
        self.assertTrue(loader.world_ready)

    def test_required_failures_aggregate_in_order_and_prevent_readiness(self):
        groups = {257: ([0, 1], None), 258: square(b'bad'),
                  259: square(terrain(), b'\x01'),
                  260: square(terrain(), bytes([3, 1, 2, 0, 0])),
                  261: square(terrain())}
        loader = self.loader(groups)
        with self.assertRaisesRegex(maps.WorldPreparationError, '5/257.*5/258.*5/259.*5/260'):
            loader.prepare_world(workers=2)
        self.assertFalse(loader.world_ready)
        self.assertEqual(loader._loaded_squares, {(1, 5)})
        self.assertFalse(loader.loc_angles or loader.static_locs)
        self.assertFalse(any(t.name.startswith('world-map') for t in threads()))

    def test_interrupt_worker_failure_and_publication_rollback(self):
        for owner, method, failure in (
                (maps, '_build_terrain', KeyboardInterrupt),
                (maps, '_build_scenery', RuntimeError),
                (None, 'register', RuntimeError)):
            with self.subTest(method=method):
                loader = self.loader(sample())
                with (patch.object(owner or loader.static_locs, method, side_effect=failure),
                      self.assertRaises(failure)):
                    loader.prepare_world(workers=2)
                self.assertFalse(loader.world_ready or loader._loaded_squares)
                self.assertFalse(loader._loc_squares or loader._water_tiles or loader.loc_angles)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))

    def test_control_and_invalid_counts_never_create_a_pool(self):
        loader = self.loader(sample())
        with patch.object(maps, 'ThreadPoolExecutor', side_effect=AssertionError):
            for n in (-1, 1.25, maps.MAX_WORLD_WORKERS + 1):
                with self.assertRaises(ValueError):
                    loader.prepare_world(workers=n)
            loader.prepare_world()

    def test_probe_compares_hashes_counts_and_restores_worker_hooks(self):
        originals = maps._build_terrain, maps._build_scenery, maps.decode_terrain
        for workers in (0, 2):
            root = self.fixture(sample())
            with (patch.object(config, 'LOGS_DIR', root), redirect_stdout(StringIO())):
                status = gc_probe.world_main(['--workers', str(workers), '--cache', str(root)])
            self.assertEqual(status, 0)
            report = next(root.glob('gc-world-*.txt')).read_text()
            self.assertIn('valid_static=5 decoded=5 skipped=1 failed=0', report)
            self.assertIn('terrain_applied=5 scenery_applied=3 empty_scenery=2 non_map=1', report)
            self.assertIn('ready_squares=5 world_ready=1', report)
            self.assertIn('decoded_locs=6 placements=5 walls=4', report)
            self.assertIn('below_ground=1 missing_definitions=0', report)
            self.assertIn('repeated_keys=1 repeated_wall_keys=1', report)
            self.assertEqual((maps._build_terrain, maps._build_scenery, maps.decode_terrain), originals)
            digests = [word for word in report.split() if '_sha256=' in word]
            self.assertEqual(len(digests), 3)
            if workers:
                self.assertEqual(digests, control)
                self.assertIn('observed_max_in_flight=4', report)
                self.assertEqual(report.count('jobs=5 jobs_per_thread='), 2)
                self.assertIn('cpu_pct=', report)
            else:
                control = digests

    def test_baseline_comparison_rejects_a_single_changed_mask(self):
        loader = self.loader(sample())
        loader.prepare_world(workers=2)
        collision = loader.collision
        expected = next(gc_probe.collision_storage(collision)).split('masks_sha256=')[1]
        with patch.object(gc_probe, 'STAGE5_MASKS', expected):
            report = ' '.join(gc_probe.collision_storage(collision, compare_stage5=True))
            self.assertIn('stage5_masks_match=1', report)
            collision.add(128, 64, 0, flags.ROOF)
            with self.assertRaisesRegex(ValueError, 'Stage 5'):
                list(gc_probe.collision_storage(collision, compare_stage5=True))

    def test_failed_parallel_probe_reports_missing_data_without_success_hash(self):
        root = self.fixture({257: ([0, 1], None), 258: square(b'bad'),
                             259: square(terrain(), bytes([3, 1, 2, 0, 0]))})
        with (patch.object(config, 'LOGS_DIR', root), redirect_stdout(StringIO()), redirect_stderr(StringIO())):
            self.assertEqual(gc_probe.world_main(['--workers', '2', '--cache', str(root)]), 1)
        report = next(root.glob('gc-world-*.txt')).read_text()
        self.assertIn('missing_group=1 malformed=1 incomplete=1', report)
        self.assertIn('ready_squares=0 world_ready=0', report)
        self.assertNotIn('masks_sha256', report)
