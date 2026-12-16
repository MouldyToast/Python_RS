"""World-owned slots, zone copies, loc indices and collision for dynamic maps."""
import logging

from api.instances.instance_region import (
    InstanceRegion, MAP_SQUARE_TILES, MAX_ROWS, SLOTS_PER_ROW, SLOT_PITCH,
    SLOT_TILES, START_COORD_X, START_COORD_Z, ZONES_PER_SQUARE, region_msx,
    region_msz, INSTANCE_AREA_MIN_X,
)
from api.registry.loc.loc_registry_normal import LocRegistryNormal
from engine.game.loc.loc_info import LocInfo
from engine.game.map.collision.collision_flag_map_extensions import add_loc
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.game.region.util.region_rotations import RegionRotations
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_copy_map import RegionZoneCopyMap
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision_flags import BLOCK_WALK, ROOF
from engine.routefinder.collision_map import CollisionFlagMap

logger = logging.getLogger("rsprox.instances.region")


class RegionRegistry:
    """Allocates instance slots, copies regions into them, and owns the
    world zone-copy map read by the REBUILD_REGION_V2 encoder."""

    INSTANCE_MIN_X = INSTANCE_AREA_MIN_X

    def __init__(self, map_loader: GameMapLoader, normal_loc_reg: LocRegistryNormal,
                 collision: CollisionFlagMap, loc_zones: LocZoneStorage):
        self._map_loader = map_loader
        self._collision = collision
        self._loc_zones = loc_zones
        self._normal_loc_reg = normal_loc_reg
        self._zones = RegionZoneCopyMap()
        self._regions: dict[int, InstanceRegion] = {}
        self._free_slots = []
        self._next_slot = 0
        self._next_uid = 0

    @classmethod
    def in_working_area(cls, position: CoordGrid | ZoneKey) -> bool:
        x = position.x * ZoneGrid.LENGTH if isinstance(position, ZoneKey) else position.x
        return x >= cls.INSTANCE_MIN_X

    def __getitem__(self, position: CoordGrid | ZoneKey):
        if isinstance(position, ZoneKey):
            return self._zones[position]
        column = (position.x - START_COORD_X) // SLOT_PITCH
        row = (position.z - START_COORD_Z) // SLOT_PITCH
        region = self._regions.get(row * SLOTS_PER_ROW + column)
        if region is not None and region.contains(position.x, position.z):
            return region
        return None

    def zone_copy_at(self, zone_x, zone_z, level):
        """Unpack for the existing revision-243 rebuild and preview callers."""
        if not (0 <= zone_x <= ZoneKey.X_BIT_MASK and 0 <= zone_z <= ZoneKey.Z_BIT_MASK):
            return None
        copy = self[ZoneKey.from_zone(zone_x, zone_z, level)]
        if copy == RegionZoneCopy.NULL:
            return None
        return copy.normal_x, copy.normal_z, copy.normal_level, copy.rotation

    def replace_zone(self, region, key, source):
        """Swap the visual template during a house preview without changing collision."""
        x, z, level = key
        if not self.is_valid(region) or not region.contains(x << 3, z << 3) or not 0 <= level < 4:
            raise ValueError("zone outside active region")
        zone = ZoneKey.from_zone(*key)
        previous = self.zone_copy_at(*key)
        if source is None:
            self._zones.remove(zone)
        else:
            sx, sz, sl, rotation = source
            self._zones[zone] = RegionZoneCopy.from_zone(ZoneKey.from_zone(sx, sz, sl), rotation)
            if zone not in region.zone_keys:
                region.zone_keys.append(zone)
        return previous

    @property
    def region_count(self):
        return len(self._regions)

    def is_valid(self, region_or_slot, uid=None):
        if uid is None:
            return self._regions.get(region_or_slot.slot) is region_or_slot
        region = self._regions.get(region_or_slot)
        return region is not None and region.uid == uid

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
        src_levels = tuple(src_levels)
        if not src_levels or any(level not in range(4) for level in src_levels):
            raise ValueError("Missing or invalid source levels")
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

        self._regions[slot] = region
        try:
            copies = RegionZoneCopyMap()
            for rid in region_ids:
                msx, msz = region_msx(rid), region_msz(rid)
                dest_x = base_x + (msx - min_msx) * MAP_SQUARE_TILES
                dest_z = base_z + (msz - min_msz) * MAP_SQUARE_TILES
                for level in src_levels:
                    for dx in range(ZONES_PER_SQUARE):
                        for dz in range(ZONES_PER_SQUARE):
                            source = ZoneKey.from_zone(msx * ZONES_PER_SQUARE + dx,
                                                       msz * ZONES_PER_SQUARE + dz, level)
                            target = ZoneKey.from_zone((dest_x >> 3) + dx, (dest_z >> 3) + dz, level)
                            if target in copies:
                                raise ValueError("Duplicate region zone")
                            copies[target] = RegionZoneCopy.from_zone(source, 0)
            self.build(region, copies)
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
            region_ids=[],
        )

        self._regions[slot] = region
        try:
            copies = RegionZoneCopyMap()
            for dx, dz, level, sx, sz, source_level, rotation in placements:
                source = ZoneKey.from_zone(sx, sz, source_level)
                copy = RegionZoneCopy.from_zone(source, rotation)
                target = ZoneKey.from_zone((base_x >> 3) + dx, (base_z >> 3) + dz, level)
                if target in copies:
                    raise ValueError("Duplicate region zone")
                copies[target] = copy
            self.build(region, copies)
        except Exception:
            self.unregister(region)
            raise
        return region

    def build(self, region: InstanceRegion, copies: RegionZoneCopyMap):
        if not self.is_valid(region):
            raise ValueError("Cannot build an inactive region")
        for zone in region.to_zone_list():
            source = copies[zone]
            if source != RegionZoneCopy.NULL:
                self.register_zone(region, zone, source)
        self.clear_null_region_zones(region)
        self.clear_null_border_zones(region)

    def register_zone(self, region: InstanceRegion, region_zone: ZoneKey, copy_zone: RegionZoneCopy):
        if copy_zone == RegionZoneCopy.NULL or region_zone in self._zones:
            raise ValueError("Missing source or occupied destination zone")
        base = region_zone.to_coords()
        if self[base] is not region:
            raise ValueError("Zone outside active region")
        source = copy_zone.normal_zone()
        normal = source.to_coords()
        self._map_loader.load_square(normal.mx, normal.mz)
        rotation = copy_zone.rotation
        collision = self._collision
        if collision.is_zone_allocated(normal.x, normal.z, normal.level):
            collision.allocate_if_absent(base.x, base.z, base.level)
        for x in range(ZoneGrid.LENGTH):
            for z in range(ZoneGrid.LENGTH):
                flags = collision.get(normal.x + x, normal.z + z, normal.level) & (BLOCK_WALK | ROOF)
                if flags:
                    dx, dz = RegionRotations.translate_coords(rotation, ZoneGrid.from_local(x, z))
                    collision.add(base.x + dx, base.z + dz, base.level, flags)

        for loc in self._normal_loc_reg.find_all(source):
            loc_type = self._map_loader.get_loc_type(loc.id)
            if loc_type is None:
                raise ValueError(f"Missing scenery definition {loc.id} while copying {source}")
            width, length = loc_type["width"], loc_type["length"]
            if loc.angle_id & 1:
                width, length = length, width
            dx, dz = RegionRotations.translate_loc(rotation, ZoneGrid.from_coords(loc.coords),
                                                    width, length)
            dest = base.translate(dx, dz)
            entity = loc.entity.copy(angle=loc.turn_angle(rotation).id)
            add_loc(collision, LocInfo(loc.layer, dest, entity), loc_type)
            if dx < 0 or dz < 0:
                region.remap_loc_coords(dest, loc.coords)
            if region.contains(dest.x, dest.z):
                self._map_loader.loc_angles[dest.x, dest.z, dest.level, loc.id] = (entity.shape, entity.angle)

        self._zones[region_zone] = copy_zone
        region.zone_keys.append(region_zone)

    def clear_null_region_zones(self, region: InstanceRegion, level=None):
        for zone in region.to_zone_list(level):
            if zone not in self._zones:
                base = zone.to_coords()
                self._collision.clear_zone(base.x, base.z, base.level)

    def clear_null_border_zones(self, region: InstanceRegion, level=None):
        size = ZoneGrid.LENGTH
        west, south = region.base_x, region.base_z
        east, north = west + region.width_tiles, south + region.length_tiles
        for plane in range(4) if level is None else (level,):
            for x in range(west, east, size):
                self._collision.clear_zone(x, south - size, plane)
                self._collision.clear_zone(x, north, plane)
            for z in range(south, north, size):
                self._collision.clear_zone(west - size, z, plane)
                self._collision.clear_zone(east, z, plane)

    def unregister(self, region):
        """Destroy a copied region: clear collision, loc indexes, and
        zone-copy entries, then return the slot to the free list."""
        if not self.is_valid(region):
            logger.warning(f"Ignored inactive or foreign region uid={region.uid}")
            return
        del self._regions[region.slot]
        for zone in region.zone_keys:
            self._zones.remove(zone)
            self._loc_zones.spawned_locs.clear_zone(zone)
        region.clear_zones()
        self.clear_null_region_zones(region)
        self.clear_null_border_zones(region)
        loader = self._map_loader
        x0, z0 = region.base_x, region.base_z
        x1, z1 = x0 + region.width_tiles, z0 + region.length_tiles

        def _in_rect(k):
            return x0 <= k[0] < x1 and z0 <= k[1] < z1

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
