# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/ui/InterfaceEvents.kt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from engine.events.event import KeyedEvent, UnboundEvent
from engine.game.entity.player.player_event import PlayerEvent

if TYPE_CHECKING:
    from api.player.player import Player


@dataclass(frozen=True, slots=True)
class IfOpenSub(KeyedEvent, PlayerEvent):
    player: "Player"
    interf: int
    target: int
    sub_type: int

    @property
    def id(self) -> int:
        return self.interf


@dataclass(frozen=True, slots=True)
class IfCloseSub(KeyedEvent, PlayerEvent):
    player: "Player"
    interf: int
    from_component: int

    @property
    def id(self) -> int:
        return self.interf


class PlayerInterfaceEvents:
    @dataclass(frozen=True, slots=True)
    class Opened(UnboundEvent, PlayerEvent):
        player: "Player"
        interf: int
        target: int
        sub_type: int

    @dataclass(frozen=True, slots=True)
    class Closed(UnboundEvent, PlayerEvent):
        player: "Player"
        interf: int
        from_component: int
