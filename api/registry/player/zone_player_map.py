"""Packed zones retain their lists even after the last player leaves."""
from api.registry.player.zone_player_entry_list import ZonePlayerEntryList
from engine.map.zone.zone_key import ZoneKey


class ZonePlayerMap:
    def __init__(self):
        self._entries: dict[int, ZonePlayerEntryList] = {}

    @property
    def active_zone_count(self) -> int:
        return len(self._entries)

    def player_count(self) -> int:
        return sum(zone.size for zone in self._entries.values())

    def get_or_put(self, key: ZoneKey) -> ZonePlayerEntryList:
        zone = self._entries.get(key.packed)
        if zone is None:
            zone = self._entries[key.packed] = ZonePlayerEntryList()
        return zone

    def __getitem__(self, key: ZoneKey) -> ZonePlayerEntryList | None:
        return self._entries.get(key.packed)
