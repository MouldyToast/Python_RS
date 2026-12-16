"""Per-world player activity, with one bit per zone on each plane."""
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey


class ZonePlayerActivityBitSet:
    def __init__(self):
        self._levels = [[0] * (ZoneKey.X_BIT_MASK + 1) for _ in range(CoordGrid.LEVEL_COUNT)]

    def flag(self, zone: ZoneKey):
        self._levels[zone.level][zone.x] |= 1 << zone.z

    def unflag(self, zone: ZoneKey):
        self._levels[zone.level][zone.x] &= ~(1 << zone.z)

    def is_flagged(self, south_west: ZoneKey, north_east: ZoneKey, level: int) -> bool:
        if not 0 <= level < CoordGrid.LEVEL_COUNT:
            raise ValueError("Invalid activity plane")
        if south_west.z > north_east.z:
            return False
        rows = self._levels[level]
        mask = (1 << (north_east.z + 1)) - (1 << south_west.z)
        return any(rows[x] & mask for x in range(south_west.x, north_east.x + 1))

    def is_any_level_flagged(self, south_west: ZoneKey, north_east: ZoneKey) -> bool:
        return any(self.is_flagged(south_west, north_east, level)
                   for level in range(CoordGrid.LEVEL_COUNT))
