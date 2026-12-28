"""Static world decoding, application and startup readiness contracts. No game cache required."""
from contextlib import redirect_stderr, redirect_stdout
import gc
import gzip
from hashlib import sha256
from io import StringIO
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zlib import crc32

import config
import gc_probe
from api.cache import cache_store
from engine.game.loc_world import LocWorld, _lookup_loc
from engine.map import map_loader
from engine.routefinder import collision_flags as flags


def terrain(*records):
    """Tile records are (plane, x, z, opcode words), with implicit end opcodes."""
    data = bytearray(32768)
    for plane, x, z, words in sorted(records, reverse=True):
        offset = 2 * (plane * 4096 + x * 64 + z)
        data[offset:offset] = pack(f'>{len(words)}H', *words)
    return bytes(data)


def group_data(*files):
    if len(files) == 1:
        return files[0]
    lengths = [0, *map(len, files)]
    return (b''.join(files) + b''.join(pack('>i', b - a) for a, b in zip(lengths, lengths[1:]))
            + b'\x01')


def container(data):
    return b'\x00' + pack('>I', len(data)) + data


def fixture_loader(groups):
    class Cache:
        def read_group(self, archive, group):
            if archive == 5 and group in groups:
                return container(group_data(*groups[group]))

    loader = map_loader.GameMapLoader(Cache())
    loader._maps_index.group_file_ids = {g: list(range(len(f))) for g, f in groups.items()}
    loader._loc_types = {1: map_loader._decode_loc_type(b'\0')}
    return loader


