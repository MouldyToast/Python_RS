"""World player membership and the activity bits used by the region registry."""
from collections.abc import Iterator

from api.player.player import Player
from api.registry.player.zone_player_map import ZonePlayerMap
from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from engine.events.event_bus import EventBus
from engine.game.entity.player_list import PlayerList
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision_map import CollisionFlagMap


class PlayerRegistry:
    def __init__(self, player_list: PlayerList, collision: CollisionFlagMap,
                 zone_activity: ZonePlayerActivityBitSet, event_bus: EventBus):
        self.player_list = player_list
        self._collision = collision
        self._zone_activity = zone_activity
        self._event_bus = event_bus
        self.zones = ZonePlayerMap()

    def count(self) -> int:
        return self.zones.player_count()

    def change(self, player: Player, previous: ZoneKey, current: ZoneKey) -> None:
        self._zone_del(player, previous)
        self._zone_add(player, current)

    def find_all(self, zone: ZoneKey) -> Iterator[Player]:
        """Include hidden, dying and logging-out players in arrival order."""
        entries = self.zones[zone]
        return iter(()) if entries is None else iter(entries.entries)

    def _zone_del(self, player: Player, zone: ZoneKey) -> None:
        if zone == ZoneKey.NULL:
            return
        entries = self.zones[zone]
        if entries is None:
            return
        entries.remove(player)
        if entries.is_empty():
            self._zone_activity.unflag(zone)

    def _zone_add(self, player: Player, zone: ZoneKey) -> None:
        if zone == ZoneKey.NULL:
            return
        entries = self.zones.get_or_put(zone)
        if player in entries:
            raise RuntimeError(f"Player already registered to zone {zone}")
        entries.add(player)
        if entries.size == 1:
            self._zone_activity.flag(zone)
