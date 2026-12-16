from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from api.area_checker.area_checker import AreaChecker
from api.repo.region.region_repository import RegionRepository
from config import DATA_DIR
from engine.game.area.area_index import AreaIndex
from engine.game.area.polygon.polygon_map_square_builder import PolygonMapSquareBuilder
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.game.multiway_areas import MultiwayAreaIndex
from engine.map.area.map_area_definition import MapAreaDefinition
from engine.map.area.map_area_definitions import MapAreaDefinitions
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.util.local_map_square_zone import LocalMapSquareZone
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from server.app.modules.game_module import GameModule
from tests.zone_fixture import template_for


def world():
    graph = Injector()
    GameModule.bind(graph)
    graph.bind_instance(GameMapLoader, SimpleNamespace(
        collision=graph.get(CollisionFlagMap), loc_zones=graph.get(LocZoneStorage),
        loc_angles={}, load_square=Mock(), get_loc_type=Mock(),
    ))
    return graph


class AreaCheckerTests(TestCase):
    def test_rotations_change_planes_and_released_or_foreign_zones_have_no_copy(self):
        first, other = world(), world()
        check = first.get(AreaChecker)
        self.assertIs(first.get(AreaChecker), check)
        source = CoordGrid.from_coords(801, 818, 2)
        for graph in first, other:
            graph.get(AreaIndex).register_all(source, [32766])
        repo = first.get(RegionRepository)
        self.assertTrue(check.in_area("area.multiway", source))
        for rotation, (x, z) in enumerate(((1, 2), (2, 6), (6, 5), (5, 1))):
            region = repo.add(template_for([(0, 0, 1, 100, 102, 2, rotation)]))
            copied = region.south_west.translate(x, z, 1)
            self.assertTrue(check.in_area("area.multiway", copied))
            self.assertFalse(check.in_area("area.multiway", copied.translate(1, 0)))
            self.assertFalse(other.get(AreaChecker).in_area("area.multiway", copied))
            repo.registry.unregister(region)
            self.assertFalse(check.in_area("area.multiway", copied))

    def test_target_exclusion_precedes_traversal_but_expanded_list_filters_after(self):
        graph = world()
        check = graph.get(AreaChecker)
        index = graph.get(AreaIndex)
        index.register_all(CoordGrid.ZERO, [1])
        index.register_includes(2, [1])
        index.register_includes(1, [2])
        index.register_includes(32766, [2])
        index.register_excludes(32766, {2})
        self.assertTrue(check.in_area("area.multiway", CoordGrid.ZERO))
        expanded = []
        index.put_areas_including_parents(CoordGrid.ZERO, expanded)
        self.assertEqual(expanded, [1, 2])
        index.register_excludes(32766, {1})
        self.assertFalse(check.in_area("area.multiway", CoordGrid.ZERO))
        with self.assertRaises(ValueError):
            check.in_area("loc.multiway", CoordGrid.ZERO)
        with self.assertRaises(KeyError):
            check.in_area("area.unknown", CoordGrid.ZERO)

    def test_deep_shared_parent_chain_with_cycle(self):
        graph = world()
        index = graph.get(AreaIndex)
        index.register_all(CoordGrid.ZERO, [0, 1])
        for area in range(1, 1500):
            index.register_includes(area, [area - 1])
        index.register_includes(1, [1499])
        check = graph.get(AreaChecker)
        self.assertFalse(check.in_area("area.multiway", CoordGrid.ZERO))
        index.register_includes(32766, [1499])
        self.assertTrue(check.in_area("area.multiway", CoordGrid.ZERO))

    def test_json_membership_through_world_loader_and_isolated_checker(self):
        source = MultiwayAreaIndex().load(DATA_DIR / "multiway.json")
        graph = world()
        index = graph.get(AreaIndex)
        GameMapLoader.put_areas(index, source.map_area_definitions())
        check = graph.get(AreaChecker)
        tower = CoordGrid.from_coords(3105, 3162)
        self.assertTrue(check.in_area("area.multiway", tower))
        self.assertFalse(world().get(AreaChecker).in_area("area.multiway", tower))
        self.assertFalse(check.in_area("area.multiway", CoordGrid.from_coords(3104, 9576)))
        self.assertTrue(check.in_area("area.multiway", tower))


class AreaDefinitionTests(TestCase):
    def test_local_zones_round_trip_including_signed_bytes(self):
        for value in range(256):
            zone = LocalMapSquareZone(value)
            tile = zone.to_coords(3200, 3136)
            self.assertEqual(LocalMapSquareZone.from_zone(ZoneKey.from_coords(tile)), zone)
            self.assertEqual(LocalMapSquareZone(value - 256).to_coords(3200, 3136), tile)
        for invalid in ((8, 0, 0), (1, -1, 0), (2, 2, 4)):
            with self.assertRaises(ValueError):
                LocalMapSquareZone.from_coords(*invalid)

    def test_plane_union_promotion_and_local_coordinates(self):
        builder = PolygonMapSquareBuilder()
        for level in range(4):
            builder.add_plane(1, level, (1 << 4096) - 1)
        for z in range(40, 48):
            builder.add_plane(2, 3, 255 << (z * 64 + 8))
        for area in (2, 3):
            builder.add_plane(area, 3, 1 << (47 * 64 + 16))
        polygon = builder.build()
        self.assertTrue(polygon.has_map_square_area(1))
        self.assertFalse(polygon.has_coord_area(1))
        self.assertTrue(polygon.has_zone_area(2))
        self.assertTrue(polygon.contains_area(2, LocalMapSquareZone.from_coords(1, 5, 3)))
        self.assertTrue(polygon.contains_area(2, MapSquareGrid.from_coords(16, 47, 3)))
        definition = MapAreaDefinition.from_polygon(polygon, {1: {2}, 2: {3}}, {1: {3}})
        index = AreaIndex()
        square = MapSquareKey.from_coords(12, 17)
        MapAreaDefinitions.put_areas(index, square, definition)
        self.assertEqual(index.get_parents(2), {1})
        self.assertIsNone(index.get_parents(3))
        self.assertEqual(index.get_excludes(1), {3})
        for x, z, level, expected in ((8, 40, 3, [2, 1]), (15, 47, 3, [2, 1]),
                                     (16, 47, 3, [2, 3, 1]), (8, 40, 2, [1]), (7, 40, 3, [1])):
            dest = []
            index.put_areas(square.to_coords(level).translate(x, z), dest)
            self.assertEqual(dest, expected)
