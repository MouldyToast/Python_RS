"""Strict scenery streams, ID runs, ordered publication and interrupted preparation."""
from threading import enumerate as threads
from unittest.mock import patch

import gc_probe
from engine.map import map_loader as maps
from engine.routefinder import collision_flags as flags
from tests.test_parallel_world import WorldFixture, sample, snapshot, square
from tests.test_static_world import terrain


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


class DecodingTests(WorldFixture):
    def test_cursor_uses_full_reader_only_for_long_coordinates(self):
        data = group(32768, (126, 63, 3), (253, 1, 2), (253, 0, 0)) + b'\0'
        expected = [(32767, 1, 62, 0, 63, 3), (32767, 3, 61, 0, 1, 2), (32767, 3, 61, 0, 0, 0)]
        with patch.object(maps, 'read_short_smart', wraps=maps.read_short_smart) as reader:
            self.assertEqual(maps.decode_locs(data), expected)
            reader.assert_called_once_with(data, 5)

    def test_empty_stream_empty_runs_and_all_below_ground(self):
        bridge = terrain((1, 0, 0, [51]))
        root = self.fixture({257: square(terrain(), b''), 258: square(terrain(), b'\0'),
                             259: square(terrain(), group(3) + b'\0'),
                             260: square(bridge, group(2, (0, 10, 0)) + b'\0')})
        for n in (0, 4):
            with self.subTest(workers=n):
                result = gc_probe.world_trial(root, n)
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

        packed, count = maps._stage_locs((1, 1), bytes(4096), decoded, maps.CollisionFlagMap(),
                                         maps.GameMapLoader._apply_locs, lookup)
        self.assertEqual(calls, [1, 32768, 163838])
        self.assertEqual(count, 5)
        self.assertEqual(len(packed.records), 4)
        self.assertEqual(list(packed.walls), [1, 2, 3])
        self.assertIsNotNone(packed.find(63, 63, 3, 163838))

    def test_every_truncation_and_bad_tail_reject_even_after_a_valid_run(self):
        valid = EDGE + group(32768, (16383, 63, 3)) + b'\0'
        bad = [valid[:i] for i in range(1, len(valid))]
        bad.extend([valid + b'\0', EDGE + b'\xff\xff', EDGE + b'\x80',
                    group(2, (16384, 1, 0)) + b'\0', b'\x02\x80', EDGE + b'\x01\x01'])
        for data in bad:
            with self.subTest(data=data), self.assertRaisesRegex(maps.MapDataError, r'Invalid scenery \(1,1\)'):
                maps._decode_scenery(1, 1, data)

    def test_truncated_two_byte_coordinate_reports_byte_offset(self):
        with self.assertRaisesRegex(maps.MapDataError, f'offset {len(EDGE) + 1}'):
            maps._decode_scenery(1, 1, EDGE + b'\x01\x80')

    def test_ordered_publication_bridges_duplicates_and_every_collision_contribution(self):
        groups = sample()
        groups[257] = square(terrain(), EDGE + b'\0')
        root = self.fixture(groups)
        for n in (0, 4):
            with self.subTest(workers=n):
                loader = self.open_loader(root)
                loader._loc_types[1]['break_route_finding'] = True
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
                if n == 0:
                    expected = snapshot(loader)
                else:
                    self.assertEqual(snapshot(loader), expected)

    def test_probe_counts_missing_and_skipped_placements(self):
        groups = sample()
        groups[257] = square(terrain(), EDGE + b'\0')
        groups[260] = square(terrain((1, 0, 0, [51])), group(3, (0, 0, 0), (0, 10, 0)) + b'\0')
        root = self.fixture(groups)
        for n in (0, 4):
            with self.subTest(workers=n):
                result = gc_probe.world_trial(root, n)
                self.assertIn('error', result)
                coverage = result['coverage']
                self.assertEqual((coverage['missing_definitions'], coverage['below_ground']), (2, 1))
                if n == 0:
                    expected = coverage
                else:
                    self.assertEqual(coverage, expected)

    def test_late_decode_failure_discards_private_collision_water_and_index(self):
        root = self.fixture({257: square(terrain((0, 0, 0, [2, 6])), EDGE + b'\x80')})
        for n in (0, 4):
            with self.subTest(workers=n):
                loader = self.open_loader(root)
                with self.assertRaisesRegex(maps.WorldPreparationError, 'Invalid scenery'):
                    loader.prepare_world(workers=n)
                self.assertFalse(loader._water_tiles or loader._loc_squares or loader._loaded_squares)
                self.assertFalse(loader.world_ready or loader.loc_angles or loader.static_locs)
                self.assertEqual(loader.collision.get_static(128, 64, 0), -1)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))

    def test_interrupt_after_first_run_restores_hooks_and_joins_workers(self):
        root = self.fixture({257: square(terrain(), EDGE + b'\0')})
        read = maps.read_incr_short_smart
        original = maps._decode_scenery, maps._build_scenery, maps.decode_terrain

        def interrupt(data, pos):
            if pos:
                raise KeyboardInterrupt
            return read(data, pos)

        for n in (0, 4):
            with self.subTest(workers=n), patch.object(maps, 'read_incr_short_smart', interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    gc_probe.world_trial(root, n)
                self.assertEqual((maps._decode_scenery, maps._build_scenery, maps.decode_terrain), original)
                self.assertFalse(any(t.name.startswith('world-map') for t in threads()))
