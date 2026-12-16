from collections import defaultdict

from api.registry.zone.zone_update_list import ZoneUpdateList
from api.registry.zone.zone_update_transformer import ZoneUpdateTransformer
from engine.game.loc.loc_info import LocInfo
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey
from net.zone_codecs import ZoneProt


class ZoneUpdateMap:
    def __init__(self):
        self.updated_zones: dict[int, ZoneUpdateList] = defaultdict(ZoneUpdateList)

    def clear(self):
        self.updated_zones.clear()

    def loc_add(self, loc: LocInfo):
        self._queue(loc.coords, ZoneUpdateTransformer.to_loc_add_change_prot(loc))

    def loc_del(self, loc: LocInfo):
        self._queue(loc.coords, ZoneUpdateTransformer.to_loc_del_prot(loc))

    def loc_anim(self, loc: LocInfo, seq: int):
        self._queue(loc.coords, ZoneUpdateTransformer.to_loc_anim(loc, seq))

    def _queue(self, coords: CoordGrid, update: ZoneProt):
        self.updated_zones[ZoneKey.from_coords(coords).packed] += update

    def get(self, zone: ZoneKey | int) -> ZoneUpdateList | None:
        return self.updated_zones.get(zone.packed if isinstance(zone, ZoneKey) else zone)