class StaticWorldTests(unittest.TestCase):
    def test_walkable_absent_roof_water_and_bridge_column(self):
        data = terrain((0, 0, 0, [82]), (0, 1, 2, [2, 6, 50]),
                       (0, 1, 3, [2, 196]), (0, 16, 0, [82]), (1, 1, 2, [51]),
                       (2, 1, 2, [54]), (1, 1, 3, [2, 6]))
        loader = fixture_loader({257: (data, b'\0')})
        loader.load_square(1, 1)
        collision = loader.collision
        self.assertEqual(collision.get_static(80, 64, 0), 0)  # only a coloured tile in this zone
        self.assertTrue(loader.can_travel(0, 64, 64, 1, 0))
        self.assertEqual(collision.get_static(72, 64, 0), -1)
        self.assertFalse(loader.can_travel(0, 71, 64, 1, 0))
        self.assertTrue(loader.is_water(65, 66, 0))
        self.assertFalse(loader.is_water(65, 66, 1))
        self.assertFalse(loader.is_water(65, 67, 0))
        self.assertEqual(collision.get_static(65, 66, 0), 0)
        self.assertEqual(collision.get_static(65, 66, 1), flags.ROOF | flags.BLOCK_WALK)
        self.assertFalse(collision.is_zone_allocated(65, 66, 3))
        loader = fixture_loader({})
        collision = loader.collision
        tiles = map_loader.decode_terrain(data)
        placed = loader.apply_square(map_loader.DecodedMap(
            1, 1, tiles, [(1, 1, 2, p, 10, 0) for p in range(3)]))
        self.assertEqual(placed, 2)
        self.assertEqual(set(loader.loc_angles), {(65, 66, 0, 1), (65, 66, 1, 1)})
        self.assertEqual(collision.get_static(65, 66, 0), flags.LOC | flags.LOC_PROJ_BLOCKER)
        self.assertFalse(collision.is_zone_allocated(65, 66, 3))

    def test_door_gate_and_rotated_stairs_lookup_and_collision(self):
        loader = fixture_loader({})
        door, gate, stairs = 32464, 1727, 56230
        loader._loc_types = {
            door: map_loader._decode_loc_type(b'\0'),
            gate: map_loader._decode_loc_type(bytes([18, 0])),  # projectile pass
            stairs: map_loader._decode_loc_type(bytes([14, 2, 15, 3, 0])),
        }
        loader.apply_square(map_loader.DecodedMap(1, 1, bytearray(16384), [
            (door, 2, 2, 0, 0, 3), (gate, 4, 4, 0, 0, 0), (stairs, 8, 8, 0, 10, 1)]))
        world = LocWorld(loader.collision, loader._loc_types)
        world.static_locs, world.loc_angles = loader.static_locs, loader.loc_angles
        self.assertEqual(_lookup_loc(world, 66, 66, 0, door), (0, 3))
        self.assertEqual(_lookup_loc(world, 68, 68, 0, gate), (0, 0))
        self.assertEqual(_lookup_loc(world, 72, 72, 0, stairs), (10, 1))
        self.assertEqual(len(world.static_locs), 2)
        self.assertEqual(set(loader.nearby_loc_keys(72, 72, 0, 1)), {(72, 72, 0, stairs)})
        mask = loader.collision.get_static
        self.assertEqual(mask(66, 65, 0), flags.WALL_NORTH | flags.WALL_NORTH_PROJ_BLOCKER)
        self.assertEqual(mask(67, 68, 0), flags.WALL_EAST)
        self.assertFalse(loader.can_travel(0, 68, 68, -1, 0))
        for x in range(72, 76):
            for z in range(72, 75):
                expected = flags.LOC | flags.LOC_PROJ_BLOCKER if x < 75 and z < 74 else 0
                self.assertEqual(mask(x, z, 0), expected)

    def test_neighbour_order_preserves_wall_footprint_roof_and_occupancy(self):
        # Loc 1 at (63,0) facing east, then a 2x1 centrepiece at (63,1).
        west = terrain((0, 63, 0, [82])), bytes([2, 0x8f, 0xc1, 2, 2, 40, 0, 0])
        east = terrain((0, 0, 0, [82]), (0, 0, 1, [53])), b'\0'
        zones = []
        for order in ((1, 2), (2, 1)):
            loader = fixture_loader({257: west, 513: east})
            loader._loc_types[1]['width'] = 2
            collision = loader.collision
            collision.change_occupancy(128, 65, 0, 1, flags.BLOCK_NPCS, 1)
            for mx in order:
                self.assertFalse(loader.is_square_ready(mx, 1))
                self.assertTrue(loader.load_square(mx, 1))
            self.assertEqual(collision.get_static(127, 64, 0), flags.WALL_EAST | flags.WALL_EAST_PROJ_BLOCKER)
            self.assertEqual(collision.get_static(128, 64, 0), flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)
            expected = flags.ROOF | flags.LOC | flags.LOC_PROJ_BLOCKER
            self.assertEqual(collision.get_static(128, 65, 0), expected)
            self.assertEqual(collision.get(128, 65, 0), expected | flags.BLOCK_NPCS)
            zones.append(collision._zones)
        self.assertEqual(*zones)

    def test_decode_is_independent_and_completion_is_idempotent(self):
        data = terrain((0, 0, 0, [2, 6]), (1, 1, 2, [51]))
        # Plane 0 under the bridge is skipped, plane 1 becomes a ground-level wall.
        locs = bytes([2, 67, 40, 0x90, 0x01, 2, 0, 0])
        loader = fixture_loader({257: (data + b'\0', locs)})
        buffer = loader.read_map_buffer(1, 1)
        with patch.object(loader._cache, 'read_group', side_effect=AssertionError('unexpected read')):
            decoded = map_loader.decode_map(buffer)
            self.assertFalse(loader.is_square_ready(1, 1))
            self.assertFalse(loader.is_water(64, 64, 0))
            self.assertFalse(loader.collision.zone_count or loader._loc_squares)
            self.assertEqual(loader.apply_square(decoded), 1)
            self.assertTrue(loader.is_square_ready(1, 1))
            self.assertTrue(loader.is_water(64, 64, 0))
            self.assertEqual(loader.collision.get_static(64, 64, 0), 0)
            self.assertEqual(loader.collision.get_static(72, 64, 0), -1)
            self.assertEqual(loader.loc_angles[65, 66, 0, 1], (0, 2))
            self.assertFalse(loader.collision.is_zone_allocated(65, 66, 3))
            self.assertEqual(loader.apply_square(decoded), 0)
            self.assertTrue(loader.load_square(1, 1))
            self.assertEqual(len(loader.static_locs), 1)
            self.assertEqual(len(loader.loc_angles), 1)

    def test_absent_reserved_and_non_map_are_never_ready(self):
        loader = fixture_loader({257: (terrain(), b''), 25287: (bytes(3),) * 38,
                                 25600: (terrain(), b'\0')})
        with patch.object(loader._cache, 'read_group', side_effect=AssertionError('unexpected read')):
            for key in ((0, 0), (1, -1), (0, 257), (100, 0), (-1, 0)):
                self.assertFalse(loader.load_square(*key))
        self.assertFalse(loader.load_square(*divmod(25287, 256)))
        self.assertFalse(loader._loaded_squares)
        with self.assertLogs(map_loader.logger, level='INFO') as logs:
            loader.load_area(64, 64, radius=1)
        self.assertIn('Loaded 1 mapsquares', logs.output[-1])
        self.assertEqual(loader._loaded_squares, {(1, 1)})
        self.assertEqual(loader.collision.zone_count, 0)

    def test_corrupt_and_incomplete_inputs_can_retry_without_publishing(self):
        wet = terrain((0, 0, 0, [2, 6]))
        for files in ((wet,), (wet[:-2], b'\0'), (wet[:-2] + b'\0\1', b'\0'),
                      (wet, b'\1\x80'), (wet, b'\2\1\x28\0'), (wet, b'\0\2\0\0'),
                      (wet, b'\2\xc0\1\0\0\0'), (wet, bytes([2, 1, 2, 0, 1, 2, 40, 0, 0]))):
            with self.subTest(lengths=list(map(len, files))):
                groups = {257: files}
                loader = fixture_loader(groups)
                with self.assertRaises(map_loader.MapDataError):
                    loader.load_square(1, 1)
                self.assertFalse(loader.is_square_ready(1, 1))
                self.assertFalse(loader.collision.zone_count or loader._water_tiles or loader._loc_squares)
                self.assertFalse(loader.loc_angles or loader.static_locs)
                groups[257] = (wet, b'\0')
                loader._maps_index.group_file_ids[257] = [0, 1]
                self.assertTrue(loader.load_square(1, 1))
                self.assertTrue(loader.is_water(64, 64, 0))

    def test_indexed_read_failures_and_crc_validation(self):
        files = (terrain(), b'\0')
        loader = fixture_loader({257: files})
        raw = container(group_data(*files))
        loader._maps_index.group_crcs[257] = crc32(raw)
        for corrupt in (None, b'', raw[:-1], raw[:-1] + b'\x02'):
            with patch.object(loader._cache, 'read_group', return_value=corrupt):
                with self.assertRaises(map_loader.MapDataError):
                    loader.load_square(1, 1)
            self.assertFalse(loader.is_square_ready(1, 1))
        with patch.object(loader._cache, 'read_group', return_value=raw + b'\0\1'):
            self.assertTrue(loader.load_square(1, 1))

    def test_failed_definition_load_is_retryable(self):
        loader = fixture_loader({257: (terrain(), bytes([2, 1, 2, 0, 0]))})
        definitions, loader._loc_types = loader._loc_types, None
        with patch.object(map_loader, "load_loc_types", side_effect=[{}, definitions]):
            with self.assertRaisesRegex(map_loader.MapDataError, 'location definitions'):
                loader.load_square(1, 1)
            self.assertFalse(loader.is_square_ready(1, 1))
            self.assertFalse(loader.collision.zone_count)
            self.assertTrue(loader.load_square(1, 1))
        self.assertEqual(loader.loc_angles[64, 64, 0, 1], (0, 2))

    def test_staging_and_publication_failure_leave_neighbour_intact(self):
        west = terrain((0, 63, 0, [2, 6])), bytes([2, 0x8f, 0xc1, 2, 0, 0])
        loader = fixture_loader({257: west, 513: (terrain((0, 0, 0, [53])), b'\0')})
        loader.load_square(2, 1)
        for owner, name in ((loader, '_apply_terrain'), (loader, '_apply_locs'),
                            (loader.static_locs, 'register')):
            original = getattr(owner, name)

            def interrupted(*args):
                original(*args)
                self.assertFalse(loader.is_square_ready(1, 1))
                raise RuntimeError('interrupted')

            with self.subTest(phase=name), patch.object(owner, name, side_effect=interrupted):
                with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                    loader.load_square(1, 1)
                self.assertEqual(loader._loaded_squares, {(2, 1)})
                self.assertFalse(loader._water_tiles or loader._loc_squares)
                self.assertFalse(loader.loc_angles or loader.static_locs)
                self.assertEqual(loader.collision.zone_count, 1)
                self.assertEqual(loader.collision.get_static(128, 64, 0), flags.ROOF)
        self.assertTrue(loader.load_square(1, 1))
        self.assertTrue(loader.is_water(127, 64, 0))
        self.assertEqual(len(loader.static_locs), 1)
        self.assertEqual(loader.collision.get_static(128, 64, 0),
                         flags.ROOF | flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)


