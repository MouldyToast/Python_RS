from types import SimpleNamespace
from unittest import TestCase

from api.instances.region.instance_placement import InstancePlacement
from api.registry.region.region_registry import RegionRegistry
from api.registry.region.region_registry_result import RegionRegistryResult as Result
from api.repo.region.region_template import RegionTemplate
from api.sailing.boat_scene import alloc_boat_instance
from engine.game.loc.loc_info import LocInfo
from engine.game.region.region import Region
from or_cache.types.object_server_type import ObjectServerType
from engine.game.region.region_list import RegionListLarge, RegionListSmall, RegionListWorldEntity
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_flag import RegionZoneFlag
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.flag.collision_flag import ROOF, WALL_WEST
from tests.test_region_registry import world


class RegionAllocationTests(TestCase):
    def test_all_11336_slots_round_trip_without_overlap(self):
        bands = [
            (RegionRegistry.working_area_large, RegionListLarge(), 420, (6464, 64), 10240, 64),
            (RegionRegistry.working_area_small, RegionListSmall(), 1700, (10304, 64), 14080, 64),
            (RegionRegistry.working_area_world_entity, RegionListWorldEntity(), 9216, (14080, 0), 16384, 0),
        ]
        for area, slots, capacity, first, end, gap in bands:
            self.assertEqual(slots.capacity, capacity)
            self.assertEqual(slots.next_free_slot(), 0)
            self.assertEqual(area.horizontal_region_cap * area.vertical_region_cap, capacity)
            self.assertEqual(area.calculate_coord(0), CoordGrid.from_coords(*first))
            self.assertEqual(area.calculate_coord(1).x - first[0] - area.region_square_length, gap)
            self.assertEqual(area.calculate_coord(capacity - 1).x + area.region_square_length, end)
            area.assert_valid_bounds(capacity)
            with self.assertRaises(ValueError):
                area.assert_valid_bounds(capacity - 1)
            with self.assertRaises(ValueError):
                area.calculate_coord(capacity)
            with self.assertRaises(ValueError):
                area.calculate_slot(CoordGrid.from_coords(6399, 3200))
            for slot in range(capacity):
                sw = area.calculate_coord(slot)
                last = sw.translate(area.region_square_length - 1, area.region_square_length - 1)
                self.assertEqual(area.calculate_slot(sw), slot)
                self.assertEqual(area.calculate_slot(last), slot)
                self.assertEqual(sum(last in band[0] for band in bands), 1)

    def test_same_slot_in_three_lists_is_independent_and_invalidated_on_release(self):
        _, repo = world()
        reg = repo.registry
        small = reg.register_small().region
        large = reg.register_large().region
        boat = reg.register_world_entity().region
        self.assertEqual([small.slot, large.slot, boat.slot], [0, 0, 0])
        self.assertEqual([small.uid, large.uid, boat.uid], [0, 1, 2])
        self.assertEqual(reg.region_count, 3)
        for current in (small, large, boat):
            self.assertTrue(repo.is_valid(current))
            self.assertIs(reg[current.south_west], current)
        self.assertIs(reg.unregister(large), Result.Delete.RemoveLarge)
        self.assertIs(reg.unregister(large), Result.Delete.UnexpectedSlot)
        self.assertEqual(large.slot, Region.INVALID_SLOT)
        self.assertFalse(reg.is_valid(0, large.uid))
        self.assertTrue(repo.is_valid(small))
        self.assertTrue(repo.is_valid(boat))
        self.assertIs(reg.unregister(boat), Result.Delete.RemoveWorldEntity)
        self.assertIs(reg.unregister(small), Result.Delete.RemoveSmall)

    def test_fallback_exhaustion_and_wrap_do_not_revalidate_stale_identity(self):
        _, repo = world()
        registry = repo.registry
        rooms = [registry.register_small().region for _ in range(1700)]
        self.assertIs(registry.register_small(), Result.Add.NoAvailableSlot)
        template = RegionTemplate.create()
        template[0, 0, 0] = ZoneKey.from_zone(400, 400, 0)
        fallback = repo.add(template)
        self.assertEqual((fallback.base_x, fallback.base_z), (6464, 64))
        for _ in range(419):
            self.assertIsInstance(registry.register_large(), Result.Add.CreateLarge)
        self.assertIsNone(repo.add(template))
        stale = rooms[42]
        registry.unregister(stale)
        fresh = repo.add(template)
        self.assertEqual(fresh.slot, 42)
        self.assertFalse(registry.is_valid(fresh.slot, stale.uid))
        self.assertTrue(repo.is_valid(fresh))
        self.assertTrue(repo.is_valid(fallback))

    def test_final_world_entity_slot_does_not_wrap_collision_at_world_edge(self):
        loader, repo = world()
        reg = repo.registry
        for _ in range(9215):
            reg.register_world_entity()
        last = reg.register_world_entity().region
        self.assertEqual((last.base_x, last.base_z), (16320, 16320))
        self.assertEqual(last.zone_length, 8)
        self.assertEqual(last.north_east_zone, ZoneKey.from_zone(2047, 2047, 0))
        self.assertEqual(last.to_zone_list()[-1], ZoneKey.from_zone(2047, 2047, 3))
        self.assertIs(reg.register_world_entity(), Result.Add.NoAvailableSlot)
        loader.collision.set(0, 16320, 0, ROOF)
        loader.collision.set(16320, 0, 0, ROOF)
        reg.unregister(last)
        self.assertEqual(loader.collision.get(0, 16320, 0), ROOF)
        self.assertEqual(loader.collision.get(16320, 0, 0), ROOF)

    def test_edge_wall_and_teardown_cannot_touch_the_other_deck(self):
        loader, repo = world()
        first = alloc_boat_instance(SimpleNamespace(template_zone=(100, 100), subscene_size=(8, 1)), repo)
        x, z = first.base_x + 63, first.base_z
        loader.collision.set(x, z, 0, ROOF)
        loader.collision.set(1600, 800, 0, 0)
        loader.get_loc_type.return_value = ObjectServerType(10, block_walk=1, block_range=False)
        wall = LocInfo.from_parts(CoordGrid.from_coords(1600, 800), 10, 0, 0)
        loader.loc_zones.map_locs.put(wall)
        second = alloc_boat_instance(SimpleNamespace(template_zone=(200, 100), subscene_size=(1, 2)), repo)
        self.assertEqual(second.base_x, x + 1)
        self.assertTrue(second.contains(x + 1, z + 15))
        self.assertFalse(second.contains(x + 1, z + 16))
        self.assertEqual(loader.collision.get(x + 1, z, 0), WALL_WEST)
        self.assertEqual(loader.collision.get(x, z, 0), ROOF)
        repo.registry.unregister(second)
        self.assertEqual(loader.collision.get(x, z, 0), ROOF)
        self.assertTrue(repo.is_valid(first))

    def test_flagged_copies_inverse_rotation_and_template_reuse(self):
        _, repo = world()
        source = ZoneKey.from_zone(400, 400, 1)
        template = RegionTemplate.create()
        flags = (None, RegionZoneFlag.Flag1, RegionZoneFlag.Flag2, RegionZoneFlag.Flag3)
        for rotation, flag in enumerate(flags):
            template[rotation, 0, 2] = RegionZoneCopy.from_zone(source, rotation, flag)
        with self.assertRaises(ValueError):
            RegionZoneCopy.from_zone(source, 0, RegionZoneFlag.Flag4)
        first, second = repo.add(template), repo.add(template)
        for region in (first, second):
            for rotation, flag in enumerate(flags):
                for x in range(8):
                    for z in range(8):
                        tile = source.to_coords().translate(x, z)
                        copy = region.normal[tile, flag]
                        self.assertEqual(copy.level, 2)
                        self.assertEqual(copy.x >> 3, region.south_west_zone.x + rotation)
                        self.assertEqual(repo.registry.normalize_coords(copy), tile)
            self.assertEqual(region.normal[1, 50, 50, 0, 0], region.normal[source.to_coords()])
        old = first.normal[source.to_coords()]
        repo.registry.unregister(first)
        self.assertEqual(repo.registry.normalize_coords(old), CoordGrid.NULL)
        with self.assertRaises(KeyError):
            first.normal[source.to_coords()]
        self.assertEqual(second.normal[source.to_coords()].x, second.base_x)

    def test_rotated_rectangle_and_multisquare_placement(self):
        _, repo = world()
        template = RegionTemplate.create()
        template.copy(100, 100, 0, zone_width=3, zone_length=2, rotation=1)
        room = repo.add(template)
        self.assertEqual(repo.registry.zone_copy_at(*room.south_west_zone), (102, 100, 0, 1))
        self.assertEqual(repo.registry.zone_copy_at(*room.south_west_zone.translate(1, 2)), (100, 101, 0, 1))
        placement = InstancePlacement.from_squares([9033, 9545], src_levels=[0, 1])
        room = repo.add(placement.region_template)
        self.assertEqual(room.zone_length, 40)
        coords = placement.to_instance(room, 2271, 4680)
        self.assertEqual(placement.to_source(room, *coords), (2271, 4680))
        for plane in (0, 1):
            self.assertEqual(room.normal[CoordGrid.from_coords(2271, 4680, plane)],
                             CoordGrid.from_coords(*coords, plane))
        self.assertFalse(room.contains(room.base_x + 64, room.base_z))

    def test_activity_is_world_local_across_word_boundaries_and_planes(self):
        _, repo = world()
        _, other = world()
        room = repo.registry.register_large().region
        next_room = other.registry.register_large().region
        activity = repo.registry._zone_activity
        sw, ne = room.south_west_zone, room.north_east_zone
        for outside in (sw.translate_x(-1), sw.translate_z(-1), ne.translate_x(1), ne.translate_z(1)):
            activity.flag(outside)
        self.assertTrue(repo.registry.is_empty(room))
        for level in range(4):
            for z in (sw.z, 31, 32, ne.z):
                zone = ZoneKey.from_zone(ne.x, z, level)
                activity.flag(zone)
                self.assertTrue(activity.is_flagged(sw, ne, level))
                self.assertFalse(activity.is_flagged(sw, ne, (level + 1) % 4))
                self.assertFalse(repo.registry.is_empty(room))
                self.assertTrue(other.registry.is_empty(next_room))
                activity.unflag(zone)
                self.assertTrue(repo.registry.is_empty(room))
        with self.assertRaises(ValueError):
            activity.is_flagged(sw, ne, -1)
