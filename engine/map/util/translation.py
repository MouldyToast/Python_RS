"""Signed tile and plane offsets."""
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from engine.map.coord_grid import CoordGrid


def _signed(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


@dataclass(frozen=True, slots=True)
class Translation:
    packed: int

    ZERO: ClassVar["Translation"]
    X_BIT_COUNT = Z_BIT_COUNT = 14
    LEVEL_BIT_COUNT = 3
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LEVEL_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = (1 << X_BIT_COUNT) - 1
    Z_BIT_MASK = (1 << Z_BIT_COUNT) - 1
    LEVEL_BIT_MASK = (1 << LEVEL_BIT_COUNT) - 1

    @classmethod
    def from_coords(cls, x: int = 0, z: int = 0, level: int = 0) -> "Translation":
        if not (-8192 <= x <= 8191 and -8192 <= z <= 8191 and -4 <= level <= 3):
            raise ValueError(f"Invalid translation ({x}, {z}, {level})")
        return cls(((x & cls.X_BIT_MASK) << cls.X_BIT_OFFSET) | (z & cls.Z_BIT_MASK)
                   | ((level & cls.LEVEL_BIT_MASK) << cls.LEVEL_BIT_OFFSET))

    @classmethod
    def between(cls, source: "CoordGrid", target: "CoordGrid") -> "Translation":
        return cls.from_coords(source.x - target.x, source.z - target.z, source.level - target.level)

    @property
    def x(self) -> int:
        return _signed((self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK, self.X_BIT_COUNT)

    @property
    def z(self) -> int:
        return _signed(self.packed & self.Z_BIT_MASK, self.Z_BIT_COUNT)

    @property
    def level(self) -> int:
        return _signed((self.packed >> self.LEVEL_BIT_OFFSET) & self.LEVEL_BIT_MASK, self.LEVEL_BIT_COUNT)

    def copy(self, x=None, z=None, level=None) -> "Translation":
        return Translation.from_coords(self.x if x is None else x, self.z if z is None else z,
                                       self.level if level is None else level)

    def absolute(self) -> "Translation":
        return Translation.from_coords(abs(self.x), abs(self.z), abs(self.level))

    def __add__(self, other: "Translation") -> "Translation":
        return Translation.from_coords(self.x + other.x, self.z + other.z, self.level + other.level)

    def __sub__(self, other: "Translation") -> "Translation":
        return Translation.from_coords(self.x - other.x, self.z - other.z, self.level - other.level)

    def __mul__(self, other: "Translation") -> "Translation":
        return Translation.from_coords(self.x * other.x, self.z * other.z, self.level * other.level)

    def __iter__(self):
        return iter((self.x, self.z, self.level))

    def __str__(self):
        return f"Translation(x={self.x}, y={self.z}, level={self.level})"


Translation.ZERO = Translation(0)
