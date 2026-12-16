from dataclasses import dataclass
from typing import TYPE_CHECKING

from engine.events.event import KeyedEvent, UnboundEvent
from engine.game.entity.player.player_event import PlayerEvent

if TYPE_CHECKING:
    from api.player.player import Player


class SessionStateEvent:
    @dataclass(frozen=True, slots=True)
    class PrepareLogin(UnboundEvent, PlayerEvent):
        player: "Player"

    @dataclass(frozen=True, slots=True)
    class Initialize(UnboundEvent, PlayerEvent):
        player: "Player"

    @dataclass(frozen=True, slots=True)
    class Login(UnboundEvent, PlayerEvent):
        player: "Player"

    @dataclass(frozen=True, slots=True)
    class EngineLogin(KeyedEvent, PlayerEvent):
        player: "Player"
        id: int = 0

    @dataclass(frozen=True, slots=True)
    class Logout(UnboundEvent, PlayerEvent):
        player: "Player"

    @dataclass(frozen=True, slots=True)
    class Delete(UnboundEvent, PlayerEvent):
        player: "Player"
