from dataclasses import dataclass, field
from typing import NamedTuple

from engine.game.region.util.normal_region_zone_map import NormalRegionZoneMap
from engine.game.region.util.remapped_region_loc_map import RemappedRegionLocMap
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


class MapEdge(NamedTuple):
    """An exclusive boundary of 16384 cannot be packed as a playable tile."""
    x: int
    z: int


@dataclass(slots=True, eq=False)
class Region:
    south_west: CoordGrid
    north_east: CoordGrid | MapEdge
    uid: int
    slot: int
    _normal_zones: NormalRegionZoneMap = field(default_factory=NormalRegionZoneMap, init=False, repr=False)
    _remapped_locs: RemappedRegionLocMap | None = field(default=None, init=False, repr=False)
    _copied_columns: set[tuple[int, int]] = field(default_factory=set, init=False, repr=False)

    INVALID_SLOT = -1

    @property
    def base_x(self) -> int:
        return self.south_west.x

    @property
    def base_z(self) -> int:
        return self.south_west.z

    @property
    def normal(self) -> NormalRegionZoneMap.ReadOnly:
        return NormalRegionZoneMap.ReadOnly(self._normal_zones)

    @property
    def zone_length(self) -> int:
        return (self.north_east.x - self.south_west.x) // ZoneGrid.LENGTH

    @property
    def south_west_zone(self) -> ZoneKey:
        return ZoneKey.from_coords(self.south_west)

    @property
    def north_east_zone(self) -> ZoneKey:
        return ZoneKey.from_absolute(min(self.north_east.x, CoordGrid.MAP_WIDTH - 1),
                                     min(self.north_east.z, CoordGrid.MAP_LENGTH - 1), 0)

    def to_zone_list(self, level: int | None = None) -> list[ZoneKey]:
        base = self.south_west_zone
        axis = range(self.zone_length)
        return [base.translate(x, z, plane)
                for plane in range(CoordGrid.LEVEL_COUNT) if level is None or level == plane
                for x in axis for z in axis]

    def register_zone(self, normal_zone: RegionZoneCopy, region_zone: ZoneKey):
        self._normal_zones[normal_zone] = region_zone
        self._copied_columns.add((region_zone.x, region_zone.z))

    def remap_loc_coords(self, region_coords: CoordGrid, normal_coords: CoordGrid):
        if self._remapped_locs is None:
            self._remapped_locs = RemappedRegionLocMap()
        self._remapped_locs[region_coords] = normal_coords

    def remapped_loc_coords(self, region_coords: CoordGrid) -> CoordGrid | None:
        if self._remapped_locs is None:
            return None
        coords = self._remapped_locs[region_coords]
        return coords if coords != CoordGrid.NULL else None

    def clear_normal_zones(self):
        self._normal_zones.backing.clear()
        self._copied_columns.clear()

    def clear_zones(self):
        self.clear_normal_zones()
        self._remapped_locs = None

    def contains(self, x: int, z: int) -> bool:
        """Gameplay uses the copied footprint, including multi-zone decks."""
        return (x >> 3, z >> 3) in self._copied_columns

    def encloses(self, x: int, z: int) -> bool:
        return (self.south_west.x <= x < self.north_east.x and
                self.south_west.z <= z < self.north_east.z)