def disk_fixture(path, maps):
    """Write tiny JS5 indexes and disk sectors. A None container simulates a hole."""
    archives = {2: {6: ([1], container(b'\0'))}, 5: maps}
    references = {}
    for archive, entries in archives.items():
        ids = sorted(entries)
        table = bytearray(pack('>BIBH', 7, 1, 4, len(ids)))
        for group, previous in zip(ids, [0] + ids):
            table.extend(pack('>H', group - previous))
        for group in ids:
            table.extend(pack('>I', crc32(entries[group][1] or b'')))
        table.extend(bytes(12 * len(ids)))  # lengths and versions
        for group in ids:
            table.extend(pack('>H', len(entries[group][0])))
        for group in ids:
            files = entries[group][0]
            for file_id, previous in zip(files, [0] + files):
                table.extend(pack('>H', file_id - previous))
        references[archive] = ([], container(table))
    archives[255] = references
    disk = bytearray(520)
    for archive, entries in archives.items():
        idx = bytearray((max(entries) + 1) * 6)
        for group, (_, raw) in entries.items():
            if raw is None:
                continue
            block = len(disk) // 520
            idx[6*group:6*group+6] = len(raw).to_bytes(3) + block.to_bytes(3)
            for i in range(0, len(raw), 512):
                block += 1
                following = block if i + 512 < len(raw) else 0
                disk.extend(pack('>HH', group, i // 512) + following.to_bytes(3) + bytes([archive]))
                disk.extend(raw[i:i+512].ljust(512, b'\0'))
        (path / f'main_file_cache.idx{archive}').write_bytes(idx)
    (path / 'main_file_cache.dat2').write_bytes(disk)
    return {str(a): sha256(raw).hexdigest() for a, (_, raw) in references.items()}


class WorldPreparationTests(unittest.TestCase):
    def loader(self, maps):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        hashes = disk_fixture(self.root, maps)
        self.enterContext(patch.dict(config.GAME_CACHE, referenceHashes=hashes))
        cache = cache_store.CacheStore(self.root)
        self.addCleanup(cache.close)
        return map_loader.GameMapLoader(cache)

    def test_global_terrain_barrier_and_cross_square_collision(self):
        west = terrain((0, 63, 0, [82]))
        east = terrain((0, 0, 0, [82]), (0, 0, 1, [53]), (0, 1, 2, [2, 6]), (1, 1, 2, [51]))
        loader = self.loader({
            257: ([0, 1], container(group_data(west, bytes([2, 0x8f, 0xc1, 2, 2, 40, 0, 0])))),
            513: ([0, 1], container(group_data(east, bytes([2, 67, 40, 0x90, 1, 2, 0, 0])))),
            514: ([0, 1], container(group_data(terrain(), b''))),
        })
        loader._ensure_loc_types()[1]['width'] = 2
        collision = loader.collision
        collision.change_occupancy(128, 65, 0, 1, flags.BLOCK_NPCS, 1)
        events = []
        apply = loader._apply_terrain
        decode = map_loader.decode_locs

        def ground(mx, mz, *args):
            self.assertFalse(loader._loaded_squares)
            events.append((mx, mz))
            return apply(mx, mz, *args)

        def scenery(data):
            self.assertFalse(loader.world_ready)
            events.append('decode')
            return decode(data)

        with patch.object(loader, '_apply_terrain', ground), patch.object(map_loader, 'decode_locs', scenery):
            loader.prepare_world()
        self.assertEqual(events, [(1, 1), (2, 1), (2, 2), 'decode', 'decode'])
        self.assertTrue(loader.world_ready)
        self.assertEqual(loader._loaded_squares, {(1, 1), (2, 1), (2, 2)})
        self.assertEqual(collision.get_static(128, 64, 0), flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)
        mask = flags.ROOF | flags.LOC | flags.LOC_PROJ_BLOCKER
        self.assertEqual(collision.get(128, 65, 0), mask | flags.BLOCK_NPCS)
        world = LocWorld(collision, loader._loc_types)
        world.loc_del(127, 65, 0, 1, 10, 0)
        self.assertEqual(collision.get(128, 65, 0), flags.ROOF | flags.BLOCK_NPCS)
        world.loc_add(127, 65, 0, 1, 10, 0)
        self.assertEqual(collision.get(128, 65, 0), mask | flags.BLOCK_NPCS)
        self.assertTrue(loader.is_water(129, 66, 0))
        self.assertEqual(loader.loc_angles[129, 66, 0, 1], (0, 2))
        self.assertNotIn((129, 66, 1, 1), loader.loc_angles)

    def test_prepared_instances_and_web_counters_without_cache_access(self):
        from api.instances.instance_region import InstanceRegionManager

        data = group_data(terrain((0, 0, 0, [82])), bytes([2, 1, 2, 0, 0]))
        loader = self.loader({257: ([0, 1], container(data))})
        loader.prepare_world()
        manager = InstanceRegionManager(loader)
        processor = SimpleNamespace(map_loader=loader, process=lambda session: None)
        cycle = SimpleNamespace(post_tick_process=SimpleNamespace(build_area=processor))
        phases = gc_probe.Phases()
        with patch.object(loader._cache, 'read_group', side_effect=AssertionError), phases.restore:
            areas = gc_probe.BuildAreas(phases, cycle)
            loader.prepare_world()
            region = manager.allocate([257])
            self.assertIn((region.base_x, region.base_z, 0, 1), loader.static_locs)
            manager.free(region)
            room = manager.allocate_zoned([(0, 0, 1, 8, 8, 0, 1)], 1, 1)
            self.assertEqual(room.slot, region.slot)
            self.assertEqual(len(loader.loc_angles), 2)
            manager.free(room)
            self.assertEqual(len(loader.loc_angles), 1)
            self.assertIn('scan=0 square=0 terrain=0 tiles=0 locs=0 place=0', ' '.join(areas.lines(0)))
            # Even a call made outside build-area processing must be visible.
            self.assertFalse(loader.load_square(1, 2))
            self.assertEqual(areas.maps, {'square': 1})

    def test_incomplete_world_is_never_published(self):
        maps = {257: ([0, 1], None),
                258: ([0, 1], container(group_data(terrain(), b'\x01'))),
                259: ([0, 1], container(group_data(terrain(), bytes([3, 1, 2, 0, 0])))),
                260: ([0, 1], container(group_data(terrain(), b'')))}
        loader = self.loader(maps)
        with self.assertRaisesRegex(map_loader.WorldPreparationError, '5/257.*5/258.*5/259'):
            loader.prepare_world()
        self.assertFalse(loader.world_ready)
        self.assertEqual(loader._loaded_squares, {(1, 4)})

    def test_silent_skip_or_unpublished_square_blocks_readiness(self):
        for method in ('_prepare_terrain', '_complete_square'):
            with self.subTest(method=method):
                loader = self.loader({257: ([0, 1], container(group_data(terrain(), b'')))})
                with patch.object(loader, method, return_value=None), self.assertRaisesRegex(
                        map_loader.WorldPreparationError, '5/257'):
                    loader.prepare_world()
                self.assertFalse(loader.world_ready)

    def test_failed_startup_closes_cache_before_instances_or_network(self):
        from game_server import OsrsServer

        cache = self.loader({257: ([0, 1], None)})._cache
        with (patch('game_server.CacheStore', return_value=cache),
              patch('api.cache.world_entity_repository.WorldEntityRepository'),
              patch('api.sailing.sailing_content.validate_sailing_boat_scenes'),
              patch('api.cache.db_repository.DbRepository'),
              patch('api.cache.catalog_tables.read_catalog_tables'),
              patch('api.instances.instance_region.InstanceRegionManager') as instances,
              patch('asyncio.start_server') as listen):
            with self.assertRaisesRegex(map_loader.WorldPreparationError, '5/257'):
                OsrsServer(self.root, rsa_key=object())
            instances.assert_not_called()
            listen.assert_not_called()
            self.assertTrue(cache._dat_file.closed)


class WorldProbeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(config, 'LOGS_DIR', self.root))
        self.enterContext(patch.object(sys, 'argv', ['gc_probe.py', 'world', '--cache', str(self.root)]))

    def invoke(self, expected):
        def hook_state():
            return (map_loader.decode_terrain, cache_store.decompress, list(gc.callbacks),
                    map_loader.logger.disabled, cache_store.logger.disabled)

        original = hook_state()
        with redirect_stdout(StringIO()) as console, redirect_stderr(StringIO()):
            code = gc_probe.main()
        self.assertEqual(original, hook_state())
        reports = list(self.root.glob('gc-world-*.txt'))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text(encoding='utf-8')
        self.assertEqual(code, expected, text)
        self.assertNotIn('group mx mz status', console.getvalue())
        return text

    def test_offline_command_counts_timings_and_edges(self):
        # Two identical walls at one key. The placement count must not be a dict length.
        data = group_data(terrain((0, 0, 0, [2, 6])), bytes([2, 1, 2, 1, 2, 0, 0]), b'', b'', b'')
        compressed = gzip.compress(data)
        maps = {
            257: ([0, 1, 2, 3, 4], pack('>BII', 2, len(compressed), len(data)) + compressed),
            258: ([0, 1], container(group_data(terrain(), b''))),
            25287: (list(range(38)), container(group_data(*([bytes(3)] * 38)))),
            25599: ([0, 1], container(group_data(terrain(), b'\0'))),
            25600: ([0, 1], None),
        }
        with (patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(self.root, maps)),
              patch.object(map_loader.GameMapLoader, 'load_square', side_effect=AssertionError)):
            text = self.invoke(0)
        for part in ('archive5=5 valid_static=3 decoded=3 skipped=2 failed=0',
                     'empty_scenery=2 non_map=1 instance=1', '25599 99 255 ok',
                     'decoded_locs=2 placements=2 walls=2', 'static_locs=1 loc_angles=1',
                     'loc_squares=1 indexed_keys=1 water_bitsets=1 water_payload_bytes=512',
                     'below_ground=0 missing_definitions=0 repeated_keys=1 repeated_wall_keys=1',
                     'scenery_zones=1 record_bytes=8 zone_offset_bytes=4 wall_offset_bytes=4',
                     'packed_payload_bytes=16',
                     'ready_squares=3 world_ready=1', 'terrain_pass_ms=', 'scenery_pass_ms=',
                     'raw_groups=7', 'initial MiB', 'retained MiB', 'peak_rss=',
                     'GC generations', 'Success ms min=', 'median=', 'p95=', 'p99=', 'Slowest'):
            self.assertIn(part, text)
        row = next(line.split() for line in text.splitlines() if line.startswith('257 '))
        phases = dict(zip(gc_probe.WorldProbe.columns, map(float, row[5:])))
        self.assertEqual(phases.pop('defs'), 0)
        phases.pop('checks')
        self.assertAlmostEqual(sum(phases.values()), float(row[4]), delta=0.001)

    def test_bridge_skips_are_separate_from_missing_definitions(self):
        # The ground entry drops below plane 0. The plane-1 object resolves to plane 0.
        tiles = terrain((1, 0, 0, [51]))
        locs = bytes([2, 1, 40, 0x90, 0x01, 40, 0, 0])
        maps = {257: ([0, 1], container(group_data(tiles, locs)))}
        with patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(self.root, maps)):
            text = self.invoke(0)
        self.assertIn('decoded_locs=2 placements=1 walls=0', text)
        self.assertIn('below_ground=1 missing_definitions=0 repeated_keys=0', text)

    def test_missing_malformed_and_partial_results_stay_out_of_successes(self):
        maps = {
            257: ([0], container(terrain())),
            258: ([1], container(b'\0')),
            259: ([0, 1], None),
            260: ([0, 1], container(group_data(b'bad', b'\0'))),
            261: ([0, 1], container(group_data(terrain(), b'\x01'))),
            262: ([0, 1], b'\x03' + bytes(8)),
            263: ([0, 1], container(b'\x00')),
            264: ([0, 1], container(group_data(terrain(), bytes([3, 1, 2, 0, 0])))),
            265: ([0, 1], container(group_data(terrain(), b'\0'))),
            266: ([0, 1], container(group_data(terrain(), b'\0'))),
        }
        hashes = disk_fixture(self.root, maps)
        with (self.root / 'main_file_cache.dat2').open('r+b') as data:
            # Corrupt the last map using its first block from the disk index.
            idx = (self.root / 'main_file_cache.idx5').read_bytes()
            data.seek(int.from_bytes(idx[-3:]) * 520 + 16)
            data.write(b'\x01')
        with patch.dict(config.GAME_CACHE, referenceHashes=hashes):
            text = self.invoke(1)
        for part in ('valid_static=1 decoded=1 skipped=1 failed=8', 'unsupported=1',
                     'missing_file=2 missing_group=1 malformed=4 incomplete=1',
                     '265 1 9 ok', '266 1 10 malformed', 'CRC mismatch', 'marked_without_completion=0', 'ready_squares=1 world_ready=0',
                     'below_ground=0 missing_definitions=1'):
            self.assertIn(part, text)

    def test_wrong_reference_aborts_and_restores_hooks(self):
        disk_fixture(self.root, {257: ([0, 1], None)})
        self.assertIn('ABORTED ValueError: Missing or mismatched reference 255/5', self.invoke(1))

    def test_interrupt_restores_hooks_and_keeps_partial_report(self):
        maps = {257: ([0, 1], container(group_data(terrain(), b'\0')))}
        with patch.dict(config.GAME_CACHE, referenceHashes=disk_fixture(self.root, maps)), \
                patch.object(map_loader.GameMapLoader, '_prepare_terrain', side_effect=KeyboardInterrupt):
            self.assertIn('ABORTED KeyboardInterrupt', self.invoke(130))

    def test_existing_modes_still_forward_arguments_and_remove_cycle_hook(self):
        from engine.game_cycle import GameCycle

        for mode, target in (('web', 'web.__main__.main'), ('main', 'main.main')):
            before = GameCycle.run_cycle
            args = ['gc_probe.py', mode, '--cache', 'cache']
            with (self.subTest(mode=mode), patch.object(sys, 'argv', args),
                  patch(target) as launch, redirect_stdout(StringIO()) as console):
                self.assertEqual(gc_probe.main(), 0)
                launch.assert_called_once_with()
                self.assertEqual(sys.argv, ['gc_probe.py', '--cache', 'cache'])
                self.assertIs(GameCycle.run_cycle, before)
                self.assertIn(f'gc-{mode}-', console.getvalue())

    def test_windows_sampler_uses_pointer_sized_working_set_and_commit(self):
        import ctypes
        from ctypes import wintypes
        from unittest.mock import Mock

        kernel = Mock()
        kernel.GetCurrentProcess.return_value = 42

        def query(handle, address, size):
            self.assertEqual(handle, 42)
            counters = address._obj
            self.assertEqual(size, 8 + 9 * ctypes.sizeof(ctypes.c_size_t))
            self.assertEqual(counters.cb, size)
            counters.WorkingSetSize = 200
            counters.PeakWorkingSetSize = 300
            counters.PrivateUsage = 400
            return 1

        kernel.K32GetProcessMemoryInfo.side_effect = query
        with (patch.object(ctypes, 'WinDLL', return_value=kernel, create=True),
              patch.object(wintypes, 'DWORD', ctypes.c_uint32),
              patch.object(sys, 'platform', 'win32')):
            sampler = gc_probe.process_memory()
            self.assertEqual(sampler(), (200, 300, 400))
