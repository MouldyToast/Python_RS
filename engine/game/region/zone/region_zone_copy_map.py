from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.map.zone.zone_key import ZoneKey


class RegionZoneCopyMap:
    def __init__(self):
        self.backing: dict[int, int] = {}

    def __getitem__(self, zone: ZoneKey) -> RegionZoneCopy:
        return RegionZoneCopy(self.backing.get(zone.packed, RegionZoneCopy.NULL.packed))

    def __setitem__(self, zone: ZoneKey, copy: RegionZoneCopy):
        self.backing[zone.packed] = copy.packed

    def __contains__(self, zone: ZoneKey) -> bool:
        return zone.packed in self.backing

    def remove(self, zone: ZoneKey) -> bool:
        return self.backing.pop(zone.packed, None) is not None

    def translate(self, base: ZoneKey) -> "RegionZoneCopyMap":
        translated = RegionZoneCopyMap()
        for key, value in self.backing.items():
            zone = ZoneKey(key).translate(base.x, base.z)
            translated[zone] = RegionZoneCopy(value)
        return translated
