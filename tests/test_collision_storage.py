"""Compare packed zones with Stage 4 list writes and deterministic gameplay inputs."""
from array import array
from functools import reduce
from operator import or_
from random import Random
import unittest
from unittest.mock import patch

import gc_probe
from api.instances.instance_region import InstanceRegionManager
from engine.game.loc_world import LocWorld
from engine.game.step_validator import can_travel, MoveRestrict
from engine.map import map_loader
from engine.routefinder import collision_flags as flags
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.route_finding import find_route
from tests.test_static_world import fixture_loader


class ListMap(CollisionFlagMap):
    """Independent list mutation and merge oracle using the original addressing."""

    def set(self, x, z, level, mask):
        zone = self._zones.setdefault(self._zone_index(x, z, level), [0] * 64)
        zone[self._tile_index(x, z)] = mask

    def add(self, x, z, level, mask):
        zone = self._zones.setdefault(self._zone_index(x, z, level), [0] * 64)
        zone[self._tile_index(x, z)] |= mask

    def merge_static(self, staged):
        for key, values in staged._zones.items():
            self._zones[key] = [a | b for a, b in zip(self._zones.get(key, [0] * 64), values)]
        staged._zones.clear()


def snapshot(collision):
    return {key: tuple(values) for key, values in collision._zones.items()}


