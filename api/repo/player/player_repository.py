"""Player visibility and ordered lookups within a world."""
from collections.abc import Iterator

from api.player.player import Player
from api.registry.player.player_registry import PlayerRegistry
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey


class PlayerRepository:
    def __init__(self, registry: PlayerRegistry):
        self._registry = registry

    def hide(self, player: Player) -> None:
        self._registry.hide(player)

    def reveal(self, player: Player) -> None:
        self._registry.reveal(player)

    def find_all(self, zone: ZoneKey | CoordGrid, zone_radius: int | None = None) -> Iterator[Player]:
        if isinstance(zone, CoordGrid):
            if zone_radius is not None:
                raise TypeError("A zone radius requires a ZoneKey")
            occupants = self._registry.find_all(ZoneKey.from_coords(zone))
            return (player for player in occupants if player.coords == zone)
        if zone_radius is None:
            return self._registry.find_all(zone)
        offsets = range(-zone_radius, zone_radius + 1)
        return (player for x in offsets for z in offsets
                for player in self._registry.find_all(zone.translate(x, z)))
