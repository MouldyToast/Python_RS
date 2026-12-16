"""Marker for events belonging to an individual player."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.player.player import Player


class PlayerEvent:
    __slots__ = ()
    player: "Player"
