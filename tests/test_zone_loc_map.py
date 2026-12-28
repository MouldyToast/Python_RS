"""Stage 1A checks against the former dictionary semantics and live callers."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.instances.instance_region import InstanceRegionManager
from content.skills.construction.construction import (
    ActiveHouse, ConstructionPlugin, FurnitureItem, House, Room,
)
from engine.game.loc_world import LocWorld, _lookup_loc
from engine.map.map_loader import DecodedMap
from engine.map.zone_loc_map import LocIndex
from engine.routefinder import collision_flags as flags
from engine.world import current_world
from tests.test_static_world import fixture_loader


class PackedSceneryTests(unittest.TestCase):
    def setUp(self):
        self.loader = fixture_loader({})
        self.world = LocWorld(self.loader.collision, self.loader._loc_types)
        self.world.static_locs = self.loader.static_locs
        self.world.loc_angles = self.loader.loc_angles
        self.addCleanup(current_world().zone_updates.clear_pending)

    def apply(self, locs, mx=1, mz=1, tiles=None):
        for loc_id, *_ in locs:
            self.loader._loc_types[loc_id] = self.loader._loc_types[1]
        return self.loader.apply_square(DecodedMap(mx, mz, tiles or bytearray(16384), locs))

    def test_duplicate_wall_and_general_keys_have_independent_last_values(self):
        locs = [(1, 2, 3, 0, 10, 1), (2, 2, 3, 0, 0, 0),
                (1, 2, 3, 0, 0, 2), (1, 2, 3, 0, 0, 3), (1, 2, 3, 0, 11, 0)]
        self.assertEqual(self.apply(locs), 5)
        first, second = (66, 67, 0, 1), (66, 67, 0, 2)
        self.assertEqual(list(self.world.loc_angles.items()), [(first, (11, 0)), (second, (0, 0))])
        self.assertEqual(list(self.world.static_locs.items()), [
            (second, dict(id=2, shape=0, angle=0)), (first, dict(id=1, shape=0, angle=3))])
        self.assertEqual(_lookup_loc(self.world, 66, 67, 0), (0, 0))
        self.assertEqual(_lookup_loc(self.world, *first), (0, 3))
        self.assertEqual(self.world.live_loc_is(*first), (11, 0))
        self.assertEqual(list(self.loader.nearby_loc_keys(66, 67, 0, 0)), [first, second])
        # The overwritten east wall must still contribute both kinds of collision.
        self.assertEqual(self.loader.collision.get_static(67, 67, 0),
                         flags.WALL_WEST | flags.WALL_WEST_PROJ_BLOCKER)

    def test_all_zone_coordinates_and_layers_round_trip_in_source_order(self):
        expected = {}
        walls = {}
        locs = []
        for n in range(256):
            x, z, plane = (n & 56) | (n & 7), ((n & 7) << 3) | ((n >> 3) & 7), n >> 6
            loc_id, shape, angle = 0xffffff - n, n % 23, n % 4
            locs.append((loc_id, x, z, plane, shape, angle))
            key = 64 + x, 64 + z, plane, loc_id
            expected[key] = shape, angle
            if shape in (0, 1, 2, 3, 9):
                walls[key] = dict(id=loc_id, shape=shape, angle=angle)
        self.apply(locs)
        self.apply([(0, 0, 0, 0, 0, 0)], 2, 1)
        index = self.world.loc_angles
        self.assertEqual(list(index.square_items(1, 1)), list(expected.items()))
        self.assertEqual(list(self.world.static_locs.square_items(1, 1)), list(walls.items()))
        for key, value in expected.items():
            x, z, plane, _ = key
            self.assertEqual(index[key], value)
            self.assertEqual(list(index.zone_items(x >> 3, z >> 3, plane)), [(key, value)])
        expected[128, 64, 0, 0] = (0, 0)
        for x, z, plane, radius in [(100, 84, 1, 20), (127, 64, 0, 15), (116, 98, 3, 80)]:
            keys = [key for key in expected if key[2] == plane and
                    abs(key[0] - x) <= radius and abs(key[1] - z) <= radius]
            self.assertEqual(list(self.loader.nearby_loc_keys(x, z, plane, radius)), keys)

    def test_bridge_exclusions_and_capture_identity_are_per_placement(self):
        tiles = bytearray(16384)
        tiles[4096] = flags.TILE_LINK_BELOW
        self.assertEqual(self.apply([(1, 0, 0, 0, 10, 0), (1, 0, 0, 1, 10, 1),
                                     (2, 1, 0, 0, 10, 2)], tiles=tiles), 2)
        key = 64, 64, 0, 1
        original = self.world.capture_loc(*key)
        other = self.world.capture_loc(65, 64, 0, 2)
        self.assertTrue(original.active)
        self.assertEqual(self.world.loc_angles[key], (10, 1))
        self.world.loc_angles[key] = tuple([10, 1])
        self.assertFalse(original.active)
        self.assertTrue(other.active)
        replaced = self.world.capture_loc(*key)
        self.world.swap_loc(64, 64, 0, 1, 10, 1, 3)
        self.assertFalse(replaced.active)
        self.assertEqual(self.world.live_loc_is(*key), (None, None))
        self.assertEqual(self.world.live_loc_is(64, 64, 0, 3), (10, 1))
        self.assertEqual(_lookup_loc(self.world, *key), (10, 1))

    def test_edits_match_dict_order_and_do_not_restore_removed_templates(self):
        self.apply([(1, 1, 1, 0, 10, 2), (2, 1, 2, 0, 10, 3)])
        index = self.world.loc_angles
        expected = dict(index.items())
        key = (65, 65, 0, 1)
        for mapping in (expected, index):
            mapping[key] = (10, 1)
        self.assertEqual(list(index.items()), list(expected.items()))
        for mapping in (expected, index):
            self.assertEqual(mapping.pop(key), (10, 1))
            self.assertIsNone(mapping.pop(key, None))
            mapping.setdefault(key, (0, 0))
        self.assertEqual(list(index.items()), list(expected.items()))
        self.assertEqual(list(index.zone_items(8, 8, 0)), list(expected.items()))
        del index[key]
        self.assertNotIn(key, index)
        self.assertEqual(len(index), 1)

    def test_partner_search_includes_runtime_edits_without_unpacking_all_keys(self):
        from api.locs.loc_pairs import find_partner_pos

        self.apply([(1, 0, 0, 0, 0, 0), (42, 3, 0, 0, 10, 0),
                    (42, 1, 0, 1, 10, 0), (43, 2, 0, 0, 10, 0)])
        index = self.loader.loc_angles
        with patch.object(LocIndex, '__iter__', side_effect=AssertionError):
            self.assertEqual(find_partner_pos(index, 42, 66, 64), (67, 64, 0))
            del index[67, 64, 0, 42]
            index[65, 64, 1, 42] = (10, 2)
            index[6400, 64, 0, 42] = (10, 3)
            self.assertEqual(list(index.keys_for_id(42)), [(65, 64, 1, 42), (6400, 64, 0, 42)])
            self.assertEqual(find_partner_pos(index, 42, 6401, 64), (6400, 64, 0))
            self.assertIsNone(find_partner_pos(index, 44, 64, 64))

    def test_square_copy_reuse_and_all_zone_rotations(self):
        self.apply([(1, 2, 3, 0, 0, 0), (2, 1, 1, 1, 10, 2)])
        manager = InstanceRegionManager(self.loader)
        manager.loc_world = self.world
        source = list(self.world.loc_angles.items())
        region = manager.allocate([257], src_levels=(0, 1))
        x, z = region.to_instance(66, 67)
        old = self.world.capture_loc(x, z, 0, 1)
        self.assertTrue(old.active)
        self.assertEqual(self.world.loc_angles[*region.to_instance(65, 65), 1, 2], (10, 2))
        manager.free(region)
        self.assertFalse(old.active)
        for rotation, (dx, dz) in enumerate(((2, 3), (3, 5), (5, 4), (4, 2))):
            with self.subTest(rotation=rotation):
                fresh = manager.allocate_zoned([(0, 0, 0, 8, 8, 0, rotation)], 1, 1)
                self.assertEqual(fresh.slot, region.slot)
                self.assertFalse(old.active)
                key = fresh.base_x + dx, fresh.base_z + dz, 0, 1
                self.assertEqual(_lookup_loc(self.world, *key), (0, rotation))
                self.assertEqual(self.world.loc_angles[key], (0, rotation))
                manager.free(fresh)
                self.assertEqual(list(self.world.loc_angles.items()), source)
                self.assertEqual(len(self.world.static_locs), 1)

    def test_house_overlay_reads_only_room_zone_and_reverts_without_editing_source(self):
        self.apply([(29140, 2, 3, 0, 10, 1), (5, 9, 3, 0, 10, 0)])
        manager = InstanceRegionManager(self.loader)
        manager.loc_world = self.world
        region = manager.allocate_zoned([(0, 0, 0, 8, 8, 0, 0)], 1, 1)
        self.addCleanup(manager.free, region)
        plugin = ConstructionPlugin()
        plugin.server = SimpleNamespace(loc_world=self.world, map_loader=self.loader)
        room = Room("ACHIEVEMENT_GALLERY", 0, 0, 0, 0)
        active = ActiveHouse("builder", House(rooms=[room]), region, 1, 0)
        item = FurnitureItem("ACHIEVEMENT_ALTAR_SPACE", "ANCIENT_ALTAR", 2, 3, 10, 1)
        with patch.object(LocIndex, 'items', side_effect=AssertionError('global scan')):
            for remove, before, after in [(False, 29140, 29147), (True, 29147, 29140)]:
                tiles = plugin._room_tiles(active, room)
                self.assertEqual([t[2] for t in tiles], [before])
                self.assertEqual(plugin._apply_item(active, room, item, tiles, remove), 1)
                self.assertEqual([t[2] for t in plugin._room_tiles(active, room)], [after])
                self.assertEqual(self.world.loc_angles[66, 67, 0, 29140], (10, 1))
