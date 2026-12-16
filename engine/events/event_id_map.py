from engine.events.event_map import EventMap, handler_module


class EventIdMap(EventMap):
    def contains(self, event_type, key):
        return int(key) in self.events.get(event_type, ())

    def get(self, event_type, key):
        handlers = self.events.get(event_type)
        return handlers.get(int(key)) if handlers is not None else None

    def put_if_absent(self, event_type, key, action):
        handlers = self.events.setdefault(event_type, {})
        key = int(key)
        if key in handlers:
            return handlers[key]
        handlers[key] = action
        return None

    def remove_by_loader(self, loader):
        removed = 0
        for handlers in self.events.values():
            keys = [k for k, a in handlers.items() if handler_module(a) is loader]
            for key in keys:
                del handlers[key]
            removed += len(keys)
        return removed


class KeyedEventMap(EventIdMap):
    """One synchronous action per event type and id."""


class SuspendEventMap(EventIdMap):
    """One receiver action per event type and id."""
