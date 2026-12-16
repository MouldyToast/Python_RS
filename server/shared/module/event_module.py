from dataclasses import dataclass

from engine.events.event_bus import EventBus
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap
from engine.module.injector import Provider, inject


class EventModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(EventBus, EventBusProvider)


@inject
@dataclass(frozen=True, slots=True)
class EventBusProvider(Provider[EventBus]):
    unbound: UnboundEventMap
    keyed: KeyedEventMap
    suspend: SuspendEventMap

    def get(self) -> EventBus:
        return EventBus(self.unbound, self.keyed, self.suspend)
