"""Zone position within a map square, distinct from a tile within a zone."""
from dataclasses import dataclass

from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


@dataclass(frozen=True, slots=True)
class LocalMapSquareZone:
    packed: int

    LENGTH = 8
    X_BIT_COUNT = Z_BIT_COUNT = 3
    LEVEL_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = LENGTH - 1
    LEVEL_BIT_MASK = (1 << LEVEL_BIT_COUNT) - 1

    @classmethod
    def from_coords(cls, x: int, z: int, level: int) -> "LocalMapSquareZone":
        if not (0 <= x < cls.LENGTH and 0 <= z < cls.LENGTH and 0 <= level <= cls.LEVEL_BIT_MASK):
            raise ValueError(f"Invalid local map square zone ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_zone(cls, zone: ZoneKey) -> "LocalMapSquareZone":
        return cls.from_coords(zone.x & cls.X_BIT_MASK, zone.z & cls.Z_BIT_MASK, zone.level)

    @property
    def x(self) -> int:
        return (self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self) -> int:
        return self.packed & self.Z_BIT_MASK

    @property
    def level(self) -> int:
        return (self.packed >> self.LEVEL_BIT_OFFSET) & self.LEVEL_BIT_MASK

    def to_coords(self, base_x: int, base_z: int, level: int | None = None) -> CoordGrid:
        return CoordGrid.from_coords(base_x + self.x * ZoneGrid.LENGTH, base_z + self.z * ZoneGrid.LENGTH,
                                     self.level if level is None else level)
