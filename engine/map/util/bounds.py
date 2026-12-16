"""Packed rectangular tile footprints."""
import random
from collections.abc import Iterator
from dataclasses import dataclass

from engine.map.coord_grid import CoordGrid


@dataclass(frozen=True, slots=True)
class Bounds:
    packed: int

    WIDTH_BIT_OFFSET = CoordGrid.LEVEL_BIT_OFFSET + CoordGrid.LEVEL_BIT_COUNT
    LENGTH_BIT_OFFSET = WIDTH_BIT_OFFSET + 16
    SIZE_MASK = (1 << 16) - 1
    COORD_MASK = (1 << WIDTH_BIT_OFFSET) - 1

    @classmethod
    def from_coords(cls, x: int, z: int, level: int, width: int, length: int | None = None) -> "Bounds":
        return cls.from_coord_grid(CoordGrid.from_coords(x, z, level), width, length)

    @classmethod
    def from_coord_grid(cls, coords: CoordGrid, width: int = 1, length: int | None = None) -> "Bounds":
        if length is None:
            length = width
        if not (0 <= width <= cls.SIZE_MASK and 0 <= length <= cls.SIZE_MASK):
            raise ValueError(f"Invalid bounds dimensions ({width}, {length})")
        return cls((coords.packed & cls.COORD_MASK) | (width << cls.WIDTH_BIT_OFFSET)
                   | (length << cls.LENGTH_BIT_OFFSET))

    @property
    def coords(self) -> CoordGrid:
        return CoordGrid(self.packed & self.COORD_MASK)

    @property
    def x(self) -> int:
        return (self.packed >> CoordGrid.X_BIT_OFFSET) & CoordGrid.X_BIT_MASK

    @property
    def z(self) -> int:
        return self.packed & CoordGrid.Z_BIT_MASK

    @property
    def level(self) -> int:
        return (self.packed >> CoordGrid.LEVEL_BIT_OFFSET) & CoordGrid.LEVEL_BIT_MASK

    @property
    def width(self) -> int:
        return (self.packed >> self.WIDTH_BIT_OFFSET) & self.SIZE_MASK

    @property
    def length(self) -> int:
        return (self.packed >> self.LENGTH_BIT_OFFSET) & self.SIZE_MASK

    @property
    def fine_centre_x(self) -> float:
        return self.x + self.width / 2

    @property
    def fine_centre_z(self) -> float:
        return self.z + self.length / 2

    def distance_to(self, other: "Bounds") -> int:
        if self.level != other.level:
            raise ValueError("Bounds must be on same level")
        return self.max_distance_between(self, other)

    def is_within_distance(self, other: "Bounds", distance: int) -> bool:
        if self.level != other.level:
            raise ValueError("Bounds must be on same level")
        return self.are_within_distance(self, other, distance)

    @staticmethod
    def min_x(a, b):
        return a if a.x < b.x else b

    @staticmethod
    def min_z(a, b):
        return a if a.z < b.z else b

    @staticmethod
    def max_x(a, b):
        return a if a.x > b.x else b

    @staticmethod
    def max_z(a, b):
        return a if a.z > b.z else b

    @classmethod
    def x_distance_between(cls, a: "Bounds", b: "Bounds") -> int:
        west = cls.min_x(a, b)
        return max(0, cls.max_x(a, b).x - (west.x + west.width - 1))

    @classmethod
    def z_distance_between(cls, a: "Bounds", b: "Bounds") -> int:
        south = cls.min_z(a, b)
        return max(0, cls.max_z(a, b).z - (south.z + south.length - 1))

    @classmethod
    def min_distance_between(cls, a: "Bounds", b: "Bounds") -> int:
        return min(cls.x_distance_between(a, b), cls.z_distance_between(a, b))

    @classmethod
    def max_distance_between(cls, a: "Bounds", b: "Bounds") -> int:
        return max(cls.x_distance_between(a, b), cls.z_distance_between(a, b))

    @classmethod
    def are_within_distance(cls, a: "Bounds", b: "Bounds", distance: int) -> bool:
        return (distance >= 0 and cls.x_distance_between(a, b) <= distance
                and cls.z_distance_between(a, b) <= distance)

    def __iter__(self) -> Iterator[CoordGrid]:
        # BoundsIterator advances rows by z alone, including the first x for width zero.
        columns = range(self.x, self.x + max(1, self.width))
        for z in range(self.z, self.z + self.length):
            for x in columns:
                yield CoordGrid.from_coords(x, z, self.level)

    def as_sequence(self) -> Iterator[CoordGrid]:
        return iter(self)

    def shuffled(self) -> Iterator[CoordGrid]:
        tiles = list(self)
        random.shuffle(tiles)
        yield from tiles

    def __str__(self):
        return f"Bounds(base={self.coords}, width={self.width}, length={self.length})"
