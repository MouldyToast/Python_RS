from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class MapSquareGrid:
    packed: int

    LENGTH = 64
    X_BIT_COUNT = Z_BIT_COUNT = 6
    LEVEL_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = LENGTH - 1
    LEVEL_BIT_MASK = (1 << LEVEL_BIT_COUNT) - 1
    ZERO: ClassVar["MapSquareGrid"]
    NULL: ClassVar["MapSquareGrid"]

    @classmethod
    def from_coords(cls, x: int, z: int, level: int = 0):
        if not (0 <= x < cls.LENGTH and 0 <= z < cls.LENGTH and 0 <= level <= cls.LEVEL_BIT_MASK):
            raise ValueError(f"Invalid map square local coordinates ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_absolute(cls, x: int, z: int, level: int):
        return cls.from_coords(x & cls.X_BIT_MASK, z & cls.Z_BIT_MASK, level & cls.LEVEL_BIT_MASK)

    @classmethod
    def from_coord_grid(cls, coords):
        return cls.from_absolute(coords.x, coords.z, coords.level)

    @property
    def x(self):
        return (self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self):
        return self.packed & self.Z_BIT_MASK

    @property
    def level(self):
        return (self.packed >> self.LEVEL_BIT_OFFSET) & self.LEVEL_BIT_MASK

    def copy(self, *, x=None, z=None, level=None):
        return self.from_coords(self.x if x is None else x, self.z if z is None else z,
                                self.level if level is None else level)

    def translate(self, x_offset: int, z_offset: int, level_offset: int = 0):
        return self.from_coords(self.x + x_offset, self.z + z_offset, self.level + level_offset)

    def translate_x(self, offset):
        return self.translate(offset, 0)

    def translate_z(self, offset):
        return self.translate(0, offset)

    def translate_level(self, offset):
        return self.translate(0, 0, offset)

    def __add__(self, other):
        if not isinstance(other, MapSquareGrid):
            return NotImplemented
        return self.translate(other.x, other.z, other.level)

    def __sub__(self, other):
        if not isinstance(other, MapSquareGrid):
            return NotImplemented
        return self.translate(-other.x, -other.z, -other.level)

    def __iter__(self):
        yield self.x
        yield self.z
        yield self.level

    def __str__(self):
        return f"MapSquareGrid(x={self.x}, y={self.z}, level={self.level})"


MapSquareGrid.ZERO = MapSquareGrid(0)
MapSquareGrid.NULL = MapSquareGrid(-1)
