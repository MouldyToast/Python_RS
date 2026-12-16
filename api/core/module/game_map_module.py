from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from api.registry.zone.zone_update_map import ZoneUpdateMap
from net.zone_codecs import ZonePartialEnclosedCacheBuffer
from engine.game.area.area_index import AreaIndex
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap


class GameMapModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(CollisionFlagMap, CollisionFlagMap)
        bindings.bind(LocZoneStorage, LocZoneStorage)
        bindings.bind(AreaIndex, AreaIndex)
        bindings.bind(ZonePlayerActivityBitSet, ZonePlayerActivityBitSet)
        bindings.bind(ZonePartialEnclosedCacheBuffer, ZonePartialEnclosedCacheBuffer)
        bindings.bind(ZoneUpdateMap, ZoneUpdateMap)
