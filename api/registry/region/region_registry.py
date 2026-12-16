"""World-owned slots, zone copies, loc indices and collision for dynamic maps."""
import logging

from api.instances.instance_region import (
    InstanceRegion, MAP_SQUARE_TILES, MAX_ROWS, SLOTS_PER_ROW, SLOT_PITCH,
    SLOT_TILES, START_COORD_X, START_COORD_Z, ZONES_PER_SQUARE, region_msx,
    region_msz, rotate_zone_local,
)
from engine.map.map_loader import GameMapLoader
from engine.routefinder.collision_flags import BLOCK_WALK, ROOF
from engine.routefinder.loc_collision import toggle_loc

logger = logging.getLogger("rsprox.instances.region")


class RegionRegistry:
    """Allocates instance slots, copies regions into them, and owns the
    world zone-copy map read by the REBUILD_REGION_V2 encoder."""

    def __init__(self, map_loader: GameMapLoader):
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

    def replace_zone(self, region, key, source):
        """Swap a zone during a house preview and return the previous copy."""
        x, z, level = key
        if not self.is_valid(region) or not region.contains(x << 3, z << 3) or not 0 <= level < 4:
            raise ValueError("zone outside active region")
        previous = self._zone_copy.get(key)
        if source is None:
            self._zone_copy.pop(key, None)
        else:
            self._zone_copy[key] = source
            if key not in region.zone_keys:
                region.zone_keys.append(key)
        return previous

    @property
    def region_count(self):
        return len(self._regions)

    def is_valid(self, region):
        """True while the region copy is live (not freed).  Used by the
        InstanceManager to validate sessions on join."""
        return self._regions.get(region.uid) is region

    # ------------------------------------------------------------------
    # Allocation
    # ------------------------------------------------------------------
    def register(self, region_ids, src_level=0, src_levels=None):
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
                f"size {SLOT_TILES}x{SLOT_TILES} (large regions are not "
                f"supported in Wave 1)"
            )

        slot = self._take_slot()
        base_x = START_COORD_X + (slot % SLOTS_PER_ROW) * SLOT_PITCH
        base_z = START_COORD_Z + (slot // SLOTS_PER_ROW) * SLOT_PITCH

        uid = self._next_uid
        self._next_uid += 1
        region = InstanceRegion(
            uid=uid, slot=slot, registry=self, base_x=base_x, base_z=base_z,
            src_base_x=min_msx * MAP_SQUARE_TILES,
            src_base_z=min_msz * MAP_SQUARE_TILES,
            src_level=src_levels[0],
            width_tiles=width_tiles, length_tiles=length_tiles,
            region_ids=list(region_ids),
        )

        self._regions[uid] = region
        try:
            for rid in region_ids:
                msx, msz = region_msx(rid), region_msz(rid)
                # Ensure the source is in the static collision map first.
                self._map_loader.load_square(msx, msz)
                dest_x = base_x + (msx - min_msx) * MAP_SQUARE_TILES
                dest_z = base_z + (msz - min_msz) * MAP_SQUARE_TILES
                self._copy_square(msx, msz, src_levels, dest_x, dest_z, region)
        except Exception:
            self.unregister(region)
            raise
        logger.info(
            f"Instance region allocated: uid={uid} slot={slot} "
            f"base=({base_x},{base_z}) regions={region_ids} "
            f"src_levels={src_levels} zones={len(region.zone_keys)}"
        )
        return region

    def register_zoned(self, placements, width_zones, length_zones):
        """Compose a fresh instance slot out of individual 8x8 zones.

        placements: iterable of
            (dest_zone_dx, dest_zone_dz, dest_level,
             src_zone_x, src_zone_z, src_level, rot)
        where dest_zone_dx/dz are zone offsets from the slot's SW corner
        and src_zone_x/z are ABSOLUTE static-map zone coords.  Multiple
        dest levels are supported (POH: 0 = dungeon, 1 = ground,
        2 = upstairs, 3 = roofs).

        rsmod RegionRegistry.registerZone() semantics per zone:
        collision terrain flags translated tile-for-tile, loc collision
        re-derived from rotated coords + angles, loc lookup indexes
        registered at the destination, zone-copy entry registered for
        REBUILD_REGION_V2.  Zones NOT covered by a placement stay
        unallocated — i.e. fully blocked and rendered black, which is
        exactly the POH void.

        Returns an InstanceRegion handle (release with unregister()).
        """
        placements = list(placements)
        if not placements:
            raise ValueError("placements must not be empty")
        if width_zones <= 0 or length_zones <= 0:
            raise ValueError("region dimensions must be positive")
        for dx, dz, level, _, _, source_level, _ in placements:
            if not (0 <= dx < width_zones and 0 <= dz < length_zones
                    and 0 <= level < 4 and 0 <= source_level < 4):
                raise ValueError("zone placement outside region")
        if (width_zones << 3) > SLOT_TILES or (length_zones << 3) > SLOT_TILES:
            raise ValueError(
                f"Zoned area {width_zones}x{length_zones} zones exceeds "
                f"slot size {SLOT_TILES >> 3}x{SLOT_TILES >> 3} zones"
            )

        slot = self._take_slot()
        base_x = START_COORD_X + (slot % SLOTS_PER_ROW) * SLOT_PITCH
        base_z = START_COORD_Z + (slot // SLOTS_PER_ROW) * SLOT_PITCH

        uid = self._next_uid
        self._next_uid += 1
        region = InstanceRegion(
            uid=uid, slot=slot, registry=self, base_x=base_x, base_z=base_z,
            src_base_x=0, src_base_z=0, src_level=0,
            width_tiles=width_zones << 3, length_tiles=length_zones << 3,
            region_ids=[], zoned=True,
        )

        # Residency + one-pass spatial index over the source loc entries
        # (avoids rescanning the whole loc_angles dict per zone).
        self._regions[uid] = region
        try:
            loader = self._map_loader
            needed = set()
            for _, _, _, szx, szz, slvl, _ in placements:
                loader.load_square(szx >> 3, szz >> 3)
                needed.add((szx, szz, slvl))
            src_locs = {}
            for (x, z, level, loc_id), (shape, angle) in loader.loc_angles.items():
                key = (x >> 3, z >> 3, level)
                if key in needed:
                    src_locs.setdefault(key, []).append(
                        (x, z, loc_id, shape, angle))

            placed = 0
            for ddx, ddz, dlvl, szx, szz, slvl, rot in placements:
                placed += self._compose_zone(
                    szx, szz, slvl,
                    (base_x >> 3) + ddx, (base_z >> 3) + ddz, dlvl,
                    rot & 3, region,
                    src_locs.get((szx, szz, slvl), ()),
                )
        except Exception:
            self.unregister(region)
            raise
        logger.info(
            f"Zoned instance region allocated: uid={uid} slot={slot} "
            f"base=({base_x},{base_z}) zones={len(placements)} "
            f"locs={placed}"
        )
        return region

    def unregister(self, region):
        """Destroy a copied region: clear collision, loc indexes, and
        zone-copy entries, then return the slot to the free list."""
        if not self.is_valid(region):
            logger.warning(f"Ignored inactive or foreign region uid={region.uid}")
            return
        del self._regions[region.uid]

        # Zone-copy entries + collision zones
        collision = self._collision
        for key in region.zone_keys:
            self._zone_copy.pop(key, None)
            zx, zz, level = key
            collision.clear_zone(zx << 3, zz << 3, level)
        region.zone_keys.clear()

        # Zone-composed regions: clear collision for the whole rect at
        # all 4 levels (rsmod RegionRegistry.removeCollision).  Rotated
        # multi-tile locs can bleed one tile across a zone edge, so
        # per-registered-zone clearing alone is not sufficient.
        if region.zoned:
            for zx in range(region.base_x >> 3,
                            (region.base_x + region.width_tiles) >> 3):
                for zz in range(region.base_z >> 3,
                                (region.base_z + region.length_tiles) >> 3):
                    for level in range(4):
                        collision.clear_zone(zx << 3, zz << 3, level)

        # Loc lookup indexes inside the destination rect — all levels.
        # Whole-square copies only ever write level 0; zone-composed
        # regions write at their destination levels.
        loader = self._map_loader
        x0, z0 = region.base_x, region.base_z
        x1, z1 = x0 + region.width_tiles, z0 + region.length_tiles

        def _in_rect(k):
            return x0 <= k[0] < x1 and z0 <= k[1] < z1

        for k in [k for k in loader.static_locs if _in_rect(k)]:
            del loader.static_locs[k]
        for k in [k for k in loader.loc_angles if _in_rect(k)]:
            del loader.loc_angles[k]

        self._free_slots.append(region.slot)
        logger.info(f"Instance region freed: uid={region.uid} slot={region.slot}")

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _take_slot(self):
        if self._free_slots:
            return self._free_slots.pop()
        slot = self._next_slot
        if slot >= SLOTS_PER_ROW * MAX_ROWS:
            raise RuntimeError("Instance working area exhausted")
        self._next_slot += 1
        return slot

    def _copy_square(self, msx, msz, src_levels, dest_x, dest_z, region):
        """Copy one source mapsquare to (dest_x, dest_z).

        src_levels: list of source levels to copy.  Each src level N is
        mapped to dest level N in the zone-copy map (client renders all).
        Collision and loc indexes are copied from level 0 only — the
        player walks on level 0 and LINK_BELOW already folds higher-level
        collision down to 0 in the static map."""
        collision = self._collision
        loader = self._map_loader
        src_x0 = msx * MAP_SQUARE_TILES
        src_z0 = msz * MAP_SQUARE_TILES

        # 1. Zone-copy map — register zones for EACH requested level.
        #    Client needs all levels to composite the room visuals.
        for level in src_levels:
            for zdx in range(ZONES_PER_SQUARE):
                for zdz in range(ZONES_PER_SQUARE):
                    src_zx = (src_x0 >> 3) + zdx
                    src_zz = (src_z0 >> 3) + zdz
                    dest_key = ((dest_x >> 3) + zdx, (dest_z >> 3) + zdz, level)
                    self._zone_copy[dest_key] = (src_zx, src_zz, level, 0)
                    region.zone_keys.append(dest_key)

        # 2. Collision snapshot — always from source level 0 to dest level 0.
        #    Higher levels are visual only (LINK_BELOW already folds their
        #    collision into level 0 during static map loading).
        col_level = 0
        copied_zones = 0
        for zdx in range(ZONES_PER_SQUARE):
            for zdz in range(ZONES_PER_SQUARE):
                szx = src_x0 + (zdx << 3)
                szz = src_z0 + (zdz << 3)
                if not collision.is_zone_allocated(szx, szz, col_level):
                    continue
                dzx = dest_x + (zdx << 3)
                dzz = dest_z + (zdz << 3)
                for tx in range(8):
                    for tz in range(8):
                        flags = collision.get(szx + tx, szz + tz, col_level)
                        collision.set(dzx + tx, dzz + tz, 0, flags)
                copied_zones += 1

        # 3. Loc lookup indexes — translate level-0 entries only.
        #    Locs at higher levels with LINK_BELOW are already indexed
        #    at visual_level=0 by the map loader.
        src_x1, src_z1 = src_x0 + MAP_SQUARE_TILES, src_z0 + MAP_SQUARE_TILES
        copied_locs = 0
        for (x, z, level, loc_id), val in list(loader.loc_angles.items()):
            if level != 0 or not (src_x0 <= x < src_x1 and src_z0 <= z < src_z1):
                continue
            dx = dest_x + (x - src_x0)
            dz = dest_z + (z - src_z0)
            loader.loc_angles[(dx, dz, 0, loc_id)] = val
            copied_locs += 1
        for (x, z, level, loc_id), val in list(loader.static_locs.items()):
            if level != 0 or not (src_x0 <= x < src_x1 and src_z0 <= z < src_z1):
                continue
            dx = dest_x + (x - src_x0)
            dz = dest_z + (z - src_z0)
            loader.static_locs[(dx, dz, 0, loc_id)] = val

        logger.info(
            f"_copy_square ({msx},{msz}) L{src_levels} → ({dest_x},{dest_z}) L0: "
            f"{copied_zones} collision zones, {copied_locs} loc entries"
        )

    def _compose_zone(self, src_zx, src_zz, src_level,
                      dest_zx, dest_zz, dest_level, rot, region, src_locs):
        """Copy ONE 8x8 source zone to a destination zone with rotation.

        rsmod RegionRegistry.registerZone(), step for step:
          1. register the zone-copy entry (client render)
          2. allocate the dest collision zone if the source zone is
             valid — unallocated zones read as fully blocked, so open
             ground must be made walkable even with zero flags
          3. translate terrain-only flags (BLOCK_WALK | ROOF) per tile —
             never rotate merged directional wall bits
          4. re-derive loc collision from rotated coords + rotated angle
          5. register loc lookup indexes at the destination

        src_locs: pre-indexed [(x, z, loc_id, shape, angle), ...] for
        this source zone+level (built once per register_zoned call).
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
        #    returns DEFAULT_COLLISION_FLAG (-1, fully blocked).  rsmod:
        #    collision.allocateIfAbsent(regionBase) runs unconditionally
        #    so that flat-grass template zones like LAND (whose terrain
        #    flags are all 0) still produce walkable ground.
        if not collision.is_zone_allocated(dx0, dz0, dest_level):
            collision.set(dx0, dz0, dest_level, 0)

        if not collision.is_zone_allocated(sx0, sz0, src_level):
            return 0

        # 3. Terrain flags, rotated tile-for-tile.
        for tx in range(8):
            for tz in range(8):
                terrain = collision.get(sx0 + tx, sz0 + tz,
                                        src_level) & (BLOCK_WALK | ROOF)
                if terrain:
                    rx, rz = rotate_zone_local(tx, tz, rot)
                    collision.add(dx0 + rx, dz0 + rz, dest_level, terrain)

        # 4 + 5. Locs: rotate SW coord with angle-adjusted dims, rotate
        # the angle, re-apply collision, register indexes.
        placed = 0
        for x, z, loc_id, shape, angle in src_locs:
            loc_type = loader._get_loc_type(loc_id)
            width, length = loc_type["width"], loc_type["length"]
            if angle & 1:
                width, length = length, width
            rx, rz = rotate_zone_local(x - sx0, z - sz0, rot, width, length)
            nx, nz = dx0 + rx, dz0 + rz
            n_angle = (angle + rot) & 3
            toggle_loc(
                collision, nx, nz, dest_level,
                width=loc_type["width"], length=loc_type["length"],
                shape=shape, angle=n_angle,
                block_walk=loc_type["block_walk"],
                block_range=loc_type["block_range"],
                break_route_finding=loc_type["break_route_finding"],
                add=True,
            )
            loader.loc_angles[(nx, nz, dest_level, loc_id)] = (shape, n_angle)
            if shape in (0, 1, 2, 3, 9):
                loader.static_locs[(nx, nz, dest_level, loc_id)] = {
                    "id": loc_id, "shape": shape, "angle": n_angle,
                }
            placed += 1
        return placed
