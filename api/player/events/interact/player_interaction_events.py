# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/events/interact/PlayerInteractionEvents.kt
from dataclasses import dataclass

from api.player.player import Player
from engine.events.event import UnboundEvent
from engine.events.event_bus import EventBus
from engine.game.entity.player.player_event import PlayerEvent
from engine.game.loc.bound_loc_info import BoundLocInfo
from or_cache.types.object_server_type import ObjectServerType


class ObservedTarget:
    @dataclass(frozen=True, slots=True)
    class Loc:
        loc: BoundLocInfo
        type: ObjectServerType


class ObservedAction:
    @dataclass(frozen=True, slots=True)
    class Option:
        slot: int


@dataclass(frozen=True, slots=True)
class PlayerInteractionEvent(UnboundEvent, PlayerEvent):
    player: Player
    target: ObservedTarget.Loc
    action: ObservedAction.Option


@dataclass(frozen=True, slots=True)
class PlayerInteractionFinishedEvent(UnboundEvent, PlayerEvent):
    player: Player
    started: PlayerInteractionEvent
    completed: bool


def observe_interaction(bus: EventBus, event, block):
    if PlayerInteractionEvent not in bus.unbound and PlayerInteractionFinishedEvent not in bus.unbound:
        yield from block()
        return
    started = event()
    bus.publish(started)
    completed = False
    try:
        yield from block()
        completed = True
    finally:
        bus.publish(PlayerInteractionFinishedEvent(started.player, started, completed))
