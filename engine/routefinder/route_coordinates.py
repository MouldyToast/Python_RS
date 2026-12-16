# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/RouteCoordinates.kt
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True, slots=True)
class RouteCoordinates:
    packed: int

    @classmethod
    def from_coords(cls, x: int, z: int, level: int = 0) -> Self:
        return cls((z & 0x3FFF) | ((x & 0x3FFF) << 14) | ((level & 3) << 28))

    @property
    def x(self) -> int:
        return (self.packed >> 14) & 0x3FFF

    @property
    def z(self) -> int:
        return self.packed & 0x3FFF

    @property
    def level(self) -> int:
        return (self.packed >> 28) & 3

    def translate(self, x_offset: int, z_offset: int, level_offset: int = 0) -> Self:
        return self.from_coords(self.x + x_offset, self.z + z_offset, self.level + level_offset)

    def __iter__(self):
        yield self.x
        yield self.z
        yield self.level
