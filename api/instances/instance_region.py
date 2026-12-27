from engine.world import current_world
import logging
from contextlib import contextmanager
from dataclasses import dataclass, field

from engine.map.zone_loc_map import LocIndex, square_items, zone_items
from engine.routefinder.collision_flags import BLOCK_WALK, ROOF
from engine.routefinder.loc_collision import toggle_loc

logger = logging.getLogger("rsprox.instances.region")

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
    zone and track the shifted destination on the owning region).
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
    """A live copied region.  Handle returned by allocate()."""
    uid: int
    slot: int
    base_x: int                     # SW tile of the destination slot
    base_z: int
    src_base_x: int                 # SW tile of the copied source block
    src_base_z: int
    src_level: int                  # first requested plane for square copies
    width_tiles: int                # copied extent in tiles
    length_tiles: int
    region_ids: list = field(default_factory=list)
    # dest zone keys registered in the manager's zone-copy map
    zone_keys: list = field(default_factory=list)
    zoned: bool = False
    # A rotated footprint can move its anchor into the slot padding.
    shifted_keys: set = field(default_factory=set)
    distant_zones: set = field(default_factory=set)

    def to_instance(self, x, z):
        """Translate a static-map coord inside the source block to its
        instance coord."""
        return self.base_x + (x - self.src_base_x), self.base_z + (z - self.src_base_z)

    def contains(self, x, z):
        return (self.base_x <= x < self.base_x + self.width_tiles and
                self.base_z <= z < self.base_z + self.length_tiles)


class InstanceSpaceExhausted(RuntimeError):
    pass


