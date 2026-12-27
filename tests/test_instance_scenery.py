"""Stage 2. Instance work must stay local even with other loaded squares and live slots."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.instances.instance_region import InstanceRegionManager, START_COORD_X, START_COORD_Z
from api.locs.climb_links import ClimbLinks
from api.sailing.boat_scene import alloc_boat_instance
from content.bosses.toa.crondis_spears import CrondisSpears, ROW_STATUE, SPEAR
from content.bosses.zulrah.instance import EXIT_SCROLL, inside_shrine
from content.bosses.zulrah.mechanics import CLOUD
from content.skills.sailing.sailing_defs import SLOOP_TYPE
from engine.game.loc_world import LocWorld, _lookup_loc
from engine.map.map_loader import DecodedMap
from engine.map.zone_loc_map import LocIndex
from engine.routefinder import collision_flags as flags
from engine.world import current_world
from tests.test_static_world import fixture_loader


class LocalInstanceTests(unittest.TestCase):
    def setUp(self):
        self.loader = fixture_loader({})
        self.angles = self.loader.loc_angles
        self.walls = self.loader.static_locs
        self.collision = self.loader.collision
        self.manager = InstanceRegionManager(self.loader)
        self.world = self.manager.loc_world = LocWorld(self.collision, self.loader._loc_types)
        self.world.loc_angles, self.world.static_locs = self.angles, self.walls
        self.addCleanup(current_world().zone_updates.clear_pending)
        for name in ("items", "__iter__"):
            self.enterContext(patch.object(LocIndex, name, side_effect=AssertionError("global scan")))

    def apply(self, records, mx=1, mz=1):
        for loc_id, *_ in records:
            self.loader._loc_types.setdefault(loc_id, self.loader._loc_types[1])
        self.loader.apply_square(DecodedMap(mx, mz, bytearray(16384), records))

    def test_square_copy_preserves_independent_views_and_removes_current_keys(self):
        self.apply([(1, 2, 3, 0, 0, 2), (1, 2, 3, 0, 10, 0),
                    (2, 48, 50, 2, 10, 1), (3, 1, 2, 1, 0, 0)])
        self.collision.change_occupancy(66, 67, 0, 1, flags.BLOCK_NPCS | flags.BLOCK_PLAYERS, 1)
        self.angles[68, 68, 0, 99] = (22, 3)
        other = self.manager.allocate([257])
        for n in range(2):
            self.apply([(9, 4, 2, 0, 0, 0)], 30 + n, 40)
            region = self.manager.allocate([257], src_levels=(0, 2))
            x, z = region.to_instance(66, 67)
            key = (x, z, 0, 1)
            self.assertEqual(self.angles[key], (10, 0))
            self.assertEqual(_lookup_loc(self.world, x, z, 0), (0, 2))
            self.assertEqual(self.collision.get(x, z, 0), self.collision.get_static(66, 67, 0))
            self.assertEqual(self.angles[x + 2, z + 1, 0, 99], (22, 3))
            self.assertNotIn((x - 1, z - 1, 1, 3), self.angles)
            self.assertIn((x + 46, z + 47, 2, 2), self.angles)
            # A house swap deletes a copied key and installs a new one.
            del self.angles[key]
            self.angles[x, z, 0, 4] = (10, 2)
            self.walls[x, z, 3, 5] = dict(id=5, shape=0, angle=1)
            self.manager.free(region)
            self.assertNotIn((x, z, 0, 4), self.angles)
            self.assertNotIn((x, z, 3, 5), self.walls)
            self.assertNotIn(key, self.walls)
            self.assertNotIn((x + 46, z + 47, 2, 2), self.angles)
            self.assertIn((*other.to_instance(66, 67), 0, 1), self.angles)
        self.manager.free(other)
        self.assertEqual(self.angles[68, 68, 0, 99], (22, 3))
        self.assertEqual(self.walls[66, 67, 0, 1]["angle"], 2)

    def test_repeated_template_reads_once_and_rotates_terrain_and_walls_on_all_planes(self):
        self.apply([(1, 2, 3, 1, 0, 0), (2, 2, 3, 0, 10, 0), (3, 10, 3, 1, 10, 0)])
        self.collision.add(66, 67, 1, flags.ROOF | flags.BLOCK_WALK)
        self.collision.change_occupancy(66, 67, 1, 1, flags.BLOCK_PLAYERS, 1)
        placements = [(0, 0, r, 8, 8, 1, r) for r in range(4)]
        with patch.object(self.angles, '_packed', wraps=self.angles._packed) as read:
            region = self.manager.allocate_zoned(placements, 1, 1)
            read.assert_called_once_with(1, 1, self.loader._loc_squares[1, 1], 64)
        for r, (dx, dz, wall, projectile) in enumerate((
            (2, 3, flags.WALL_WEST, flags.WALL_WEST_PROJ_BLOCKER),
            (3, 5, flags.WALL_NORTH, flags.WALL_NORTH_PROJ_BLOCKER),
            (5, 4, flags.WALL_EAST, flags.WALL_EAST_PROJ_BLOCKER),
            (4, 2, flags.WALL_SOUTH, flags.WALL_SOUTH_PROJ_BLOCKER),
        )):
            x, z = region.base_x + dx, region.base_z + dz
            self.assertEqual(self.collision.get(x, z, r), flags.ROOF | flags.BLOCK_WALK | wall | projectile)
            self.assertEqual(self.angles[x, z, r, 1], (0, r))
            self.assertEqual(self.manager.zone_copy_at(x >> 3, z >> 3, r), (8, 8, 1, r))
        self.assertEqual(len(self.angles), 7)
        self.manager.free(region)
        self.assertEqual(len(self.angles), 3)

    def test_rotated_anchor_and_neighbour_collision_removed_on_failure_and_reuse(self):
        self.loader._loc_types[1]["length"] = 3
        self.apply([(1, 7, 3, 0, 9, 1), (2, 0, 0, 0, 0, 0), (3, 10, 1, 0, 10, 0)])
        before = self.collision.zone_count
        x, z = START_COORD_X, START_COORD_Z
        key = (x + 3, z - 2, 2, 1)
        placements = [(0, 0, 2, 8, 8, 0, 1), (0, 0, 3, 9, 8, 0, 0)]

        def fail_last(loc_id):
            if loc_id == 3:
                self.assertIn(key, self.walls)
                raise ValueError("bad last template")
            return self.loader._loc_types[loc_id]

        with patch.object(self.loader, "_get_loc_type", side_effect=fail_last):
            with self.assertRaisesRegex(ValueError, "bad last template"):
                self.manager.allocate_zoned(placements, 1, 1)
        self.assertNotIn(key, self.angles)
        self.assertNotIn(key, self.walls)
        self.assertEqual(self.collision.zone_count, before)
        region = self.manager.allocate_zoned(placements, 1, 1)
        self.assertEqual(region.slot, 0)
        self.assertEqual(self.angles[key], (9, 2))
        self.assertTrue(self.collision.get(*key[:3]) & flags.LOC)
        self.assertEqual(self.collision.get(x, z + 8, 2), flags.WALL_SOUTH | flags.WALL_SOUTH_PROJ_BLOCKER)
        placed = self.world.place_loc(*key[:3], 99, 10, 0, duration=10)
        self.manager.free(region)
        self.assertFalse(placed.active)
        self.assertFalse(self.world._revert_queue)
        self.assertEqual(self.collision.zone_count, before)
        empty = self.manager.allocate_zoned([(0, 0, 2, 10, 10, 0, 0)], 1, 1)
        self.assertEqual(empty.slot, 0)
        self.assertEqual(self.collision.get(x, z, 2), 0)
        self.assertNotIn(key, self.angles)
        self.assertNotIn(key, self.walls)
        self.manager.free(empty)

    def test_local_replay_and_cleanup_cancel_cross_zone_revert_once(self):
        region = self.manager.allocate([257])
        x, z = region.base_x, region.base_z
        world = self.world
        world.place_loc(x, z, 0, 41, 10, 0)
        world.begin_loc_overlay([], [(42, x, z, 0, 10, 1)])
        other = world.place_loc(3200, 3200, 0, 43, 10, 0, duration=10)
        discard = Mock()
        world.schedule_revert("gate", self.fail, tiles=((x, z), (x + 8, z), (x + 9, z)), discard=discard)
        world.schedule_revert("moved", self.fail, tiles=((x, z),))
        world.schedule_revert("moved", self.fail, tiles=((3200, 3200),))
        with patch.object(type(world._changes), "__iter__", side_effect=AssertionError("global changes")):
            replay = dict(world.visual_changes((x >> 3, z >> 3, 0)))
            self.assertEqual(replay[x, z, 0, 2]["id"], 42)
            self.manager.free(region)
        discard.assert_called_once_with()
        self.assertTrue(other.active)
        self.assertIn("moved", world._revert_queue)
        world.cancel_revert("moved")
        world.process_reverts(10, [])
        self.assertFalse(other.active)
        self.assertFalse(world._reverts_by_zone)
        self.assertFalse(world._visual_changes.zones)

    def test_large_rotated_footprint_is_cleaned_beyond_border(self):
        self.loader._loc_types[1]["width"] = 12
        self.apply([(1, 7, 3, 0, 10, 0)])
        before = self.collision.zone_count
        region = self.manager.allocate_zoned([(0, 0, 3, 8, 8, 0, 1)], 1, 1)
        x, z = region.base_x + 3, region.base_z - 11
        self.assertEqual(self.angles[x, z, 3, 1], (10, 1))
        self.assertTrue(self.collision.is_zone_allocated(x, z, 3))
        self.manager.free(region)
        self.assertEqual(self.collision.zone_count, before)
        self.assertNotIn((x, z, 3, 1), self.angles)

    def test_shrine_seam_replays_only_the_current_private_view(self):
        # 9007 ends at z=3071. The next tile is in 9008.
        self.apply([(1, 26, 63, 0, 10, 0)], 35, 47)
        self.apply([(1, 26, 0, 0, 10, 0)], 35, 48)
        areas = [object(), object()]
        first, second = (self.world.private_view(area) for area in areas)
        for z, loc in ((3071, CLOUD), (3072, EXIT_SCROLL)):
            self.assertTrue(inside_shrine(2266, z, 0))
            self.assertFalse(inside_shrine(2266, z, 1))
            self.assertEqual(self.angles[2266, z, 0, 1], (10, 0))
            first.place_loc(2266, z, 0, loc, 10, 0)
            second.place_loc(2266, z, 0, CLOUD, 10, 0)
            zone = (2266 >> 3, z >> 3, 0)
            key = (2266, z, 0, 2)
            self.assertEqual(dict(first.visual_changes(zone))[key]["id"], loc)
            self.assertEqual(dict(second.visual_changes(zone))[key]["id"], CLOUD)
            self.assertFalse(dict(self.world.visual_changes(zone)))
        first.close_private_view()
        pending = current_world().zone_updates.pending
        self.assertEqual([event[2]["area"] for event in pending], [areas[1], areas[1]])
        self.assertFalse(first._changes or first.collision.clips)
        for z in (3071, 3072):
            self.assertIsNotNone(second.capture_loc(2266, z, 0, CLOUD))
            self.assertEqual(self.angles[2266, z, 0, 1], (10, 0))
        second.close_private_view()
        self.assertFalse(current_world().zone_updates.pending)

    def test_two_zone_deck_and_per_plane_stair_lookup(self):
        zx, zz = SLOOP_TYPE.template_zone
        self.apply([(1, 2, ((zz & 7) + dz) * 8 + 2, level, 10, dz)
                    for level in range(4) for dz in (0, 1)], zx >> 3, zz >> 3)
        with patch("api.sailing.boat_scene.get_region_manager", return_value=self.manager):
            region = alloc_boat_instance(SLOOP_TYPE)
        self.assertEqual(len(region.zone_keys), 8)
        links = ClimbLinks(self.world, self.loader)
        for level in range(4):
            matches = links._around(region.base_x + 2, region.base_z + 6, level, 4)
            self.assertEqual([(m.z, m.angle) for m in matches],
                             [(region.base_z + 2, 0), (region.base_z + 10, 1)])
        self.manager.free(region)
        self.assertEqual(len(self.angles), 8)

    def test_crondis_preserves_strip_order_across_destination_square_boundary(self):
        self.apply([(SPEAR, 34, 3, 0, 10, 0), (SPEAR, 30, 3, 0, 10, 0),
                    (ROW_STATUE, 32, 3, 0, 10, 0)])
        region = self.manager.allocate([257])
        other = self.manager.allocate([257])
        encounter = SimpleNamespace(region=region, instance=None, manager=self.manager, state={"hazards": None})
        spears = CrondisSpears(encounter, self.world)
        self.assertEqual([s[0] for s in spears.strips], [region.base_x + 34, region.base_x + 30])
        self.assertEqual(spears.corridors["se"][0][1], spears.strips[0])
        self.manager.free(region)
        self.manager.free(other)


if __name__ == "__main__":
    unittest.main()
