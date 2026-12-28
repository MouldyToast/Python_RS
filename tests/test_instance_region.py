from engine.world import current_world
import unittest
from unittest.mock import Mock

from api.instances.instance_region import InstanceRegionManager, START_COORD_X, START_COORD_Z
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.routefinder.collision_map import CollisionFlagMap


def new_loader():
    return Mock(world_ready=False, collision=CollisionFlagMap(), loc_angles={}, static_locs={})


class RegionAllocationTests(unittest.TestCase):
    def test_repeated_terrain_rotates_independently_and_keeps_seam_walls(self):
        from engine.routefinder.collision_flags import BLOCK_WALK, ROOF

        loader = new_loader()
        collision = loader.collision
        collision.set(65, 67, 0, BLOCK_WALK | ROOF | 1)
        manager = InstanceRegionManager(loader)
        region = manager.allocate_zoned([(n, 0, 0, 8, 8, 0, n % 4) for n in range(5)], 5, 1)
        x, z = region.base_x, region.base_z
        for n, (tx, tz) in enumerate([(1, 3), (3, 6), (6, 4), (4, 1), (1, 3)]):
            self.assertEqual(collision.get_static(x + n * 8 + tx, z + tz, 0), BLOCK_WALK | ROOF)
        collision.add(x + 1, z + 3, 0, 2)
        self.assertEqual(collision.get_static(x + 33, z + 3, 0), BLOCK_WALK | ROOF)
        flags = collision.rotated_terrain(64, 64, 0, BLOCK_WALK, 0, lambda x, z, _: (x, z))
        collision.merge_zone(x, z, 0, flags)
        self.assertEqual(collision.get_static(x + 1, z + 3, 0), BLOCK_WALK | ROOF | 2)
        manager.free(region)
        self.assertEqual(collision.zone_count, 1)

    def test_multi_square_planes_and_zoned_copy_in_a_reused_slot(self):
        manager = InstanceRegionManager(new_loader())
        square = manager.allocate([9033, 9289], src_levels=(2, 0))
        zx, zz = square.base_x >> 3, square.base_z >> 3
        self.assertEqual((square.width_tiles, square.length_tiles), (128, 64))
        self.assertEqual(len(square.zone_keys), 256)
        for level in (2, 0):
            self.assertEqual(manager.zone_copy_at(zx, zz, level), (280, 584, level, 0))
            self.assertEqual(manager.zone_copy_at(zx + 8, zz, level), (288, 584, level, 0))
        self.assertIsNone(manager.zone_copy_at(zx, zz, 1))
        manager.free(square)

        zoned = manager.allocate_zoned([(0, 0, 0, 8, 8, 2, 1)], 1, 1)
        self.assertEqual(zoned.slot, square.slot)
        self.assertEqual(manager.zone_copy_at(zx, zz, 0), (8, 8, 2, 1))
        self.assertIsNone(manager.zone_copy_at(zx, zz, 2))
        self.assertIsNone(manager.zone_copy_at(zx + 8, zz, 0))
        manager.free(zoned)
        self.assertIsNone(manager.zone_copy_at(zx, zz, 0))

    def test_square_copy_preserves_requested_floors_and_releases_upper_collision(self):
        loader = new_loader()
        manager = InstanceRegionManager(loader)
        for level in range(3):
            loader.collision.set(65, 65, level, 100 + level)
            loader.loc_angles[65, 65, level, 12] = (0, level)
            loader.static_locs[65, 65, level, 12] = dict(shape=0, angle=level)
        region = manager.allocate([257], src_levels=(0, 1))
        x, z = region.to_instance(65, 65)
        for level in (0, 1):
            with self.subTest(level=level):
                self.assertEqual(loader.collision.get(x, z, level), 100 + level)
                self.assertEqual(loader.loc_angles[x, z, level, 12], (0, level))
                self.assertEqual(loader.static_locs[x, z, level, 12]["angle"], level)
                self.assertEqual(manager.zone_copy_at(x >> 3, z >> 3, level), (8, 8, level, 0))
        self.assertFalse(loader.collision.is_zone_allocated(x, z, 2))
        self.assertNotIn((x, z, 2, 12), loader.loc_angles)
        manager.free(region)
        self.assertFalse(loader.collision.is_zone_allocated(x, z, 1))
        self.assertNotIn((x, z, 1, 12), loader.static_locs)
        self.assertEqual(loader.collision.get(65, 65, 1), 101)

    def test_reused_slot_does_not_inherit_live_or_delayed_drops(self):
        self.addCleanup(current_world().zone_updates.clear_pending)
        manager = InstanceRegionManager(new_loader())
        ground = manager.ground_objs = GroundObjRegistry()
        first = manager.allocate([257])
        x, z = first.base_x, first.base_z
        ground.add(995, 1, x, z)
        ground.schedule_drop(10, "Owner", 995, x + 63, z + 63, 3, None)
        ground.schedule_drop(10, "Owner", 995, x + 64, z, 0, None)
        manager.free(first)
        second = manager.allocate_zoned([(0, 0, 0, 8, 8, 0, 0)], 1, 1)
        self.assertEqual(second.slot, first.slot)
        ground.tick(10)
        self.assertFalse(ground.find_at(x, z))
        self.assertFalse(ground.find_at(x + 63, z + 63, 3))
        self.assertTrue(ground.find_at(x + 64, z))
        item = ground.add(995, 1, x, z)
        with self.assertLogs("rsprox.instances.region", level="WARNING"):
            manager.free(first)
        self.assertIn(item, ground.find_at(x, z))
        manager.free(second)
        self.assertFalse(ground.find_at(x, z))

    def test_free_discards_only_local_scenery_and_pending_events(self):
        self.addCleanup(current_world().zone_updates.clear_pending)
        loader = new_loader()
        manager = InstanceRegionManager(loader)
        world = manager.loc_world = LocWorld(loader.collision, {})
        first, second = (manager.allocate([257]) for _ in range(2))
        for region in (first, second):
            x, z = region.base_x, region.base_z
            world.place_loc(x, z, 0, 46163, 10, 3)
            world.begin_loc_overlay([], [(46168, x, z, 1, 10, 2)])
        manager.free(first)
        self.assertEqual({key[:2] for key, _ in world.visual_changes()}, {(second.base_x, second.base_z)})
        self.assertEqual([(data["x"], data["z"]) for _, _, data in current_world().zone_updates.pending],
                         [(second.base_x, second.base_z)] * 2)
        manager.free(second)
        self.assertFalse(current_world().zone_updates.pending)

    def test_old_placement_cannot_remove_identical_scenery_in_reused_region(self):
        self.addCleanup(current_world().zone_updates.clear_pending)
        loader = new_loader()
        manager = InstanceRegionManager(loader)
        world = manager.loc_world = LocWorld(loader.collision, {})
        first = manager.allocate([257])
        x, z = first.base_x, first.base_z
        old = world.place_loc(x, z, 0, 45459, 10, 3)
        manager.free(first)
        second = manager.allocate([257])
        self.addCleanup(manager.free, second)
        self.assertEqual((second.base_x, second.base_z), (x, z))
        current = world.place_loc(x, z, 0, 45459, 10, 3)
        collision = loader.collision.get(x, z, 0)
        self.assertFalse(old.remove())
        self.assertEqual(loader.collision.get(x, z, 0), collision)
        self.assertEqual(world.live_loc_is(x, z, 0, 45459), (10, 3))
        self.assertEqual(len(current_world().zone_updates.pending), 1)
        self.assertTrue(current.remove())
        self.assertFalse(current.remove())
        self.assertEqual(len(current_world().zone_updates.pending), 2)
        self.assertEqual(world.live_loc_is(x, z, 0, 45459), (None, None))

    def test_source_load_failure_returns_the_slot(self):
        for name, allocate in (
            ("square", lambda manager: manager.allocate([257])),
            ("zoned", lambda manager: manager.allocate_zoned([(0, 0, 0, 8, 8, 0, 0)], 1, 1)),
        ):
            with self.subTest(copy=name):
                loader = new_loader()
                manager = InstanceRegionManager(loader)
                loader.load_square.side_effect = OSError("map unavailable")
                with self.assertRaisesRegex(OSError, "map unavailable"):
                    allocate(manager)
                self.assertEqual(manager.region_count, 0)
                loader.load_square.side_effect = None
                region = allocate(manager)
                self.assertEqual(region.slot, 0)
                manager.free(region)

    def test_failed_second_zone_clears_copies_collision_and_loc_indexes(self):
        loader = new_loader()
        manager = InstanceRegionManager(loader)
        for x in (65, 73):
            loader.collision.set(x, 65, 0, 0)
            loader.loc_angles[x, 65, 0, 1] = (0, 0)
        source = loader.loc_angles.copy()
        wall = dict(width=1, length=1, block_walk=2, block_range=False, break_route_finding=False)
        loader._get_loc_type.side_effect = [wall, ValueError("invalid loc")]
        placements = [(0, 0, 1, 8, 8, 0, 0), (1, 0, 1, 9, 8, 0, 0)]
        with self.assertRaisesRegex(ValueError, "invalid loc"):
            manager.allocate_zoned(placements, 2, 1)
        self.assertEqual(manager.region_count, 0)
        self.assertEqual(loader.loc_angles, source)
        self.assertFalse(loader.static_locs)
        self.assertEqual(loader.collision.zone_count, 2)
        for x in (START_COORD_X, START_COORD_X + 8):
            self.assertIsNone(manager.zone_copy_at(x >> 3, START_COORD_Z >> 3, 1))

        loader._get_loc_type.side_effect = None
        loader._get_loc_type.return_value = wall
        retry = manager.allocate_zoned(placements, 2, 1)
        self.assertEqual(retry.slot, 0)
        self.assertEqual(len(loader.static_locs), 2)
        manager.free(retry)
        self.assertEqual(loader.loc_angles, source)

    def test_placement_cannot_write_outside_the_reserved_area(self):
        manager = InstanceRegionManager(new_loader())
        for x, z, level in ((-1, 0, 0), (0, 1, 0), (0, 0, 4)):
            with self.subTest(destination=(x, z, level)), self.assertRaises(ValueError):
                manager.allocate_zoned([(x, z, level, 8, 8, 0, 0)], 1, 1)
        self.assertEqual(manager.region_count, 0)

    def test_foreign_region_with_same_uid_cannot_release_another_deck(self):
        previous = InstanceRegionManager(new_loader())
        manager = InstanceRegionManager(new_loader())
        placement = [(0, 0, 0, 8, 8, 0, 0)]
        stale = previous.allocate_zoned(placement, 1, 1)
        current = manager.allocate_zoned(placement, 1, 1)
        self.assertEqual(stale.uid, current.uid)
        self.assertFalse(manager.is_active(stale))
        with self.assertLogs("rsprox.instances.region", level="WARNING"):
            manager.free(stale)
        self.assertTrue(manager.is_active(current))
        self.assertEqual(manager.zone_copy_at(current.base_x >> 3, current.base_z >> 3, 0),
                         (8, 8, 0, 0))
        self.assertTrue(previous.is_active(stale))
        manager.free(current)
        previous.free(stale)
