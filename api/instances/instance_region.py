"""Instance coordinates and handles for copied maps."""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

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


def rotate_zone_local(x, z, rot, width=1, length=1):
    """Rotate a zone-local coord (0-7) by the zone rotation.

    Exact port of rsmod RegionRotations.rotate() with an 8x8 grid.
    (width, length) must already be ADJUSTED for the loc's own angle
    (swap when angle & 1) — pass 1x1 for plain tiles.
    Returns the rotated SW-corner local coord; it can go negative for
    multi-tile locs whose footprint crosses the zone edge under
    rotation (rsmod remaps those — we let them land in the neighbour
    zone of the same area and clean up by rect on free()).
    """
    if rot == 1:
        return z, 7 - x - (width - 1)
    if rot == 2:
        return 7 - x - (width - 1), 7 - z - (length - 1)
    if rot == 3:
        return 7 - z - (length - 1), x
    return x, z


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
    width_tiles: int                # copied extent (multiple of 64)
    length_tiles: int
    region_ids: list = field(default_factory=list)
    # dest zone keys registered in the manager's zone-copy map
    zone_keys: list = field(default_factory=list)
    # True for add_zoned() regions: unregister() clears collision for the
    # whole rect x 4 levels and the loc indexes carry non-zero levels.
    zoned: bool = False

    registry: "RegionRegistry | None" = field(default=None, repr=False, compare=False)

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
