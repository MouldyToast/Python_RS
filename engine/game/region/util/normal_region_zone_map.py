"""Translate normal tiles to their registered copy, including repeated flagged zones."""
from engine.game.region.util.region_rotations import RegionRotations
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_flag import RegionZoneFlag
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


class NormalRegionZoneMap:
    ZONE_BITS = 24
    ZONE_MASK = (1 << ZONE_BITS) - 1

    def __init__(self):
        self.backing: dict[int, int] = {}

    def __setitem__(self, copy: RegionZoneCopy, zone: ZoneKey):
        if not 0 <= zone.packed <= self.ZONE_MASK or copy == RegionZoneCopy.NULL:
            raise ValueError("Invalid region zone")
        key = copy.normal_zone().packed | (copy.unique_flag << self.ZONE_BITS)
        self.backing[key] = zone.packed | (copy.rotation << self.ZONE_BITS)

    def __getitem__(self, request: tuple[CoordGrid, RegionZoneFlag | None]) -> CoordGrid:
        coords, flag = request
        mask = flag.bitmask if flag is not None else 0
        if mask > RegionZoneCopy.UNIQUE_FLAG_BIT_MASK:
            raise ValueError("Flag exceeds three bits")
        key = ZoneKey.from_coords(coords).packed | (mask << self.ZONE_BITS)
        packed = self.backing.get(key)
        if packed is None:
            return CoordGrid.NULL
        base = ZoneKey(packed & self.ZONE_MASK).to_coords()
        delta = RegionRotations.translate_coords(packed >> self.ZONE_BITS, ZoneGrid.from_coords(coords))
        return base.translate(*delta)

    class ReadOnly:
        def __init__(self, zones: "NormalRegionZoneMap"):
            self._zones = zones

        def __getitem__(self, key) -> CoordGrid:
            if isinstance(key, CoordGrid):
                coords, flag = key, None
            elif len(key) == 2:
                coords, flag = key
            else:
                level, mx, mz, lx, lz, *flags = key
                coords = CoordGrid.from_map_square(level, mx, mz, lx, lz)
                flag, = flags or [None]
            result = self._zones[coords, flag]
            if result == CoordGrid.NULL:
                raise KeyError(f"No copy of {coords} with flag {flag}")
            return result
