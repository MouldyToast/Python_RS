"""One packed scenery entity per zone, local tile and scenery layer."""
from collections.abc import Iterator

from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_zone_key import LocZoneKey
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


class ZoneLocMap:
    def __init__(self):
        self._entries: dict[int, dict[int, int]] = {}

    @property
    def zone_count(self) -> int:
        return len(self._entries)

    def loc_count(self) -> int:
        return sum(map(len, self._entries.values()))

    def get_or_put(self, zone: ZoneKey) -> dict[int, int]:
        return self._entries.setdefault(zone.packed, {})

    def get(self, zone: ZoneKey) -> dict[int, int] | None:
        return self._entries.get(zone.packed)

    def __setitem__(self, keys: tuple[ZoneKey, LocZoneKey], entity: LocEntity):
        zone, key = keys
        self.get_or_put(zone)[key.packed] = entity.packed

    def __getitem__(self, keys: tuple[ZoneKey, LocZoneKey]) -> int | None:
        zone, key = keys
        entries = self.get(zone)
        return entries.get(key.packed) if entries else None

    def __contains__(self, loc: LocInfo) -> bool:
        key = LocZoneKey.from_grid(ZoneGrid.from_coords(loc.coords), loc.layer)
        return self[ZoneKey.from_coords(loc.coords), key] == loc.entity.packed

    def find_layer(self, coords: CoordGrid, layer: int) -> LocInfo | None:
        key = LocZoneKey.from_grid(ZoneGrid.from_coords(coords), layer)
        value = self[ZoneKey.from_coords(coords), key]
        return LocInfo(layer, coords, LocEntity(value)) if value is not None else None

    def put(self, loc: LocInfo):
        key = LocZoneKey.from_grid(ZoneGrid.from_coords(loc.coords), loc.layer)
        self[ZoneKey.from_coords(loc.coords), key] = loc.entity

    def remove(self, coords: CoordGrid, layer: int) -> LocEntity | None:
        zone = ZoneKey.from_coords(coords)
        entries = self.get(zone)
        if not entries:
            return None
        key = LocZoneKey.from_grid(ZoneGrid.from_coords(coords), layer)
        packed = entries.pop(key.packed, None)
        if not entries:
            self.clear_zone(zone)
        return LocEntity(packed) if packed is not None else None

    def clear_zone(self, zone: ZoneKey):
        self._entries.pop(zone.packed, None)

    def clear_rect(self, x0: int, z0: int, x1: int, z1: int):
        for packed, entries in tuple(self._entries.items()):
            zone = ZoneKey(packed)
            base = zone.to_coords()
            if (base.x >= x1 or base.x + ZoneGrid.LENGTH <= x0 or
                    base.z >= z1 or base.z + ZoneGrid.LENGTH <= z0):
                continue
            for slot in tuple(entries):
                key = LocZoneKey(slot)
                if x0 <= base.x + key.x < x1 and z0 <= base.z + key.z < z1:
                    del entries[slot]
            if not entries:
                self.clear_zone(zone)

    def for_each_loc(self) -> Iterator[tuple[ZoneKey, LocZoneKey, LocEntity]]:
        for packed, entries in self._entries.items():
            zone = ZoneKey(packed)
            for key, entity in entries.items():
                yield zone, LocZoneKey(key), LocEntity(entity)
