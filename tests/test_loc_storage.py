"""Pinned OpenRune scenery geometry, packed storage and replay."""
from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from or_cache.types.object_server_type import ObjectServerType
from api.core.core_module import CoreModule
from engine.game.loc.loc_angle import LocAngle
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_layer import LocLayer
from engine.game.loc.loc_shape import LocShape
from engine.game.loc.loc_zone_key import LocZoneKey
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc_world import LocWorld, _lookup_loc
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from engine.map.map_loader import TILE_BLOCK_MAP_SQUARE, TILE_LINK_BELOW, TILE_REMOVE_ROOFS
from engine.routefinder.flag.collision_flag import (
    BLOCK_WALK, LOC, ROOF, WALL_WEST,
)
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.loc.loc_layer_constants import LocLayerConstants


class LocStorageTest(TestCase):
    def test_entity_boundaries_and_deletion_keep_geometry(self):
        for id, shape, angle in product((0, 65535, 65536, 0xffffff), range(32), range(4)):
            entity = LocEntity.from_parts(id, shape, angle)
            self.assertEqual(entity.packed, id | shape << 24 | angle << 29)
            self.assertEqual(tuple(entity), (id, shape, angle))
            self.assertNotEqual(entity, LocEntity.NULL)
            self.assertEqual(tuple(entity.copy(id=LocEntity.NULL.id)), (0xffffff, shape, angle))
        self.assertEqual(LocEntity.NULL.packed, -1)
        for parts in ((-1, 0, 0), (1 << 24, 0, 0), (1, -1, 0), (1, 32, 0),
                      (1, 0, -1), (1, 0, 4)):
            with self.assertRaises(ValueError):
                LocEntity.from_parts(*parts)

    def test_all_shape_layers_and_turns(self):
        for shape, layer in enumerate([0] * 4 + [1] * 5 + [2] * 13 + [3]):
            self.assertEqual(LocLayerConstants.of(shape), layer)
            self.assertEqual(LocShape(shape).id, shape)
        loc = LocInfo.from_parts(CoordGrid.from_coords(1, 7, 3), 70000, 9, 3)
        self.assertIs(loc.shape, LocShape.WallDiagonal)
        self.assertEqual(loc.layer, LocLayer.Ground)
        self.assertIs(loc.angle, LocAngle.South)
        self.assertIs(loc.turn_angle(), LocAngle.West)
        self.assertIs(loc.turn_angle(-5), LocAngle.East)
        self.assertTrue(loc.is_type(SimpleNamespace(id=70000)))
        with self.assertRaises(NotImplementedError):
            LocLayerConstants.of(23)
        with self.assertRaises(ValueError):
            LocAngle(4)

    def test_signed_slot_uses_layer_independent_of_plane(self):
        packed = set()
        for x, z, layer in product(range(8), range(8), range(4)):
            key = LocZoneKey.from_local(x, z, layer)
            self.assertEqual(tuple(key), (x, z, layer))
            self.assertEqual(key.packed & 255, z | x << 3 | layer << 6)
            packed.add(key.packed)
            for level in range(4):
                self.assertEqual(LocZoneKey.from_grid(ZoneGrid.from_local(x, z, level), layer), key)
        self.assertEqual(packed, set(range(-128, 128)))
        for parts in ((-1, 0, 0), (8, 0, 0), (0, 8, 0), (0, -1, 0), (0, 0, 4), (0, 0, -1)):
            with self.assertRaises(ValueError):
                LocZoneKey.from_local(*parts)

    def loader(self):
        bindings = Injector()
        CoreModule.bind(bindings)
        with patch('engine.map.map_loader.ArchiveIndex.parse'):
            loader = GameMapLoader(Mock(), collision=bindings.get(CollisionFlagMap),
                                   loc_zones=bindings.get(LocZoneStorage))
        loader._loc_types = {i: ObjectServerType(i, width=2, block_walk=1, block_range=False) for i in (0, 42, 65536)}
        return loader

    def test_bridge_column_collision_static_and_spawned_layers_across_worlds(self):
        loader, other = self.loader(), self.loader()
        tiles = bytearray(4 * 4096)
        offset = (3 << 6) | 5
        tiles[offset] = TILE_BLOCK_MAP_SQUARE
        tiles[4096 + offset] = TILE_LINK_BELOW
        tiles[8192 + offset] = TILE_BLOCK_MAP_SQUARE
        tiles[12288 + offset] = TILE_REMOVE_ROOFS
        loader._apply_terrain(3200, 3200, tiles)
        loader._apply_locs(MapSquareKey.from_coords(50, 50), tiles, [
            (42, 3, 5, 0, 22, 1), (0, 3, 5, 2, 0, 0), (65536, 3, 5, 2, 9, 1),
        ])
        self.assertFalse(loader.collision.is_zone_allocated(3203, 3205, 3))
        self.assertEqual(loader.collision.get(3203, 3205, 0), 0)
        self.assertEqual(loader.collision.get(3203, 3205, 1), BLOCK_WALK | WALL_WEST | LOC)
        self.assertEqual(loader.collision.get(3203, 3206, 1), LOC)
        self.assertEqual(loader.collision.get(3203, 3205, 2), ROOF)
        self.assertEqual(loader.loc_zones.map_loc_count(), 2)
        coords = CoordGrid.from_coords(3203, 3205, 1)
        self.assertIn(LocInfo.from_parts(coords, 0, 0, 0), loader.loc_zones.map_locs)
        world = LocWorld(loader.collision, loader._loc_types, updates=ZoneUpdateMap(), loc_zones=loader.loc_zones)
        world.loc_angles = loader.loc_angles
        zone = ZoneKey.from_coords(coords)
        world.loc_del(3203, 3205, 1, 65536, 9, 1)
        deleted, = world.visual_changes(zone)
        self.assertEqual(tuple(deleted.entity), (0xffffff, 9, 1))
        self.assertEqual(world.live_loc_is(3203, 3205, 1, 65536), (None, None))
        self.assertEqual(_lookup_loc(world, 3203, 3205, 1, 65536), (9, 1))
        self.assertEqual(world.live_loc_is(3203, 3205, 1, 0), (0, 0))
        self.assertEqual(loader.collision.get(3203, 3205, 1), BLOCK_WALK | WALL_WEST)
        world.loc_add(3203, 3205, 1, 65536, 9, 1)
        self.assertFalse(list(world.visual_changes(zone)))
        self.assertEqual(loader.collision.get(3203, 3206, 1), LOC)
        self.assertEqual(other.loc_zones.total_loc_count(), 0)
        self.assertEqual(other.collision.zone_count, 0)

    def test_cleanup_preserves_adjacent_tile_on_every_level(self):
        world = LocWorld(CollisionFlagMap(), {}, updates=ZoneUpdateMap())
        for level in range(4):
            world.loc_add(7, 2, level, 70000, 9, 2)
            world.loc_add(7, 3, level, 42, 0, 0)
            world.loc_add(8, 2, level, 42, 0, 0)
        world.clear_rect(7, 2, 9, 3)
        self.assertEqual(world.loc_zones.total_zone_count(), 4)
        self.assertEqual(world.loc_zones.spawned_loc_count(), 4)
        for level in range(4):
            self.assertEqual(world.live_loc_is(7, 3, level, 42), (0, 0))
            self.assertEqual(world.live_loc_is(7, 2, level, 70000), (None, None))

    def test_stale_removal_and_masked_map_restoration(self):
        loader = self.loader()
        loader._apply_locs(MapSquareKey.from_coords(50, 50), bytearray(16384),
                           [(42, 3, 5, 0, 10, 1)])
        world = LocWorld(loader.collision, loader._loc_types, updates=ZoneUpdateMap(), loc_zones=loader.loc_zones)
        world.loc_angles = loader.loc_angles
        self.assertTrue(world.loc_del(3203, 3205, 0, 42, 10, 1))
        world.loc_add(3203, 3205, 0, 65536, 9, 0)
        self.assertEqual(loader.collision.get(3204, 3205, 0), LOC)
        self.assertFalse(world.loc_del(3203, 3205, 0, 42, 10, 1))
        self.assertFalse(world.loc_del(3203, 3205, 0, 65536, 9, 1))
        self.assertEqual(world.live_loc_is(3203, 3205, 0, 65536), (9, 0))
        self.assertTrue(world.loc_del(3203, 3205, 0, 65536, 9, 0))
        self.assertEqual(world.live_loc_is(3203, 3205, 0, 42), (10, 1))
        self.assertEqual(loader.collision.get(3204, 3205, 0), 0)
        self.assertEqual(loader.collision.get(3203, 3206, 0), LOC)
        self.assertEqual(world.loc_zones.spawned_loc_count(), 0)

    def test_raw_lookup_matches_tile_plane_layer_and_exact_shape(self):
        from api.registry.loc.internal_extensions import (
            find_layer, find_shape, find_type, to_loc_zone_grid_key,
        )
        locs = LocZoneStorage().map_locs
        tile = CoordGrid.from_coords(3207, 3207, 2)
        wall = LocInfo.from_parts(tile, 0, 0, 0)
        ground = LocInfo.from_parts(tile, 65536, 9, 1)
        for loc in (LocInfo.from_parts(tile.translate(-1, 0), 65536, 10, 2), wall, ground):
            locs.put(loc)
        self.assertEqual(to_loc_zone_grid_key(ground).packed, -65)
        self.assertEqual(find_layer(locs, tile, LocLayer.Wall), wall)
        self.assertEqual(find_type(locs, tile, 0), wall)
        self.assertEqual(find_type(locs, tile, 65536), ground)
        self.assertEqual(find_shape(locs, tile, 9), ground)
        self.assertIsNone(find_shape(locs, tile, 10))
        self.assertIsNone(find_type(locs, tile.translate(0, -1), 65536))
        self.assertIsNone(find_type(locs, tile.translate(0, 0, -1), 65536))
        self.assertIsNone(find_layer(locs, tile, LocLayer.GroundDecor))
        self.assertEqual(locs.zone_count, 1)

    def test_region_results_distinguish_add_delete_and_capture_slot_lifetime(self):
        from api.registry.loc.loc_registry_result import LocRegistryResult, is_success
        add, delete = LocRegistryResult.Add, LocRegistryResult.Delete
        for action in (add, delete):
            self.assertFalse(is_success(action.RegionNotRegistered))
            self.assertFalse(is_success(action.RegionZoneNotRegistered))
            self.assertTrue(is_success(action.NormalMapLoc))
            self.assertTrue(is_success(action.NormalSpawned))
            result = action.RegionSpawned(7, 19)
            self.assertTrue(is_success(result))
            self.assertIsInstance(result, action.RegionSuccess)
            self.assertEqual((result.region_slot, result.region_uid), (7, 19))
        self.assertFalse(is_success(delete.LocNotFound))
        self.assertTrue(is_success(delete.RegionMapLoc(7, 19)))
        self.assertNotEqual(add.NormalSpawned, delete.NormalSpawned)
        self.assertNotEqual(add.RegionSpawned(7, 19), delete.RegionSpawned(7, 19))

    def test_collision_footprints_and_removing_from_an_absent_zone(self):
        from engine.game.map.collision.collision_flag_map_extensions import add_loc, remove_loc
        from engine.routefinder.flag.collision_flag import LOC_PROJ_BLOCKER, LOC_ROUTE_BLOCKER

        tile = CoordGrid.from_coords(3207, 3207, 3)
        loc_type = ObjectServerType(42, width=3, length=2, break_route_finding=True)
        for shape, angle in product((9, 10, 11, 12, 21), range(4)):
            loc = LocInfo.from_parts(tile, 42, shape, angle)
            collision = CollisionFlagMap()
            remove_loc(collision, loc, loc_type)
            self.assertEqual(collision.zone_count, 0)
            width, length = (2, 3) if angle & 1 else (3, 2)
            for x, z in product(range(3), repeat=2):
                collision.set(tile.x + x, tile.z + z, tile.level, ROOF)
            add_loc(collision, loc, loc_type)
            for x, z in product(range(3), repeat=2):
                mask = LOC | LOC_PROJ_BLOCKER | LOC_ROUTE_BLOCKER if x < width and z < length else 0
                self.assertEqual(collision.get(tile.x + x, tile.z + z, tile.level), mask | ROOF)
            remove_loc(collision, loc, loc_type)
            for x, z in product(range(3), repeat=2):
                self.assertEqual(collision.get(tile.x + x, tile.z + z, tile.level), ROOF)

    def test_unknown_type_does_not_fabricate_collision(self):
        world = LocWorld(CollisionFlagMap(), {}, updates=ZoneUpdateMap())
        world.place_loc(3207, 3207, 1, 70000, 0, 2)
        self.assertEqual(world.live_loc_is(3207, 3207, 1, 70000), (0, 2))
        self.assertEqual(world.collision.zone_count, 0)
        self.assertTrue(world.remove_loc(3207, 3207, 1, 70000, 0, 2))
        self.assertEqual(world.collision.zone_count, 0)
