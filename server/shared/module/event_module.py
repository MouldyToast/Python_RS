from engine.events.event_bus import EventBus
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap


class EventModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(EventBus, _event_bus_provider)


def _event_bus_provider(unbound: UnboundEventMap, keyed: KeyedEventMap,
                        suspend: SuspendEventMap) -> EventBus:
    return EventBus(unbound, keyed, suspend)
