from itertools import product
from unittest import TestCase

from engine.game.area.area_index import AreaIndex
from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.util.fast_pack import FastPack
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from server.app.modules.game_module import GameModule


class AreaIndexTests(TestCase):
    def test_fast_pack_matches_validated_keys_on_every_plane(self):
        edges = (0, 1, 7, 8, 63, 64, 127, 128, 3222, 16383)
        for x, z, level in product(edges, edges, range(4)):
            tile = CoordGrid.from_coords(x, z, level)
            self.assertEqual(FastPack.zone_key(tile), ZoneKey.from_coords(tile).packed)
            self.assertEqual(FastPack.map_square_key(tile), MapSquareKey.from_coord_grid(tile).id)

    def test_append_order_plane_scope_and_separate_worlds(self):
        first, second = Injector(), Injector()
        for world in first, second:
            GameModule.bind(world)
        index = first.get(AreaIndex)
        self.assertIs(index, first.get(AreaIndex))
        tile = CoordGrid.ZERO
        index.register_all(MapSquareKey(0), [0, 15])
        index.register_all(ZoneKey(0), [15])
        index.register_all(tile, iter([32766, 0]))
        for coord, expected in (
            (tile, [32766, 0, 15, 0, 15]),
            (tile.translate(7, 7), [15, 0, 15]),
            (tile.translate(8, 0), [0, 15]),
            (tile.translate(0, 0, 1), [0, 15]),
            (tile.translate(0, 64), []),
        ):
            result = [42]
            index.put_areas(coord, result)
            second.get(AreaIndex).put_areas(coord, result)
            self.assertEqual(result, [42, *expected])

    def test_rejection_leaves_all_three_key_spaces_unchanged(self):
        for key in (CoordGrid.ZERO, ZoneKey(0), MapSquareKey(0)):
            index = AreaIndex()
            for invalid in ([], [-1], [1, 32767], range(6)):
                with self.assertRaises(ValueError):
                    index.register_all(key, iter(invalid))
            index.register_all(key, [0])
            with self.assertRaisesRegex(ValueError, "already registered"):
                index.register_all(key, [5])
            result = []
            index.put_areas(CoordGrid.ZERO, result)
            self.assertEqual(result, [0])

    def test_pinned_fourth_slot_overlaps_overflow_flag_at_bit_46(self):
        for ids, expected in (
            ([3, 4, 5, 0], [3, 4, 5, 0]),
            ([3, 4, 5, 1], [3, 4, 5, 1, -1]),
            ([3, 4, 5, 0, 32766], [3, 4, 5, 2, 32766]),
            ([3, 4, 5, 32766, 0], [3, 4, 5, 32766, 0]),
        ):
            index = AreaIndex()
            for key in (CoordGrid.ZERO, ZoneKey(0), MapSquareKey(0)):
                index.register_all(key, ids)
            result = []
            index.put_areas(CoordGrid.ZERO, result)
            self.assertEqual(result, expected * 3)

    def test_reverse_parents_include_existing_destination_and_terminate_cycles(self):
        index = AreaIndex()
        index.register_all(CoordGrid.ZERO, [1, 2])
        index.register_includes(3, [1, 2])
        index.register_includes(4, [2, 2])
        index.register_includes(5, [3, 4])
        index.register_includes(2, [5])
        index.register_includes(6, [0])
        self.assertEqual(list(index.get_parents(2)), [3, 4])
        self.assertIsNone(index.get_includes(3))
        result = [0]
        index.put_areas_including_parents(CoordGrid.ZERO, result)
        self.assertEqual(result, [0, 1, 2, 3, 4, 5, 6])

    def test_exclusions_are_simultaneous_after_parent_expansion(self):
        index = AreaIndex()
        index.register_all(CoordGrid.ZERO, [1, 2, 1])
        index.register_includes(3, [1])
        index.register_includes(4, [3])
        index.register_excludes(1, {4})
        index.register_excludes(2, {4})
        index.register_excludes(2, {1})
        index.register_excludes(3, {2})
        self.assertEqual(index.get_excludes(2), {1})
        self.assertFalse(index.is_excluded_by(1, [1, 2]))
        result = []
        index.put_areas_including_parents(CoordGrid.ZERO, result)
        self.assertEqual(result, [4])
