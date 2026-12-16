from engine.game.map.zone_loc_map import ZoneLocMap


class LocZoneStorage:
    def __init__(self):
        self.map_locs = ZoneLocMap()
        self.spawned_locs = ZoneLocMap()

    def map_loc_count(self) -> int:
        return self.map_locs.loc_count()

    def spawned_loc_count(self) -> int:
        return self.spawned_locs.loc_count()

    def total_loc_count(self) -> int:
        return self.map_loc_count() + self.spawned_loc_count()

    def map_zone_count(self) -> int:
        return self.map_locs.zone_count

    def total_zone_count(self) -> int:
        return self.map_zone_count() + self.spawned_locs.zone_count
