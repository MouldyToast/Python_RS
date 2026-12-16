"""Static and spawned scenery outside the reserved region area."""
from collections.abc import Iterator

from api.registry.loc.internal_extensions import find_layer, find_shape, find_type, to_loc_zone_grid_key
from api.registry.loc.loc_registry_result import LocRegistryResult
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_zone_key import LocZoneKey
from engine.game.map.collision.collision_flag_map_extensions import add_loc, remove_loc
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap


class LocRegistryNormal:
    DELETED_LOC_ID = LocEntity.NULL.id

    def __init__(self, updates: ZoneUpdateMap, collision: CollisionFlagMap,
                 loc_zones: LocZoneStorage, map_loader: GameMapLoader):
        self.updates = updates
        self.collision = collision
        self.map_locs = loc_zones.map_locs
        self.spawned_locs = loc_zones.spawned_locs
        self._map_loader = map_loader

    def add(self, loc: LocInfo) -> LocRegistryResult.Add.Success:
        from api.registry.region.region_registry import RegionRegistry

        if RegionRegistry.in_working_area(loc.coords):
            raise ValueError("Cannot add scenery in the region working area with LocRegistryNormal")
        zone = ZoneKey.from_coords(loc.coords)
        key = to_loc_zone_grid_key(loc)
        exact = self.map_locs[zone, key] == loc.entity.packed
        previous = self.spawned_locs.remove(loc.coords, loc.layer)
        if previous is not None and previous.id != self.DELETED_LOC_ID:
            self._remove_loc_collision(LocInfo(loc.layer, loc.coords, previous))
        if not exact:
            self.spawned_locs[zone, key] = loc.entity
        self._add_loc_collision(loc)
        self.updates.loc_add(loc)
        return LocRegistryResult.Add.NormalMapLoc if exact else LocRegistryResult.Add.NormalSpawned

    def delete(self, loc: LocInfo) -> LocRegistryResult.Delete.Success | LocRegistryResult.Delete.Failure:
        if loc in self.spawned_locs:
            self.spawned_locs.remove(loc.coords, loc.layer)
            self._remove_loc_collision(loc)
            masked = find_layer(self.map_locs, loc.coords, loc.layer)
            if masked is None:
                self.updates.loc_del(loc)
            else:
                self._add_loc_collision(masked)
                self.updates.loc_add(masked)
            return LocRegistryResult.Delete.NormalSpawned

        if loc not in self.map_locs:
            return LocRegistryResult.Delete.LocNotFound
        zone = ZoneKey.from_coords(loc.coords)
        self.spawned_locs[zone, to_loc_zone_grid_key(loc)] = loc.entity.copy(id=self.DELETED_LOC_ID)
        self._remove_loc_collision(loc)
        self.updates.loc_del(loc)
        return LocRegistryResult.Delete.NormalMapLoc

    def find_type(self, coords: CoordGrid, loc_id: int) -> LocInfo | None:
        return self._find(find_type, coords, loc_id)

    def find_shape(self, coords: CoordGrid, shape: int) -> LocInfo | None:
        return self._find(find_shape, coords, shape)

    def _find(self, lookup, coords, value):
        spawned = lookup(self.spawned_locs, coords, value)
        if spawned is not None:
            return spawned if spawned.id != self.DELETED_LOC_ID else None
        original = lookup(self.map_locs, coords, value)
        if original is None or find_layer(self.spawned_locs, coords, original.layer) is not None:
            return None
        return original

    def find_all(self, zone: ZoneKey) -> Iterator[LocInfo]:
        spawned = self.spawned_locs.get(zone) or {}
        base = zone.to_coords()
        for is_spawned, entries in ((True, spawned), (False, self.map_locs.get(zone) or {})):
            for packed, value in entries.items():
                if not is_spawned and packed in spawned:
                    continue
                entity = LocEntity(value)
                if entity.id == self.DELETED_LOC_ID:
                    continue
                key = LocZoneKey(packed)
                yield LocInfo(key.layer, base.translate(key.x, key.z), entity)

    def _add_loc_collision(self, loc: LocInfo):
        loc_type = self._map_loader.get_loc_type(loc.id)
        if loc_type is not None:
            add_loc(self.collision, loc, loc_type)

    def _remove_loc_collision(self, loc: LocInfo):
        loc_type = self._map_loader.get_loc_type(loc.id)
        if loc_type is not None:
            remove_loc(self.collision, loc, loc_type)