class CollisionStorageTests(unittest.TestCase):
    def test_flags_width_and_independent_allocations(self):
        masks = [v for k, v in vars(flags).items() if k.startswith(('WALL_', 'BLOCK_'))]
        masks.extend((flags.LOC, flags.LOC_PROJ_BLOCKER, flags.GROUND_DECOR,
                      flags.LOC_ROUTE_BLOCKER, flags.ROOF))
        combined = reduce(or_, masks)
        self.assertEqual(combined, 0xc03fffff)
        collision = CollisionFlagMap()
        self.assertEqual(collision.get(63, 63, 0), -1)
        self.assertFalse(collision.zone_count)
        for mask in (*masks, combined, 0xffffffff):
            collision.set(63, 63, 0, 0)
            for _ in range(2):
                collision.add(63, 63, 0, mask)
                self.assertEqual(collision.get(63, 63, 0), mask)
            for _ in range(2):
                collision.remove(63, 63, 0, mask)
                self.assertEqual(collision.get_static(63, 63, 0), 0)
        collision.set(64, 63, 0, flags.ROOF)
        collision.add(63, 63, 1, flags.LOC)
        self.assertEqual(collision.zone_count, 3)
        for zone in collision._zones.values():
            self.assertEqual(len(zone), 64)
            if array('I').itemsize == 4:
                self.assertEqual((zone.typecode, zone.itemsize), ('I', 4))
        self.assertEqual(collision.get(63, 63, 0), 0)
        self.assertEqual(collision.get(64, 63, 0), flags.ROOF)
        collision.clear_zone(56, 56, 0)
        self.assertEqual(collision.get(63, 63, 0), -1)
        self.assertEqual(collision.get(63, 63, 1), flags.LOC)

    def test_signed_removal_and_merge_in_both_directions(self):
        for live, staged in ((CollisionFlagMap(), CollisionFlagMap()), (ListMap(), ListMap())):
            live.remove(7, 7, 0, flags.ROOF)
            self.assertEqual(live.get(7, 7, 0), ~flags.ROOF)
            self.assertEqual(live.get(6, 7, 0), 0)
            staged.add(7, 7, 0, flags.ROOF)
            live.set(8, 7, 0, 0xffffffff)
            staged.add(8, 7, 0, -1)
            live.set(16, 7, 0, -1)
            live.remove(16, 7, 0, flags.LOC)
            staged.set(17, 7, 0, 0xffffffff)
            live.merge_static(staged)
            self.assertEqual(staged.zone_count, 0)
            for x, mask in ((7, -1), (8, -1), (16, ~flags.LOC), (17, 0xffffffff)):
                self.assertEqual(live.get(x, 7, 0), mask)

    def test_deterministic_mutations_across_edges(self):
        rng = Random(243)
        maps = ListMap(), CollisionFlagMap()
        for i in range(600):
            point = rng.randrange(55, 73), rng.randrange(55, 73), rng.randrange(4)
            mask = rng.choice((flags.ROOF, flags.LOC, flags.WALL_WEST, flags.BLOCK_WALK,
                               rng.getrandbits(32), 0, -1, ~flags.LOC, 1 << 32))
            operation = rng.choice(('set', 'add', 'remove', 'xor', 'merge', 'clear'))
            for collision in maps:
                if operation == 'clear':
                    collision.clear_zone(*point)
                elif operation == 'xor':
                    collision.set(*point, collision.get_static(*point) ^ mask)
                elif operation == 'merge':
                    staged = type(collision)()
                    staged.set(*point, mask)
                    collision.merge_static(staged)
                    self.assertEqual(staged.zone_count, 0)
                else:
                    getattr(collision, operation)(*point, mask)
            self.assertEqual(maps[0].get(*point), maps[1].get(*point))
            if i % 25 == 0:
                self.assertEqual(snapshot(maps[0]), snapshot(maps[1]))
        self.assertEqual(snapshot(maps[0]), snapshot(maps[1]))

    def test_world_edits_occupants_and_rotated_reuse(self):
        def exercise(cls):
            with patch.object(map_loader, 'CollisionFlagMap', cls):
                loader = fixture_loader({})
                loader._loc_types[2] = dict(loader._loc_types[1], width=2, length=2)
                tiles = bytearray(16384)
                tiles[4096 + 63 * 64 + 2] = flags.TILE_LINK_BELOW | flags.TILE_REMOVE_ROOFS
                loader.apply_square(map_loader.DecodedMap(
                    1, 1, tiles, [(1, 63, 2, 1, 0, 2), (2, 63, 4, 0, 10, 0)]))
                loader.apply_square(map_loader.DecodedMap(2, 1, bytearray([flags.TILE_COLOURED]) * 16384, []))
            c = loader.collision
            self.assertEqual(c.get_static(127, 66, 0), flags.ROOF | flags.WALL_EAST |
                             flags.WALL_EAST_PROJ_BLOCKER)
            self.assertFalse(has_line_of_sight(c, 0, 127, 66, 128, 66))
            self.assertFalse(can_travel(c, 0, 127, 66, 1, 0))
            self.assertTrue(c.get_static(128, 69, 0) & flags.LOC_PROJ_BLOCKER)
            world = LocWorld(c, loader._loc_types)
            both = flags.BLOCK_NPCS | flags.BLOCK_PLAYERS
            c.change_occupancy(127, 68, 0, 2, both, 1)
            c.change_occupancy(128, 69, 0, 1, flags.BLOCK_NPCS, 1)
            world.loc_del(127, 68, 0, 2, 10, 0)
            world.loc_add(127, 68, 0, 1, 10, 0)
            self.assertEqual(c.get(128, 69, 0), both)
            c.change_occupancy(127, 68, 0, 2, both, -1)
            self.assertEqual(c.get(128, 69, 0), flags.BLOCK_NPCS)
            c.change_occupancy(128, 69, 0, 1, flags.BLOCK_NPCS, -1)
            self.assertFalse(c._occupants)
            world.loc_del(127, 68, 0, 1, 10, 0)
            world.loc_add(127, 68, 0, 2, 10, 0)
            manager = InstanceRegionManager(loader)
            before = snapshot(c)
            copies = []
            for r in range(4):
                room = manager.allocate_zoned([(0, 0, r, 15, 8, 0, r)], 1, 1)
                self.assertEqual(room.slot, 0)
                copies.append(snapshot(c))
                manager.free(room)
                self.assertEqual(before, snapshot(c))
            return copies

        self.assertEqual(exercise(ListMap), exercise(CollisionFlagMap))

    def test_movement_routes_and_nearest_alternative(self):
        def exercise(cls):
            c = cls()
            for x in range(48, 88, 8):
                for z in range(48, 88, 8):
                    c.set(x, z, 0, 0)
            for z in range(48, 80):
                c.add(64, z, 0, flags.LOC | flags.LOC_PROJ_BLOCKER)
            c.add(63, 64, 0, flags.ROOF)
            c.change_occupancy(63, 65, 0, 1, flags.BLOCK_PLAYERS, 1)
            steps = [can_travel(c, 0, x, 64, dx, dz, size, flags.BLOCK_PLAYERS, restrict)
                     for x in range(60, 67) for size in (1, 2, 3) for restrict in MoveRestrict
                     for dx, dz in ((1, 0), (0, 1), (-1, -1), (1, 1))]
            routes = [find_route(c, 0, 61, 64, x, z, move_near=near)
                      for x, z, near in ((62, 65, False), (70, 64, False),
                                         (64, 64, False), (64, 64, True))]
            self.assertEqual(routes[0], ([(62, 65)], False, True))
            self.assertEqual(routes[1][0][-1], (70, 64))
            self.assertTrue(any(z >= 80 for x, z in routes[1][0]))
            self.assertEqual(routes[2], ([], False, False))
            self.assertEqual(routes[3], ([(63, 64)], True, True))
            return steps, routes
        self.assertEqual(exercise(ListMap), exercise(CollisionFlagMap))


