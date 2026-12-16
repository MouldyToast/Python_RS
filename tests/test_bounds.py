import unittest

from engine.game.region.util.region_rotations import RegionRotations
from engine.map.coord_grid import CoordGrid
from engine.map.util.bounds import Bounds
from engine.map.util.translation import Translation
from engine.map.zone.zone_grid import ZoneGrid


class BoundsTest(unittest.TestCase):
    def test_packed_dimensions_and_limits(self):
        full = Bounds.from_coords(16383, 16383, 3, 65535, 65535)
        self.assertEqual(full.packed, (1 << 62) - 1)
        self.assertEqual(Bounds.from_coord_grid(CoordGrid.NULL, 65535), full)
        rect = Bounds.from_coords(123, 456, 2, 7, 8)
        self.assertEqual(rect.packed, 456 | 123 << 14 | 2 << 28 | 7 << 30 | 8 << 46)
        self.assertEqual(tuple(rect.coords), (123, 456, 2))
        self.assertEqual((rect.width, rect.length), (7, 8))
        for axis, limit in enumerate((16384, 16384, 4, 65536, 65536)):
            for invalid in (-1, limit):
                args = [0] * 5
                args[axis] = invalid
                with self.assertRaises(ValueError):
                    Bounds.from_coords(*args)

    def test_overlap_separation_and_levels(self):
        a = Bounds.from_coords(3200, 3200, 0, 2, 3)
        b = Bounds.from_coords(3205, 3207, 0, 3, 1)
        self.assertEqual((a.fine_centre_x, a.fine_centre_z), (3201, 3201.5))
        self.assertEqual(a.distance_to(b), 5)
        self.assertEqual(Bounds.min_distance_between(b, a), 4)
        self.assertTrue(b.is_within_distance(a, 5))
        self.assertFalse(a.is_within_distance(b, 4))
        self.assertFalse(a.is_within_distance(a, -1))
        self.assertEqual(a.distance_to(Bounds.from_coords(3201, 3202, 0, 3)), 0)
        self.assertEqual(a.distance_to(Bounds.from_coords(3202, 3203, 0, 1)), 1)
        other = Bounds.from_coord_grid(a.coords.translate_level(1))
        with self.assertRaises(ValueError):
            a.distance_to(other)
        with self.assertRaises(ValueError):
            a.is_within_distance(other, 0)
        self.assertTrue(Bounds.are_within_distance(a, other, 0))

    def test_iteration_and_coercion(self):
        base = CoordGrid.from_coords(42, 76, 2)
        rect = Bounds.from_coord_grid(base, 2, 3)
        tiles = [base.translate(x, z) for z in range(3) for x in range(2)]
        self.assertEqual(list(rect.as_sequence()), tiles)
        self.assertCountEqual(rect.shuffled(), tiles)
        self.assertIn(tiles[-1], rect)
        self.assertNotIn(base.translate_x(2), rect)
        self.assertEqual(base.translate(-3, 9).coerce_in(rect), tiles[4])
        with self.assertRaises(ValueError):
            base.translate_level(-1).coerce_in(rect)
        zero = Bounds.from_coord_grid(base, 0, 2)
        self.assertEqual(list(zero), [base, base.translate_z(1)])
        self.assertEqual(list(Bounds.from_coord_grid(base, 2, 0)), [])
        with self.assertRaises(ValueError):
            base.coerce_in(zero)

    def test_signed_translation_and_coord_arithmetic(self):
        self.assertEqual(Translation.from_coords(-1, -1, -1).packed, (1 << 31) - 1)
        for xyz in ((-8192, 8191, -4), (8191, -8192, 3), (0, 0, 0)):
            self.assertEqual(tuple(Translation.from_coords(*xyz)), xyz)
        for xyz in ((-8193, 0), (0, 8192), (0, 0, -5), (0, 0, 4)):
            with self.assertRaises(ValueError):
                Translation.from_coords(*xyz)
        a = CoordGrid.from_coords(4, 8, 1)
        b = a.copy(x=1, level=2)
        delta = Translation.between(a, b)
        self.assertEqual(tuple(delta), (3, 0, -1))
        self.assertEqual(b.translate(delta), a)
        self.assertEqual(a - delta, b)
        self.assertEqual((a + b) - b, a)
        self.assertEqual(a.chebyshev_distance(b), 3)
        self.assertEqual(delta + delta - delta, delta)
        self.assertEqual(delta * delta, delta.absolute().copy(x=9))
        with self.assertRaises(ValueError):
            b - a

    def test_negative_region_offset_at_zone_edge(self):
        delta = RegionRotations.translate_loc(1, ZoneGrid.from_local(7, 1), 3, 2)
        self.assertEqual(delta, Translation.from_coords(1, -2))
