"""Packed tile coordinates used by game services."""
from dataclasses import dataclass
from typing import ClassVar, TYPE_CHECKING

from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.util.translation import Translation

if TYPE_CHECKING:
    from engine.map.util.bounds import Bounds


@dataclass(frozen=True, slots=True)
class CoordGrid:
    packed: int

    X_BIT_COUNT = Z_BIT_COUNT = 14
    LEVEL_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    MAP_WIDTH = 1 << X_BIT_COUNT
    MAP_LENGTH = 1 << Z_BIT_COUNT
    LEVEL_COUNT = 1 << LEVEL_BIT_COUNT
    X_BIT_MASK = MAP_WIDTH - 1
    Z_BIT_MASK = MAP_LENGTH - 1
    LEVEL_BIT_MASK = LEVEL_COUNT - 1
    ZERO: ClassVar["CoordGrid"]
    NULL: ClassVar["CoordGrid"]

    @classmethod
    def from_coords(cls, x: int, z: int, level: int = 0) -> "CoordGrid":
        if not (0 <= x < cls.MAP_WIDTH and 0 <= z < cls.MAP_LENGTH and 0 <= level < cls.LEVEL_COUNT):
            raise ValueError(f"Invalid tile coordinates ({x}, {z}, {level})")
        return cls((level << cls.LEVEL_BIT_OFFSET) | (x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_map_square(cls, level: int, mx: int, mz: int, lx: int, lz: int) -> "CoordGrid":
        key = MapSquareKey.from_coords(mx, mz)
        grid = MapSquareGrid.from_coords(lx, lz)
        return cls.from_coords(key.x * grid.LENGTH + grid.x, key.z * grid.LENGTH + grid.z, level)

    @property
    def mx(self) -> int:
        return self.x // MapSquareGrid.LENGTH

    @property
    def mz(self) -> int:
        return self.z // MapSquareGrid.LENGTH

    @property
    def lx(self) -> int:
        return self.x % MapSquareGrid.LENGTH

    @property
    def lz(self) -> int:
        return self.z % MapSquareGrid.LENGTH

    @property
    def x(self) -> int:
        return (self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self) -> int:
        return self.packed & self.Z_BIT_MASK

    @property
    def level(self) -> int:
        return (self.packed >> self.LEVEL_BIT_OFFSET) & self.LEVEL_BIT_MASK

    def __str__(self):
        return f"CoordGrid({self.level}_{self.mx}_{self.mz}_{self.lx}_{self.lz})"

    def to_conventional_string(self):
        return f"CoordGrid(x={self.x}, z={self.z}, level={self.level})"

    def copy(self, x=None, z=None, level=None) -> "CoordGrid":
        return CoordGrid.from_coords(self.x if x is None else x, self.z if z is None else z,
                                     self.level if level is None else level)

    def translate(self, x_offset: int | Translation, z_offset: int | None = None,
                  level_offset: int = 0) -> "CoordGrid":
        if isinstance(x_offset, Translation):
            if z_offset is not None or level_offset:
                raise TypeError("Translation already supplies all three offsets")
            return self + x_offset
        if z_offset is None:
            raise TypeError("Missing z offset")
        return CoordGrid.from_coords(self.x + x_offset, self.z + z_offset, self.level + level_offset)

    def translate_x(self, offset: int) -> "CoordGrid":
        return self.translate(offset, 0)

    def translate_z(self, offset: int) -> "CoordGrid":
        return self.translate(0, offset)

    def translate_level(self, offset: int) -> "CoordGrid":
        return self.translate(0, 0, offset)

    def coerce_in(self, bounds: "Bounds") -> "CoordGrid":
        if self.level != bounds.level:
            raise ValueError("Coord and bounds must be on same level")
        if not bounds.width or not bounds.length:
            raise ValueError("Cannot coerce into an empty range")
        return CoordGrid.from_coords(
            min(max(self.x, bounds.x), bounds.x + bounds.width - 1),
            min(max(self.z, bounds.z), bounds.z + bounds.length - 1),
            self.level,
        )

    def chebyshev_distance(self, other: "CoordGrid") -> int:
        return max(abs(self.x - other.x), abs(self.z - other.z))

    def __add__(self, other: "CoordGrid | Translation") -> "CoordGrid":
        return self.translate(other.x, other.z, other.level)

    def __sub__(self, other: "CoordGrid | Translation") -> "CoordGrid":
        return self.translate(-other.x, -other.z, -other.level)

    def __iter__(self):
        return iter((self.x, self.z, self.level))


CoordGrid.ZERO = CoordGrid(0)
CoordGrid.NULL = CoordGrid(-1)
