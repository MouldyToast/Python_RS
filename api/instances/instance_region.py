"""Instance coordinates and handles for copied maps."""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from engine.game.region.util.remapped_region_loc_map import RemappedRegionLocMap
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey

if TYPE_CHECKING:
    from api.registry.region.region_registry import RegionRegistry


# --- Working area constants (rsmod RegionRegistry) ---------------------
PADDING_TILES = 32
INSTANCE_AREA_MIN_X = 6400          # predicate boundary: x >= this ⇒ instance space
START_COORD_X = INSTANCE_AREA_MIN_X + PADDING_TILES   # 6432
START_COORD_Z = 0 + PADDING_TILES                     # 32

SLOT_TILES = 128                    # usable square per slot (2x2 mapsquares)
SLOT_PITCH = 256                    # slot origin spacing (128 gap between slots)
SLOTS_PER_ROW = 38                  # 6432 + 38*256 = 16160 < 16384 (14-bit coord)
MAX_ROWS = 63                       # 32 + 63*256 = 16160 < 16384

MAP_SQUARE_TILES = 64
ZONES_PER_SQUARE = 8                # 8 zones of 8 tiles per mapsquare axis


def region_msx(region_id):
    """Region ID → mapsquare X.  (rsmod InstanceCoords.regionMapSquareX)"""
    return (region_id >> 8) & 0xFF


def region_msz(region_id):
    """Region ID → mapsquare Z.  (rsmod InstanceCoords.regionMapSquareZ)"""
    return region_id & 0xFF


def region_id(msx, msz):
    return (msx << 8) | msz


def in_instance_area(x):
    """True if tile-x lies in the instance working area."""
    return x >= INSTANCE_AREA_MIN_X


@dataclass
class InstanceRegion:
    """A live copied region.  Handle returned by RegionRepository."""
    uid: int
    slot: int
    base_x: int                     # SW tile of the destination slot
    base_z: int
    src_base_x: int                 # SW tile of the copied source block
    src_base_z: int
    src_level: int
    width_tiles: int                # copied extent in whole zones
    length_tiles: int
    region_ids: list = field(default_factory=list)
    zone_keys: list[ZoneKey] = field(default_factory=list)
    _remapped_locs: RemappedRegionLocMap | None = field(default=None, init=False, repr=False)

    registry: "RegionRegistry | None" = field(default=None, repr=False, compare=False)

    def to_zone_list(self, level=None) -> list[ZoneKey]:
        levels = range(4) if level is None else (level,)
        return [ZoneKey.from_absolute(x, z, plane)
                for plane in levels
                for x in range(self.base_x, self.base_x + self.width_tiles, 8)
                for z in range(self.base_z, self.base_z + self.length_tiles, 8)]

    def remap_loc_coords(self, region_coords: CoordGrid, normal_coords: CoordGrid):
        if self._remapped_locs is None:
            self._remapped_locs = RemappedRegionLocMap()
        self._remapped_locs[region_coords] = normal_coords

    def remapped_loc_coords(self, region_coords: CoordGrid) -> CoordGrid | None:
        if self._remapped_locs is None:
            return None
        coords = self._remapped_locs[region_coords]
        return coords if coords != CoordGrid.NULL else None

    def clear_zones(self):
        self.zone_keys.clear()
        self._remapped_locs = None

    def release(self):
        """Release through the original world, including delayed boat cleanup."""
        if self.registry is not None:
            self.registry.unregister(self)

    def to_instance(self, x, z):
        """Translate a static-map coord inside the source block to its
        instance coord.  Level is always 0 at the destination."""
        return self.base_x + (x - self.src_base_x), self.base_z + (z - self.src_base_z)

    def to_source(self, x, z):
        """Translate an instance coord back to the original static-map
        coord.  Inverse of to_instance()."""
        return self.src_base_x + (x - self.base_x), self.src_base_z + (z - self.base_z)

    def contains(self, x, z):
        return (self.base_x <= x < self.base_x + self.width_tiles and
                self.base_z <= z < self.base_z + self.length_tiles)
