"""World player membership and the activity bits used by the region registry."""
from collections.abc import Callable, Iterator

from api.player.player import Player
from api.registry.player.player_registry_result import PlayerRegistryResult as Result
from api.registry.player.zone_player_map import ZonePlayerMap
from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from engine.events.event_bus import EventBus
from engine.game.entity.player.session_state_event import SessionStateEvent
from engine.game.entity.player_list import PlayerList
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap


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

    def add(self, player: Player):
        slot = player.slot_id
        if slot == player.INVALID_SLOT:
            return Result.Add.NoAvailableSlot
        if self.player_list[slot] is not None:
            return Result.Add.ListSlotMismatch(self.player_list[slot])
        self.player_list[slot] = player
        player.assign_uid()
        self._event_bus.publish(SessionStateEvent.Initialize(player))
        return Result.Add.Success

    def delete(self, player: Player):
        slot = player.slot_id
        if slot == player.INVALID_SLOT:
            return Result.Delete.UnexpectedSlot
        if self.player_list[slot] is not player:
            return Result.Delete.ListSlotMismatch(self.player_list[slot])
        self.player_list.remove(slot)
        self._event_bus.publish(SessionStateEvent.Delete(player))
        player.remove_block_walk_collision(self._collision, player.coords)
        self._zone_del(player, ZoneKey.from_coords(player.coords))
        player.slot_id = player.INVALID_SLOT
        player.clear_uid()
        player.destroy()
        return Result.Delete.Success

    def hide(self, player: Player) -> None:
        player.remove_block_walk_collision(self._collision, player.coords)
        player.hidden = True

    def reveal(self, player: Player) -> None:
        player.add_block_walk_collision(self._collision, player.coords)
        player.hidden = False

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

    def next_free_slot(self) -> int | None:
        return self.player_list.next_free_slot()

    def is_online(self, user_id: int) -> bool:
        return any(player.user_id == user_id for player in self.player_list)

    def find_online_by_character_id(self, character_id: int) -> Player | None:
        if character_id <= 0:
            return None
        return next((p for p in self.player_list if p.character_id == character_id), None)

    def for_each_online(self, action: Callable[[Player], None]) -> None:
        for player in self.player_list:
            action(player)
