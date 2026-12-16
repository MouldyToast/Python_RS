from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.instances.boss_instance_registry import BossInstanceRegistry
from api.instances.region.instance_placement import InstancePlacement
from api.registry.loc.loc_registry_normal import LocRegistryNormal
from api.registry.loc.loc_registry_result import LocRegistryResult
from api.registry.region.region_registry import RegionRegistry
from api.registry.region.region_registry_result import RegionRegistryResult as Result
from api.registry.zone.zone_update_transformer import ZoneUpdateTransformer
from api.repo.region.region_repository import RegionRepository
from content.bosses.kbd.instance import KbdInstanceScript
from engine.events.event_bus import EventBus
from engine.game.loc.loc_info import LocInfo
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.game.map_clock import MapClock
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_flag import RegionZoneFlag
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from engine.plugin.scripts.script_context import script_context
from engine.routefinder.collision_flags import BLOCK_WALK, ROOF, LOC, LOC_PROJ_BLOCKER
from engine.routefinder.collision_map import CollisionFlagMap
from server.app.modules.game_module import GameModule
from tests.zone_fixture import template_for


def world():
    graph = Injector()
    GameModule.bind(graph)
    loader = SimpleNamespace(collision=graph.get(CollisionFlagMap), load_square=Mock(),
                             loc_zones=graph.get(LocZoneStorage), loc_angles={}, get_loc_type=Mock())
    graph.bind_instance(GameMapLoader, loader)
    repo = graph.get(RegionRepository)
    assert repo.registry is graph.get(RegionRegistry)
    assert repo.registry._normal_loc_reg is graph.get(LocRegistryNormal)
    return loader, repo