class InstanceRegionManager:
    """Allocates instance slots, copies regions into them, and owns the
    world’s zone-copy map read by the REBUILD_REGION_V2 encoder."""

    def __init__(self, map_loader):
        self.loc_world = None
        self.ground_objs = None
        self._map_loader = map_loader
        self._collision = map_loader.collision
        # (dest_zx, dest_zz, dest_level) -> (src_zx, src_zz, src_level, rot)
        self._zone_copy = {}
        self._regions = {}          # uid -> InstanceRegion
        self._free_slots = []
        self._next_slot = 0
        self._next_uid = 0

    # ------------------------------------------------------------------
    # Zone provider — passed straight to encode_rebuild_region_v2
    # ------------------------------------------------------------------
    def zone_copy_at(self, zone_x, zone_z, level):
        """(src_zx, src_zz, src_level, rotation) or None."""
        return self._zone_copy.get((zone_x, zone_z, level))

    @property
    def region_count(self):
        return len(self._regions)

    @property
    def has_free_slot(self):
        return bool(self._free_slots) or self._next_slot < SLOTS_PER_ROW * MAX_ROWS

    def is_active(self, region):
        return self._regions.get(region.uid) is region

    @contextmanager
    def _reserve_region(self, width_tiles, length_tiles, *, src_base_x=0, src_base_z=0,
                        src_level=0, region_ids=None):
        slot = self._take_slot()
        region = InstanceRegion(
            uid=self._next_uid, slot=slot,
            base_x=START_COORD_X + (slot % SLOTS_PER_ROW) * SLOT_PITCH,
            base_z=START_COORD_Z + (slot // SLOTS_PER_ROW) * SLOT_PITCH,
            src_base_x=src_base_x, src_base_z=src_base_z, src_level=src_level,
            width_tiles=width_tiles, length_tiles=length_tiles,
            region_ids=region_ids or [], zoned=region_ids is None,
        )
        self._next_uid += 1
        try:
            yield region
        except BaseException:
            self._release(region)
            raise
        self._regions[region.uid] = region

    def allocate(self, region_ids, src_level=0, src_levels=None):
        """Copy the given cache regions into a fresh instance slot.

        region_ids: list of ((msx << 8) | msz) mapsquare IDs.  Their
        bounding box must fit in one 128x128 slot (2x2 mapsquares).
        src_levels: list of source levels to copy (e.g. [0, 1] for
        rooms with a decoration layer).  Falls back to [src_level]
        for backwards compatibility.

        Returns an InstanceRegion handle.
        """
        if src_levels is None:
            src_levels = [src_level]
        if not src_levels:
            raise ValueError("src_levels must not be empty")
        if not region_ids:
            raise ValueError("region_ids must not be empty")

        min_msx = min(region_msx(r) for r in region_ids)
        min_msz = min(region_msz(r) for r in region_ids)
        max_msx = max(region_msx(r) for r in region_ids)
        max_msz = max(region_msz(r) for r in region_ids)
        width_tiles = (max_msx - min_msx + 1) * MAP_SQUARE_TILES
        length_tiles = (max_msz - min_msz + 1) * MAP_SQUARE_TILES
        if width_tiles > SLOT_TILES or length_tiles > SLOT_TILES:
            raise ValueError(
                f"Region block {width_tiles}x{length_tiles} exceeds slot "
                f"size {SLOT_TILES}x{SLOT_TILES}"
            )

        with self._reserve_region(
            width_tiles, length_tiles,
            src_base_x=min_msx * MAP_SQUARE_TILES,
            src_base_z=min_msz * MAP_SQUARE_TILES,
            src_level=src_levels[0], region_ids=list(region_ids),
        ) as region:
            for rid in region.region_ids:
                msx, msz = region_msx(rid), region_msz(rid)
                if not self._map_loader.world_ready:  # standalone partial-cache tools
                    self._map_loader.load_square(msx, msz)
                dest_x = region.base_x + (msx - min_msx) * MAP_SQUARE_TILES
                dest_z = region.base_z + (msz - min_msz) * MAP_SQUARE_TILES
                self._copy_square(msx, msz, src_levels, dest_x, dest_z, region)
        return region

    def allocate_zoned(self, placements, width_zones, length_zones):
        """Copy (dest_dx, dest_dz, level, src_zx, src_zz, src_level, rotation) zones."""
        placements = list(placements)
        if not placements:
            raise ValueError("placements must not be empty")
        if any(not (0 <= x < width_zones and 0 <= z < length_zones and 0 <= level < 4)
               for x, z, level, *_ in placements):
            raise ValueError("Placement outside the instance")
        if (width_zones << 3) > SLOT_TILES or (length_zones << 3) > SLOT_TILES:
            raise ValueError(
                f"Zoned area {width_zones}x{length_zones} zones exceeds "
                f"slot size {SLOT_TILES >> 3}x{SLOT_TILES >> 3} zones"
            )

        with self._reserve_region(width_zones << 3, length_zones << 3) as region:
            self._copy_zones(region, placements)
        return region

    def _copy_zones(self, region, placements):
        loader = self._map_loader
        # A house or boat can reuse the same template on many floors.
        sources = dict.fromkeys((zx, zz, level) for _, _, _, zx, zz, level, _ in placements)
        if not loader.world_ready:  # standalone partial-cache tools
            for mx, mz in dict.fromkeys((zx >> 3, zz >> 3) for zx, zz, _ in sources):
                loader.load_square(mx, mz)
        src_locs = {key: tuple(zone_items(loader.loc_angles, *key)) for key in sources}

        for ddx, ddz, dlvl, szx, szz, slvl, rot in placements:
            self._compose_zone(
                szx, szz, slvl,
                (region.base_x >> 3) + ddx, (region.base_z >> 3) + ddz, dlvl,
                rot & 3, region,
                src_locs[szx, szz, slvl],
            )

    def release_debug_copy(self, player):
        """Release only the explicit ::inst handle, even if the player moved away."""
        region = player._debug_instance
        if self.is_active(region):
            if region.contains(player.cur_x, player.cur_z):
                player.cur_x, player.cur_z, player.cur_level = player._inst_return
            self.free(region)
        player._debug_instance = None
        player._inst_return = None

    def free(self, region):
        if not self.is_active(region):
            logger.warning("Ignoring inactive instance region uid=%s", region.uid)
            return
        # A failed release must remain addressable for teardown to retry.
        self._release(region)
        del self._regions[region.uid]

    def _release(self, region):
        for key in region.zone_keys:
            self._zone_copy.pop(key, None)
        region.zone_keys.clear()

        x0, z0 = region.base_x, region.base_z
        x1, z1 = x0 + region.width_tiles, z0 + region.length_tiles
        # The isolated slot border can contain the other half of a wall
        # or a rotated footprint. Clear on rollback as well as normal free.
        for x in range(x0 - 8, x1 + 8, 8):
            for z in range(z0 - 8, z1 + 8, 8):
                for level in range(4):
                    self._collision.clear_zone(x, z, level)

        for zx, zz, level in region.distant_zones:
            self._collision.clear_zone(zx << 3, zz << 3, level)
        region.distant_zones.clear()

        if self.loc_world is not None:
            self.loc_world.clear_rect(x0, z0, x1, z1)
            for x, z, _, _ in region.shifted_keys:
                self.loc_world.clear_rect(x, z, x + 1, z + 1)
        if self.ground_objs is not None:
            self.ground_objs.clear_area(x0, z0, x1 - 1, z1 - 1)
        loader = self._map_loader
        for index in (loader.static_locs, loader.loc_angles):
            if isinstance(index, LocIndex):
                index.clear_instance(x0, z0, x1, z1)
            else:  # standalone dictionary loaders
                for key in [k for k in index if region.contains(*k[:2])]:
                    del index[key]
            for key in region.shifted_keys:
                index.pop(key, None)
        region.shifted_keys.clear()

        self._free_slots.append(region.slot)
        logger.info("Instance region freed: uid=%s slot=%s", region.uid, region.slot)

    def _take_slot(self):
        if self._free_slots:
            return self._free_slots.pop()
        if not self.has_free_slot:
            raise InstanceSpaceExhausted("Instance working area exhausted")
        slot = self._next_slot
        self._next_slot += 1
        return slot

    def _copy_square(self, msx, msz, src_levels, dest_x, dest_z, region):
        collision = self._collision
        loader = self._map_loader
        src_x = msx * MAP_SQUARE_TILES
        src_z = msz * MAP_SQUARE_TILES
        for level in src_levels:
            for dx in range(0, MAP_SQUARE_TILES, 8):
                for dz in range(0, MAP_SQUARE_TILES, 8):
                    x, z = src_x + dx, src_z + dz
                    key = ((dest_x + dx) >> 3, (dest_z + dz) >> 3, level)
                    self._zone_copy[key] = (x >> 3, z >> 3, level, 0)
                    region.zone_keys.append(key)
                    if collision.is_zone_allocated(x, z, level):
                        for tx in range(8):
                            for tz in range(8):
                                flags = collision.get_static(x + tx, z + tz, level)
                                collision.set(dest_x + dx + tx, dest_z + dz + tz, level, flags)

        for index in (loader.loc_angles, loader.static_locs):
            for (x, z, level, loc_id), value in square_items(index, msx, msz):
                if level in src_levels:
                    index[dest_x + x - src_x, dest_z + z - src_z, level, loc_id] = value

    def _compose_zone(self, src_zx, src_zz, src_level,
                      dest_zx, dest_zz, dest_level, rot, region, src_locs):
        """Copy ONE 8x8 source zone to a destination zone with rotation.

        Based on rsmod RegionRegistry.registerZone() with Python_RS empty template handling:
          1. register the zone-copy entry (client render)
          2. allocate the dest collision zone even for empty templates
             — unallocated zones read as fully blocked, so open
             ground must be made walkable even with zero flags
          3. translate terrain-only flags (BLOCK_WALK | ROOF) per tile —
             never rotate merged directional wall bits
          4. re-derive loc collision from rotated coords + rotated angle
          5. register loc lookup indexes at the destination

        src_locs: local ((x, z, level, loc_id), (shape, angle)) pairs for
        this source zone+level (built once per allocate_zoned call).
        """
        collision = self._collision
        loader = self._map_loader
        sx0, sz0 = src_zx << 3, src_zz << 3
        dx0, dz0 = dest_zx << 3, dest_zz << 3

        # 1. Zone-copy entry — independent of collision state.
        dest_key = (dest_zx, dest_zz, dest_level)
        self._zone_copy[dest_key] = (src_zx, src_zz, src_level, rot)
        region.zone_keys.append(dest_key)

        # 2. ALWAYS allocate the destination zone.  An allocated zone
        #    with all-zero flags is fully walkable; an unallocated zone
        #    returns DEFAULT_COLLISION_FLAG (-1, fully blocked). Keep
        #    flat-grass house templates like LAND walkable.
        if not collision.is_zone_allocated(dx0, dz0, dest_level):
            collision.set(dx0, dz0, dest_level, 0)

        if not collision.is_zone_allocated(sx0, sz0, src_level):
            return

        # 3. Terrain flags, rotated tile-for-tile.
        for tx in range(8):
            for tz in range(8):
                terrain = collision.get_static(sx0 + tx, sz0 + tz, src_level) & (BLOCK_WALK | ROOF)
                if terrain:
                    rx, rz = rotate_zone_local(tx, tz, rot)
                    collision.add(dx0 + rx, dz0 + rz, dest_level, terrain)

        # 4 + 5. Locs: rotate SW coord with angle-adjusted dims, rotate
        # the angle, re-apply collision, register indexes.
        for (x, z, _, loc_id), (shape, angle) in src_locs:
            loc_type = loader._get_loc_type(loc_id)
            width, length = loc_type["width"], loc_type["length"]
            if angle & 1:
                width, length = length, width
            rx, rz = rotate_zone_local(x - sx0, z - sz0, rot, width, length)
            nx, nz = dx0 + rx, dz0 + rz
            n_angle = (angle + rot) & 3
            key = nx, nz, dest_level, loc_id
            if not region.contains(nx, nz):
                region.shifted_keys.add(key)
            # Oversized locs can span more than the usual one-zone border.
            # Track their footprint only, without expanding the entire slot.
            if (width > 8 or length > 8) and loc_type["block_walk"]:
                if rot & 1:
                    width, length = length, width
                for zx in range(nx >> 3, ((nx + width - 1) >> 3) + 1):
                    for zz in range(nz >> 3, ((nz + length - 1) >> 3) + 1):
                        if not region.contains(zx << 3, zz << 3):
                            region.distant_zones.add((zx, zz, dest_level))
            toggle_loc(
                collision, nx, nz, dest_level,
                width=loc_type["width"], length=loc_type["length"],
                shape=shape, angle=n_angle,
                block_walk=loc_type["block_walk"],
                block_range=loc_type["block_range"],
                break_route_finding=loc_type["break_route_finding"],
                add=True,
            )
            loader.loc_angles[key] = (shape, n_angle)
            if shape in (0, 1, 2, 3, 9):
                loader.static_locs[key] = {
                    "id": loc_id, "shape": shape, "angle": n_angle,
                }


def get_region_manager():
    return current_world().instance_regions
