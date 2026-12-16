"""A tile's local position within an 8 by 8 zone."""
from dataclasses import dataclass
from typing import ClassVar

from engine.map.coord_grid import CoordGrid


@dataclass(frozen=True, slots=True)
class ZoneGrid:
    packed: int

    LENGTH = 8
    X_BIT_COUNT = Z_BIT_COUNT = 3
    LEVEL_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = LENGTH - 1
    LEVEL_BIT_MASK = (1 << LEVEL_BIT_COUNT) - 1
    ZERO: ClassVar["ZoneGrid"]

    @classmethod
    def from_local(cls, x: int, z: int, level: int = 0) -> "ZoneGrid":
        if not (0 <= x < cls.LENGTH and 0 <= z < cls.LENGTH and 0 <= level <= cls.LEVEL_BIT_MASK):
            raise ValueError(f"Invalid local zone coordinates ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_absolute(cls, x: int, z: int, level: int) -> "ZoneGrid":
        return cls.from_local(x & cls.X_BIT_MASK, z & cls.Z_BIT_MASK, level & cls.LEVEL_BIT_MASK)

    @classmethod
    def from_coords(cls, coords: CoordGrid) -> "ZoneGrid":
        return cls.from_absolute(coords.x, coords.z, coords.level)

    @property
    def x(self) -> int:
        return (self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self) -> int:
        return self.packed & self.Z_BIT_MASK

    @property
    def level(self) -> int:
        return (self.packed >> self.LEVEL_BIT_OFFSET) & self.LEVEL_BIT_MASK

    def translate(self, x_offset: int, z_offset: int, level_offset: int = 0) -> "ZoneGrid":
        return self.from_local(self.x + x_offset, self.z + z_offset, self.level + level_offset)

    def translate_x(self, offset: int) -> "ZoneGrid":
        return self.translate(offset, 0)

    def translate_z(self, offset: int) -> "ZoneGrid":
        return self.translate(0, offset)

    def translate_level(self, offset: int) -> "ZoneGrid":
        return self.translate(0, 0, offset)

    def __add__(self, other):
        if not isinstance(other, ZoneGrid):
            return NotImplemented
        return self.translate(other.x, other.z, other.level)

    def __sub__(self, other):
        if not isinstance(other, ZoneGrid):
            return NotImplemented
        return self.translate(-other.x, -other.z, -other.level)

    def __iter__(self):
        return iter((self.x, self.z, self.level))


ZoneGrid.ZERO = ZoneGrid(0)
