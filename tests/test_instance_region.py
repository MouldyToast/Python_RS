import unittest
from unittest.mock import Mock

from api.instances.instance_region import InstanceRegionManager, START_COORD_X, START_COORD_Z
from engine.routefinder.collision_map import CollisionFlagMap


def new_loader():
    return Mock(collision=CollisionFlagMap(), loc_angles={}, static_locs={})


class RegionAllocationTests(unittest.TestCase):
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