class RegionIsolationTests(TestCase):
    def test_foreign_release_and_reused_slot_preserve_other_world(self):
        first, a = world()
        second, b = world()
        first.collision.set(800, 800, 0, BLOCK_WALK)
        second.collision.set(1600, 800, 0, ROOF)
        left = a.add(template_for([(0, 0, 0, 100, 100, 0, 0)]))
        right = b.add(template_for([(0, 0, 0, 200, 100, 0, 0)]))
        self.assertEqual((left.uid, left.slot), (right.uid, right.slot))
        self.assertFalse(a.is_valid(right))
        x, z = left.base_x, left.base_z
        key = (x >> 3, z >> 3, 0)
        self.assertEqual(a.registry.zone_copy_at(*key), (100, 100, 0, 0))
        self.assertEqual(first.collision.get(x, z, 0), BLOCK_WALK)
        with self.assertLogs("rsprox.instances.region", level="WARNING"):
            b.registry.unregister(left)
        self.assertIs(a.registry.unregister(left), Result.Delete.RemoveSmall)
        self.assertFalse(first.collision.is_zone_allocated(x, z, 0))
        self.assertIsNone(a.registry.zone_copy_at(*key))
        replacement = a.add(template_for([(0, 0, 0, 101, 101, 0, 1)]))
        self.assertEqual((left.slot, replacement.slot), (-1, 1))
        self.assertIs(a.registry.unregister(left), Result.Delete.UnexpectedSlot)
        self.assertTrue(a.is_valid(replacement))
        self.assertEqual(a.registry.zone_copy_at(*replacement.south_west_zone), (101, 101, 0, 1))
        self.assertTrue(b.is_valid(right))
        self.assertEqual(b.registry.zone_copy_at(*key), (200, 100, 0, 0))
        self.assertEqual(second.collision.get(x, z, 0), ROOF)

    def test_failed_copy_releases_partial_collision_and_slot(self):
        loader, repo = world()
        original = repo.registry.register_zone
        copied = []

        def copy_then_fail(*args):
            original(*args)
            copied.append(args[0])
            raise RuntimeError("abort copy")

        with patch.object(repo.registry, "register_zone", side_effect=copy_then_fail):
            with self.assertRaisesRegex(RuntimeError, "abort copy"):
                repo.add(template_for([(0, 0, 0, 100, 100, 0, 0)]))
        region, = copied
        self.assertEqual(repo.registry.region_count, 0)
        self.assertFalse(loader.collision.is_zone_allocated(region.base_x, region.base_z, 0))
        self.assertIsNone(repo.registry.zone_copy_at(region.base_x >> 3, region.base_z >> 3, 0))
        self.assertEqual(region.slot, -1)
        self.assertEqual(repo.add(InstancePlacement.from_squares([9033]).region_template).slot, 1)

    def test_preview_swap_rejects_stale_handle_and_clears_new_zone(self):
        _, repo = world()
        room = repo.add(template_for([(0, 0, 0, 100, 100, 0, 0)]))
        key = (1 + (room.base_x >> 3), room.base_z >> 3, 0)
        self.assertIsNone(repo.registry.replace_zone(room, key, (10, 20, 0, 3)))
        repo.registry.unregister(room)
        self.assertIsNone(repo.registry.zone_copy_at(*key))
        with self.assertRaises(ValueError):
            repo.registry.replace_zone(room, key, (20, 30, 0, 0))

    def test_boss_specs_are_built_during_each_world_startup(self):
        a, b = BossInstanceRegistry(), BossInstanceRegistry()
        for registry in (a, b):
            self.assertIsNone(registry.first())
            KbdInstanceScript(Mock(), registry, MapClock()).startup(script_context(EventBus()))
        a.get("kbd").region_ids.clear()
        self.assertEqual(b.get("kbd").region_ids, [9033])

    def test_normal_registry_exact_deletion_restoration_and_isolation(self):
        loader, repo = world()
        other_loader, other = world()
        normal = repo.registry._normal_loc_reg
        loader.get_loc_type.return_value = dict(width=2, length=1, block_walk=2, block_range=True,
                                                  break_route_finding=False)
        tile = CoordGrid.from_coords(3201, 3201, 2)
        zone = ZoneKey.from_coords(tile)
        original = LocInfo.from_parts(tile, 42, 10, 1)
        wall = LocInfo.from_parts(tile, 0, 0, 0)
        replacement = LocInfo.from_parts(tile, 65536, 9, 0)
        for loc in (original, wall):
            loader.loc_zones.map_locs.put(loc)
            self.assertIs(normal.add(loc), LocRegistryResult.Add.NormalMapLoc)
        normal.updates.clear()
        self.assertIs(normal.delete(original), LocRegistryResult.Delete.NormalMapLoc)
        self.assertIsNone(normal.find_type(tile, 42))
        self.assertIsNone(normal.find_shape(tile, 10))
        self.assertEqual(list(normal.find_all(zone)), [wall])
        self.assertEqual(loader.collision.get(3201, 3202, 2), 0)
        self.assertIs(normal.add(replacement), LocRegistryResult.Add.NormalSpawned)
        self.assertEqual(normal.find_shape(tile, 9), replacement)
        self.assertIsNone(normal.find_shape(tile, 10))
        self.assertIsNone(normal.find_type(tile, 42))
        self.assertEqual(normal.find_type(tile, 0), wall)
        self.assertEqual(list(normal.find_all(zone)), [replacement, wall])
        self.assertEqual(loader.collision.get(3202, 3201, 2), LOC | LOC_PROJ_BLOCKER)
        for shape, angle in ((10, 0), (9, 1)):
            stale = LocInfo.from_parts(tile, 65536, shape, angle)
            self.assertIs(normal.delete(stale), LocRegistryResult.Delete.LocNotFound)
        self.assertEqual(len(normal.updates.get(zone)), 2)
        self.assertIs(normal.delete(replacement), LocRegistryResult.Delete.NormalSpawned)
        self.assertEqual(normal.find_type(tile, 42), original)
        self.assertEqual(loader.collision.get(3201, 3202, 2), LOC | LOC_PROJ_BLOCKER)
        self.assertEqual(loader.collision.get(3202, 3201, 2), 0)
        self.assertEqual(list(normal.updates.get(zone)), [
            ZoneUpdateTransformer.to_loc_del_prot(original),
            ZoneUpdateTransformer.to_loc_add_change_prot(replacement),
            ZoneUpdateTransformer.to_loc_add_change_prot(original),
        ])
        self.assertFalse(other.registry._normal_loc_reg.updates.updated_zones)
        self.assertEqual(other_loader.collision.zone_count, 0)
        self.assertEqual(other_loader.loc_zones.total_loc_count(), 0)

    def test_zone_copy_bits_bounds_and_working_area(self):
        for x in (6399, 6400):
            coords = CoordGrid.from_coords(x, 16, 3)
            for key in (coords, ZoneKey.from_coords(coords)):
                self.assertEqual(RegionRegistry.in_working_area(key), x >= 6400)
        _, repo = world()
        with self.assertRaises(ValueError):
            repo.registry._normal_loc_reg.add(LocInfo.from_parts(coords, 42, 10, 0))
        source = ZoneKey.from_zone(1023, 2047, 3)
        copy = RegionZoneCopy.from_zone(source, 3, RegionZoneFlag.Flag3)
        self.assertEqual(copy.packed, (5 << 26) - 2)
        self.assertEqual((copy.normal_zone(), copy.inverse_rotation, copy.unique_flag), (source, 1, 4))
        self.assertEqual(repo.registry[source], RegionZoneCopy.NULL)
        for invalid, rot in ((ZoneKey.from_zone(1024, 0, 0), 0), (source, 4), (source, -1)):
            with self.assertRaises(ValueError):
                RegionZoneCopy.from_zone(invalid, rot)

    def test_rotated_live_footprint_remaps_and_releases_on_slot_reuse(self):
        loader, repo = world()
        loader.get_loc_type.return_value = dict(width=2, length=1, block_walk=2, block_range=False,
                                                  break_route_finding=False)
        normal = repo.registry._normal_loc_reg
        source = CoordGrid.from_coords(807, 802, 1)
        original = LocInfo.from_parts(source, 42, 10, 0)
        loader.loc_zones.map_locs.put(original)
        loader.loc_angles[807, 802, 1, 42] = (10, 0)
        normal.delete(original)
        normal.add(LocInfo.from_parts(source, 43, 9, 0))
        loader.collision.set(808, 800, 1, 0)
        placements = [(0, 0, 2, 101, 100, 1, 0), (0, 1, 2, 100, 100, 1, 1)]
        region = repo.add(template_for(placements))
        x, z = region.base_x + 2, region.base_z + 7
        dest = CoordGrid.from_coords(x, z, 2)
        self.assertIs(repo.registry[dest], region)
        self.assertTrue(repo.registry.is_valid(region.slot, region.uid))
        self.assertEqual(region.remapped_loc_coords(dest), source)
        self.assertNotIn((x, z, 2, 42), loader.loc_angles)
        self.assertEqual(loader.loc_angles[x, z, 2, 43], (9, 1))
        self.assertEqual(loader.collision.get(x, z, 2), LOC)
        self.assertEqual(loader.collision.get(x, z + 1, 2), LOC)
        loader.loc_zones.spawned_locs.put(LocInfo.from_parts(dest, 44, 10, 0))
        repo.registry.unregister(region)
        self.assertIsNone(repo.registry[dest])
        self.assertIsNone(region.remapped_loc_coords(dest))
        self.assertEqual(loader.loc_zones.spawned_loc_count(), 1)
        self.assertNotIn((x, z, 2, 43), loader.loc_angles)
        self.assertFalse(loader.collision.is_zone_allocated(x, z, 2))
        other = repo.add(template_for(placements[:1]))
        self.assertEqual((region.slot, other.slot), (-1, 1))
        self.assertFalse(repo.registry.is_valid(region.slot, region.uid))
        self.assertIsNone(other.remapped_loc_coords(dest))
        self.assertTrue(repo.registry.is_valid(other.slot, other.uid))

    def test_failed_duplicate_and_out_of_bounds_copies_do_not_leak(self):
        loader, repo = world()
        placement = (0, 0, 0, 100, 100, 0, 0)
        for rows in ([placement, placement], [(*placement[:-1], 4)]):
            with self.assertRaises(ValueError):
                repo.add(template_for(rows))
            self.assertEqual(repo.registry.region_count, 0)
            self.assertEqual(loader.collision.zone_count, 0)
        self.assertEqual(repo.add(template_for([placement])).slot, 0)

    def test_border_and_missing_zone_cleanup_do_not_clear_an_occupied_zone(self):
        loader, repo = world()
        region = repo.add(template_for([(0, 0, 0, 100, 100, 0, 0)]))
        x, z = region.base_x, region.base_z
        empty = ((x, z + 8), (x, z - 8), (x - 8, z), (x + 8, z + 8), (x, z + 16))
        for level in (0, 1):
            for sx, sz in empty:
                loader.collision.set(sx, sz, level, LOC)
        loader.collision.set(x, z, 0, ROOF)
        repo.registry.clear_null_region_zones(region, 0)
        repo.registry.clear_null_border_zones(region, 0)
        for sx, sz in empty:
            self.assertFalse(loader.collision.is_zone_allocated(sx, sz, 0))
            self.assertTrue(loader.collision.is_zone_allocated(sx, sz, 1))
        self.assertEqual(loader.collision.get(x, z, 0), ROOF)
        repo.registry.unregister(region)
        for sx, sz in empty:
            self.assertFalse(loader.collision.is_zone_allocated(sx, sz, 1))
