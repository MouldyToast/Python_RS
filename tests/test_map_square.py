from itertools import product
from unittest import TestCase

from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey


class MapSquareTests(TestCase):
    def test_openrune_grid_and_key_examples(self):
        coord = CoordGrid.from_coords(3220, 3205)
        local = MapSquareGrid.from_absolute(3220, 3205, 0)
        key = MapSquareKey.from_absolute(3220, 3205)
        self.assertEqual(tuple(local), (20, 5, 0))
        self.assertEqual(tuple(key), (50, 50))
        self.assertEqual(key.to_coords(2), CoordGrid.from_coords(3200, 3200, 2))
        self.assertEqual(str(coord), "CoordGrid(0_50_50_20_5)")
        self.assertEqual(coord.to_conventional_string(), "CoordGrid(x=3220, z=3205, level=0)")

    def test_coordinates_round_trip_across_square_and_level_boundaries(self):
        for x, z, level in product((0, 63, 64, 16383), (0, 63, 64, 16383), range(4)):
            coord = CoordGrid.from_coords(x, z, level)
            key = MapSquareKey.from_coord_grid(coord)
            grid = MapSquareGrid.from_coord_grid(coord)
            self.assertEqual(key.id, ((x >> 6) << 8) | (z >> 6))
            self.assertEqual(grid.packed, (level << 12) | ((x & 63) << 6) | (z & 63))
            self.assertEqual(tuple(key), (coord.mx, coord.mz))
            self.assertEqual(tuple(grid), (coord.lx, coord.lz, coord.level))
            self.assertEqual(CoordGrid.from_map_square(level, *key, grid.x, grid.z), coord)

    def test_local_overflow_cannot_move_a_spawn_to_another_square(self):
        for i, limit in enumerate((4, 256, 256, 64, 64)):
            for invalid in (-1, limit):
                parts = [1, 1, 1, 1, 1]
                parts[i] = invalid
                with self.assertRaises(ValueError):
                    CoordGrid.from_map_square(*parts)
        self.assertEqual(tuple(MapSquareGrid.from_absolute(-1, -1, -1)), (63, 63, 3))
        self.assertEqual(tuple(MapSquareKey.from_absolute(-1, -63)), (0, 0))
        with self.assertRaises(ValueError):
            MapSquareKey.from_absolute(-64, 0)

    def test_grid_arithmetic_preserves_checked_packing(self):
        grid = MapSquareGrid.from_coords(3, 2, 1)
        offset = MapSquareGrid.from_coords(1, 2, 1)
        self.assertEqual(grid + offset, grid.translate_x(1).translate_z(2).translate_level(1))
        self.assertEqual(grid - offset, grid.copy(x=2, z=0, level=0))
        self.assertEqual(grid - grid, MapSquareGrid.ZERO)
        with self.assertRaises(ValueError):
            MapSquareGrid.NULL.translate_z(1)
