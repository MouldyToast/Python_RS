from api.player_output.private_locs import loc_add_change_packet
from api.registry.zone.zone_update_list import ZoneUpdateList
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.map.zone.zone_grid import ZoneGrid
from net.zone_codecs import ZoneProt, loc_anim, loc_del


class ZoneUpdateTransformer:
    @staticmethod
    def collect_enclosed_prot_list(updates: ZoneUpdateList) -> list[ZoneProt]:
        return updates.prot_list

    @classmethod
    def to_persistent_loc_change(cls, loc: LocInfo) -> ZoneProt:
        if loc.id == LocEntity.NULL.id:
            return cls.to_loc_del_prot(loc)
        return cls.to_loc_add_change_prot(loc)

    @staticmethod
    def to_loc_add_change_prot(loc: LocInfo) -> ZoneProt:
        return loc_add_change_packet(loc.coords, loc.id, loc.shape_id, loc.angle_id)

    @staticmethod
    def to_loc_del_prot(loc: LocInfo) -> ZoneProt:
        zone = ZoneGrid.from_coords(loc.coords)
        return ZoneProt(*loc_del(zone.x, zone.z, loc.shape_id, loc.angle_id))

    @staticmethod
    def to_loc_anim(loc: LocInfo, seq: int) -> ZoneProt:
        zone = ZoneGrid.from_coords(loc.coords)
        return ZoneProt(*loc_anim(zone.x, zone.z, loc.shape_id, loc.angle_id, seq))
