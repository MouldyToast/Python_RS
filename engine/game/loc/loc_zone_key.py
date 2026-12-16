"""Local scenery slot. The level belongs to the enclosing ZoneKey."""
from dataclasses import dataclass

from engine.map.zone.zone_grid import ZoneGrid


@dataclass(frozen=True, slots=True)
class LocZoneKey:
    packed: int

    X_BIT_COUNT = Z_BIT_COUNT = 3
    LAYER_BIT_COUNT = 2
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    LAYER_BIT_OFFSET = X_BIT_OFFSET + X_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = (1 << X_BIT_COUNT) - 1
    LAYER_BIT_MASK = (1 << LAYER_BIT_COUNT) - 1

    @classmethod
    def from_local(cls, x: int, z: int, layer: int) -> "LocZoneKey":
        if not (0 <= x <= cls.X_BIT_MASK and 0 <= z <= cls.Z_BIT_MASK
                and 0 <= layer <= cls.LAYER_BIT_MASK):
            raise ValueError(f"Invalid loc slot ({x}, {z}, {layer})")
        packed = z | (x << cls.X_BIT_OFFSET) | (layer << cls.LAYER_BIT_OFFSET)
        return cls(packed if packed < 128 else packed - 256)

    @classmethod
    def from_grid(cls, grid: ZoneGrid, layer: int) -> "LocZoneKey":
        return cls.from_local(grid.x, grid.z, layer)

    @property
    def x(self) -> int:
        return (self.packed >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self) -> int:
        return self.packed & self.Z_BIT_MASK

    @property
    def layer(self) -> int:
        return (self.packed >> self.LAYER_BIT_OFFSET) & self.LAYER_BIT_MASK

    def __iter__(self):
        return iter((self.x, self.z, self.layer))
