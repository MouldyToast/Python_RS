"""Scenery queries on a single packed map, before spawn precedence is applied."""
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_zone_key import LocZoneKey
from engine.game.map.zone_loc_map import ZoneLocMap
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.loc.loc_layer_constants import LocLayerConstants


def to_loc_zone_grid_key(loc: LocInfo) -> LocZoneKey:
    return LocZoneKey.from_grid(ZoneGrid.from_coords(loc.coords), loc.layer)


def find_layer(locs: ZoneLocMap, coords: CoordGrid, layer: int) -> LocInfo | None:
    entity = locs.get_entity(coords, layer)
    return LocInfo(layer, coords, entity) if entity is not None else None


def find_shape(locs: ZoneLocMap, coords: CoordGrid, shape: int) -> LocInfo | None:
    loc = find_layer(locs, coords, LocLayerConstants.of(shape))
    return loc if loc is not None and loc.shape_id == shape else None


def find_type(locs: ZoneLocMap, coords: CoordGrid, loc_id: int) -> LocInfo | None:
    zone = ZoneKey.from_coords(coords)
    entries = locs.get(zone)
    if not entries:
        return None
    grid = ZoneGrid.from_coords(coords)
    for packed, value in entries.items():
        if value & LocEntity.ID_BIT_MASK != loc_id:
            continue
        key = LocZoneKey(packed)
        if key.x == grid.x and key.z == grid.z:
            return LocInfo(key.layer, coords, LocEntity(value))
    return None
