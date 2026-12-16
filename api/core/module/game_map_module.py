from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.routefinder.collision_map import CollisionFlagMap


class GameMapModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(CollisionFlagMap, CollisionFlagMap)
        bindings.bind(LocZoneStorage, LocZoneStorage)
