"""Packed world zone coordinates, including the plane."""
from dataclasses import dataclass
from typing import ClassVar

from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid


@dataclass(frozen=True, slots=True)
class ZoneKey:
    packed: int

    X_BIT_COUNT = Z_BIT_COUNT = 11
    LEVEL_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = (1 << Z_BIT_COUNT) - 1
    LEVEL_BIT_MASK = (1 << LEVEL_BIT_COUNT) - 1
    NULL: ClassVar["ZoneKey"]

    @classmethod
    def from_zone(cls, x: int, z: int, level: int) -> "ZoneKey":
        if not (0 <= x <= cls.X_BIT_MASK and 0 <= z <= cls.Z_BIT_MASK and 0 <= level <= cls.LEVEL_BIT_MASK):
            raise ValueError(f"Invalid zone coordinates ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_absolute(cls, x: int, z: int, level: int) -> "ZoneKey":
        # Kotlin integer division truncates towards zero at the map edge.
        return cls.from_zone(int(x / ZoneGrid.LENGTH), int(z / ZoneGrid.LENGTH), level)

    @classmethod
    def from_coords(cls, coords: CoordGrid) -> "ZoneKey":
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

    def translate(self, x_offset: int, z_offset: int, level_offset: int = 0) -> "ZoneKey":
        return self.from_zone(self.x + x_offset, self.z + z_offset, self.level + level_offset)

    def translate_x(self, offset: int) -> "ZoneKey":
        return self.translate(offset, 0)

    def translate_z(self, offset: int) -> "ZoneKey":
        return self.translate(0, offset)

    def translate_level(self, offset: int) -> "ZoneKey":
        return self.translate(0, 0, offset)

    def to_coords(self) -> CoordGrid:
        return CoordGrid.from_coords(self.x * ZoneGrid.LENGTH, self.z * ZoneGrid.LENGTH, self.level)

    def __iter__(self):
        return iter((self.x, self.z, self.level))


ZoneKey.NULL = ZoneKey(-1)
