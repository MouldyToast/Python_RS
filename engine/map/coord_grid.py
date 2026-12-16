"""Packed tile coordinates used by game services."""
from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class CoordGrid:
    packed: int

    X_BIT_COUNT = Z_BIT_COUNT = 14
    LEVEL_BIT_COUNT = 2
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    MAP_WIDTH = 1 << X_BIT_COUNT
    MAP_LENGTH = 1 << Z_BIT_COUNT
    LEVEL_COUNT = 1 << LEVEL_BIT_COUNT
    ZERO: ClassVar["CoordGrid"]
    NULL: ClassVar["CoordGrid"]

    @classmethod
    def from_coords(cls, x: int, z: int, level: int = 0) -> "CoordGrid":
        if not (0 <= x < cls.MAP_WIDTH and 0 <= z < cls.MAP_LENGTH and 0 <= level < cls.LEVEL_COUNT):
            raise ValueError(f"Invalid tile coordinates ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @property
    def x(self) -> int:
        return (self.packed >> self.X_BIT_OFFSET) & (self.MAP_WIDTH - 1)

    @property
    def z(self) -> int:
        return self.packed & (self.MAP_LENGTH - 1)

    @property
    def level(self) -> int:
        return (self.packed >> self.LEVEL_BIT_OFFSET) & (self.LEVEL_COUNT - 1)

    def translate(self, x_offset: int, z_offset: int, level_offset: int = 0) -> "CoordGrid":
        return CoordGrid.from_coords(self.x + x_offset, self.z + z_offset, self.level + level_offset)


CoordGrid.ZERO = CoordGrid(0)
CoordGrid.NULL = CoordGrid(-1)
