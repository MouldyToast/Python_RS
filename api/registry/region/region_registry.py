"""World-owned region slots, zone registrations and collision."""
from dataclasses import dataclass
import logging

from api.registry.loc.loc_registry_normal import LocRegistryNormal
from api.registry.region.region_registry_result import RegionRegistryResult as Result
from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.loc.loc_info import LocInfo
from engine.game.map.collision.collision_flag_map_extensions import add_loc
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.game.region.region import MapEdge, Region
from engine.game.region.region_list import RegionListLarge, RegionListSmall, RegionListWorldEntity
from engine.game.region.util.region_rotations import RegionRotations
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_copy_map import RegionZoneCopyMap
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.flag.collision_flag import BLOCK_WALK, ROOF
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap

logger = logging.getLogger("rsprox.instances.region")


@dataclass(slots=True)
class _RegionCollision:
    """A wall can write a reciprocal flag across a slot or map edge."""
    collision: CollisionFlagMap
    region: Region

    def add(self, x, z, level, flags):
        if self.region.encloses(x, z):
            self.collision.add(x, z, level, flags)


class RegionRegistry:
    PADDING_SQUARES = 32
    PADDING_BETWEEN_INSTANCES = PADDING_SQUARES * 2
    INSTANCE_MIN_X = LARGE_MIN_X = 6400
    SMALL_MIN_X = 10240
    WORLDENTITY_MIN_X = 14080
    START_COORD_Z = PADDING_SQUARES
    SMALL_REGION_SQUARE_LENGTH = 128
    LARGE_REGION_SQUARE_LENGTH = 320
    WORLDENTITY_REGION_SQUARE_LENGTH = 64
    MAX_CONCURRENT_SMALL_REGIONS = 1700
    MAX_CONCURRENT_LARGE_REGIONS = 420
    MAX_CONCURRENT_WORLDENTITY_REGIONS = 9216

    @dataclass(frozen=True, slots=True)
    class WorkingArea:
        horizontal_region_cap: int
        vertical_region_cap: int
        region_square_length: int
        start_coord_x: int
        start_coord_z: int
        max_coord_z: int
        max_coord_x: int
        padding: int = 32

        @property
        def working_region_length(self):
            return self.region_square_length + 2 * self.padding

        def __contains__(self, coords: CoordGrid):
            return (self.start_coord_x <= coords.x < self.max_coord_x
                    and self.start_coord_z <= coords.z < self.max_coord_z)

        def calculate_slot(self, coords: CoordGrid) -> int:
            if coords not in self:
                raise ValueError("Tile outside working area")
            column = (coords.x - self.start_coord_x) // self.working_region_length
            row = (coords.z - self.start_coord_z) // self.working_region_length
            return row * self.horizontal_region_cap + column

        def calculate_coord(self, slot: int) -> CoordGrid:
            if not 0 <= slot < self.horizontal_region_cap * self.vertical_region_cap:
                raise ValueError("Slot outside working area")
            row, column = divmod(slot, self.horizontal_region_cap)
            return CoordGrid.from_coords(
                self.start_coord_x + column * self.working_region_length + self.padding,
                self.start_coord_z + row * self.working_region_length + self.padding,
            )

        def assert_valid_bounds(self, region_capacity: int):
            end_x = self.start_coord_x + self.horizontal_region_cap * self.working_region_length
            end_z = self.start_coord_z + self.vertical_region_cap * self.working_region_length
            if end_x - self.padding > self.max_coord_x or end_z - self.padding > self.max_coord_z:
                raise ValueError("Region square exceeds working area")
            if self.horizontal_region_cap * self.vertical_region_cap > region_capacity:
                raise ValueError("Region list too small for working area")

    working_area_large = WorkingArea(10, 42, LARGE_REGION_SQUARE_LENGTH,
                                     LARGE_MIN_X + PADDING_SQUARES, START_COORD_Z,
                                     CoordGrid.MAP_LENGTH, SMALL_MIN_X)
    working_area_small = WorkingArea(20, 85, SMALL_REGION_SQUARE_LENGTH,
                                     SMALL_MIN_X + PADDING_SQUARES, START_COORD_Z,
                                     CoordGrid.MAP_LENGTH, WORLDENTITY_MIN_X)
    working_area_world_entity = WorkingArea(36, 256, WORLDENTITY_REGION_SQUARE_LENGTH,
                                            WORLDENTITY_MIN_X, 0, CoordGrid.MAP_LENGTH,
                                            CoordGrid.MAP_WIDTH, padding=0)

    def __init__(self, small_regions: RegionListSmall, large_regions: RegionListLarge,
                 world_entity_regions: RegionListWorldEntity, normal_loc_reg: LocRegistryNormal,
                 collision: CollisionFlagMap, loc_zones: LocZoneStorage,
                 zone_activity: ZonePlayerActivityBitSet, map_loader: GameMapLoader):
        self._small_regions = small_regions
        self._large_regions = large_regions
        self._world_entity_regions = world_entity_regions
        self._areas = (
            (self.working_area_world_entity, world_entity_regions, Result.Delete.RemoveWorldEntity),
            (self.working_area_small, small_regions, Result.Delete.RemoveSmall),
            (self.working_area_large, large_regions, Result.Delete.RemoveLarge),
        )
        for area, regions, _ in self._areas:
            area.assert_valid_bounds(regions.capacity)
        self._zone_activity = zone_activity
        self._map_loader = map_loader
        self._collision = collision
        self._loc_zones = loc_zones
        self._normal_loc_reg = normal_loc_reg
        self._zones = RegionZoneCopyMap()
        self._pinned_uids: set[int] = set()
        self._next_uid = 0

    def protect(self, uid: int):
        self._pinned_uids.add(uid)

    def unprotect(self, uid: int):
        self._pinned_uids.discard(uid)

    def register_small(self):
        return self._register(self.working_area_small, self._small_regions, Result.Add.CreateSmall)

    def register_large(self):
        return self._register(self.working_area_large, self._large_regions, Result.Add.CreateLarge)

    def register_world_entity(self):
        return self._register(self.working_area_world_entity, self._world_entity_regions,
                              Result.Add.CreateWorldEntity)

    def _register(self, area, regions, success):
        slot = regions.next_free_slot()
        if slot is None:
            return Result.Add.NoAvailableSlot
        sw = area.calculate_coord(slot)
        x, z = sw.x + area.region_square_length, sw.z + area.region_square_length
        ne = (MapEdge(x, z) if x == CoordGrid.MAP_WIDTH or z == CoordGrid.MAP_LENGTH
              else CoordGrid.from_coords(x, z))
        region = Region(sw, ne, self._next_uid, slot)
        self._next_uid += 1
        regions[slot] = region
        return success(region)

    def unregister(self, region: Region):
        for area, regions, result in self._areas:
            if region.south_west not in area:
                continue
            if region.slot == Region.INVALID_SLOT:
                return Result.Delete.UnexpectedSlot
            if regions[region.slot] is not region:
                logger.warning("Ignored foreign or stale region uid=%s", region.uid)
                return Result.Delete.ListSlotMismatch(regions[region.slot])
            self._clear_all_zones(region)
            self.unprotect(region.uid)
            regions.remove(region.slot)
            region.slot = Region.INVALID_SLOT
            return result
        raise ValueError("Region outside working areas")

    @classmethod
    def in_working_area(cls, position: CoordGrid | ZoneKey) -> bool:
        x = position.x * ZoneGrid.LENGTH if isinstance(position, ZoneKey) else position.x
        return x >= cls.INSTANCE_MIN_X

    @property
    def region_count(self):
        return sum(1 for _, regions, _ in self._areas for region in regions)

    def is_empty(self, region: Region) -> bool:
        return not self._zone_activity.is_any_level_flagged(region.south_west_zone, region.north_east_zone)

    def is_valid(self, region_slot: int, region_uid: int) -> bool:
        for _, regions, _ in self._areas:
            region = regions[region_slot]
            if region is not None and region.uid == region_uid:
                return True
        return False

    def __getitem__(self, position: CoordGrid | ZoneKey):
        if isinstance(position, ZoneKey):
            return self._zones[position]
        for area, regions, _ in self._areas:
            if position in area:
                return regions[area.calculate_slot(position)]
        return None

    def normalize_coords(self, region_coords: CoordGrid) -> CoordGrid:
        copy = self[ZoneKey.from_coords(region_coords)]
        if copy == RegionZoneCopy.NULL:
            return CoordGrid.NULL
        delta = RegionRotations.translate_coords(copy.inverse_rotation, ZoneGrid.from_coords(region_coords))
        return copy.normal_zone().to_coords().translate(delta)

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
        if self[region.south_west] is not region or not region.encloses(x << 3, z << 3) or not 0 <= level < 4:
            raise ValueError("zone outside active region")
        zone = ZoneKey.from_zone(*key)
        previous = self.zone_copy_at(*key)
        if source is None:
            self._zones.remove(zone)
        else:
            sx, sz, sl, rotation = source
            self._zones[zone] = RegionZoneCopy.from_zone(ZoneKey.from_zone(sx, sz, sl), rotation)
        self._refresh_normal_zones(region)
        return previous

    def _refresh_normal_zones(self, region: Region):
        region.clear_normal_zones()
        for zone in region.to_zone_list():
            if zone in self._zones:
                region.register_zone(self._zones[zone], zone)

    def build(self, region: Region, copies: RegionZoneCopyMap):
        if self[region.south_west] is not region:
            raise ValueError("Cannot build an inactive region")
        for packed in copies.backing:
            base = ZoneKey(packed).to_coords()
            if not region.encloses(base.x, base.z):
                raise ValueError("Template exceeds region bounds")
        for zone in region.to_zone_list():
            source = copies[zone]
            if source != RegionZoneCopy.NULL:
                self.register_zone(region, zone, source)
        self.clear_null_region_zones(region)
        self.clear_null_border_zones(region)

    def register_zone(self, region: Region, region_zone: ZoneKey, copy_zone: RegionZoneCopy):
        if copy_zone == RegionZoneCopy.NULL or region_zone in self._zones:
            raise ValueError("Missing source or occupied destination zone")
        base = region_zone.to_coords()
        if self[base] is not region or not region.encloses(base.x, base.z):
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
                    delta = RegionRotations.translate_coords(rotation, ZoneGrid.from_local(x, z))
                    collision.add(base.x + delta.x, base.z + delta.z, base.level, flags)

        loc_collision = _RegionCollision(collision, region)
        for loc in self._normal_loc_reg.find_all(source):
            loc_type = self._map_loader.get_loc_type(loc.id)
            if loc_type is None:
                raise ValueError(f"Missing scenery definition {loc.id} while copying {source}")
            bound = BoundLocInfo.from_type(loc, loc_type)
            delta = RegionRotations.translate_loc(
                rotation, ZoneGrid.from_coords(loc.coords), bound.adjusted_width, bound.adjusted_length
            )
            dest = base.translate(delta)
            entity = loc.entity.copy(angle=loc.turn_angle(rotation).id)
            add_loc(loc_collision, LocInfo(loc.layer, dest, entity), loc_type)
            if delta.x < 0 or delta.z < 0:
                region.remap_loc_coords(dest, loc.coords)
            if region.encloses(dest.x, dest.z):
                self._map_loader.loc_angles[dest.x, dest.z, dest.level, loc.id] = (entity.shape, entity.angle)

        self._zones[region_zone] = copy_zone
        region.register_zone(copy_zone, region_zone)

    def clear_null_region_zones(self, region: Region, level=None):
        for zone in region.to_zone_list(level):
            if zone not in self._zones:
                base = zone.to_coords()
                self._collision.deallocate_if_present(base.x, base.z, base.level)

    def clear_null_border_zones(self, region: Region, level=None):
        size = ZoneGrid.LENGTH
        west, south = region.south_west.x, region.south_west.z
        east, north = region.north_east.x, region.north_east.z
        for plane in range(4) if level is None else (level,):
            for x in range(west, east, size):
                self._clear_border(x, south - size, plane)
                self._clear_border(x, north, plane)
            for z in range(south, north, size):
                self._clear_border(west - size, z, plane)
                self._clear_border(east, z, plane)

    def _clear_border(self, x, z, level):
        if not (0 <= x < CoordGrid.MAP_WIDTH and 0 <= z < CoordGrid.MAP_LENGTH):
            return
        owner = self[CoordGrid.from_coords(x, z, level)]
        if owner is None or not owner.encloses(x, z):
            self._collision.deallocate_if_present(x, z, level)

    def _clear_all_zones(self, region: Region):
        for zone in region.to_zone_list():
            if self._zones.remove(zone):
                self._loc_zones.spawned_locs.clear_zone(zone)
            self._collision.deallocate_if_present(zone.x << 3, zone.z << 3, zone.level)
        self.clear_null_border_zones(region)
        region.clear_zones()
        angles = self._map_loader.loc_angles
        for key in [k for k in angles if region.encloses(k[0], k[1])]:
            del angles[key]
