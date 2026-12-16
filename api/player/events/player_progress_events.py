"""Player progress notifications shared by all interested scripts."""
from dataclasses import dataclass

from api.player.player import Player
from engine.events.event import UnboundEvent
from engine.game.entity.player.player_event import PlayerEvent


class PlayerLevelEvents:
    @dataclass(frozen=True, slots=True)
    class Advanced(UnboundEvent, PlayerEvent):
        player: Player
        stat: int
        previous_level: int
        level: int

    @dataclass(frozen=True, slots=True)
    class CombatAdvanced(UnboundEvent, PlayerEvent):
        player: Player
        level: int

    @dataclass(frozen=True, slots=True)
    class StatChanged(UnboundEvent, PlayerEvent):
        player: Player
        stat: int


class PlayerAreaEvents:
    @dataclass(frozen=True, slots=True)
    class Entered(UnboundEvent, PlayerEvent):
        player: Player
        area: int

    @dataclass(frozen=True, slots=True)
    class Exited(UnboundEvent, PlayerEvent):
        player: Player
        area: int