class CollisionProbeTests(unittest.TestCase):
    def test_digest_includes_allocated_zeros_high_bits_and_tile_order(self):
        def digest(c):
            return next(gc_probe.collision_storage(c)).split('masks_sha256=')[1]

        a, b = ListMap(), CollisionFlagMap()
        empty = digest(a)
        for c in (a, b):
            c.set(64, 64, 0, 0)
            self.assertNotEqual(digest(c), empty)
        shared = int('2147483904')
        a.set(65, 64, 0, shared)
        a.set(66, 64, 0, shared)
        b.set(66, 64, 0, shared)
        b.set(65, 64, 0, shared)
        self.assertEqual(digest(a), digest(b))
        self.assertIn('distinct_objects=1', ' '.join(gc_probe.collision_storage(a)))
        b.set(66, 64, 0, 0)
        b.set(67, 64, 0, shared)
        self.assertNotEqual(digest(a), digest(b))
        a.set(65, 64, 0, -1)
        b.set(65, 64, 0, 0xffffffff)
        b.set(66, 64, 0, shared)
        b.set(67, 64, 0, 0)
        self.assertNotEqual(digest(a), digest(b))

    def test_workload_results_and_scratch_isolation_without_timing(self):
        def exercise(cls):
            c = cls()
            c.set(3222, 3218, 0, flags.ROOF)
            c.set(3239, 6076, 0, flags.LOC)
            before = snapshot(c)
            results = {}
            for name, _, _, work, read_back in gc_probe.collision_workloads(c):
                initial = read_back() if read_back else None
                results[name] = work()
                if read_back:
                    self.assertEqual(read_back(), initial)
            self.assertEqual(before, snapshot(c))
            self.assertEqual(len(results), 9)
            return results
        self.assertEqual(exercise(ListMap), exercise(CollisionFlagMap))

    def test_report_uses_batch_counts_and_checks_determinism(self):
        fake = [('read', 2, 2, lambda: [0, 1], None)]
        with (patch.object(gc_probe, 'collision_workloads', return_value=fake),
              patch.object(gc_probe, 'perf_counter', side_effect=[0, 1, 3, 6])):
            line, = gc_probe.collision_timings(None, 2)
        self.assertIn('ops_per_run=4 runs=2', line)
        self.assertIn('median_ms=2000.000 median_ops_s=2.0', line)
        results = iter(([0, 1], [1, 0]))
        fake = [('read', 2, 1, lambda: next(results), None)]
        with (patch.object(gc_probe, 'collision_workloads', return_value=fake),
              patch.object(gc_probe, 'perf_counter', side_effect=[0, 1]),
              self.assertRaisesRegex(ValueError, 'Inconsistent')):
            list(gc_probe.collision_timings(None, 1))
