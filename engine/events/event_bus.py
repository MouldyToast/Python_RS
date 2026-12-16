"""Dispatch through the world's unbound, keyed and suspending event maps."""
from types import GeneratorType

from engine.events.event import KeyedEvent, SuspendEvent, UnboundEvent
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap


class EventBus:
    def __init__(self, unbound=None, keyed=None, suspend=None):
        self.unbound = UnboundEventMap() if unbound is None else unbound
        self.keyed = KeyedEventMap() if keyed is None else keyed
        self.suspend = SuspendEventMap() if suspend is None else suspend

    def subscribe_unbound(self, event_type, action):
        self.unbound.add(event_type, action)

    def publish_unbound(self, event_type, *args, **kwargs):
        actions = self.unbound.get(event_type)
        if actions is None:
            return False
        for action in actions:
            action(*args, **kwargs)
        return True

    def publish_if_heard(self, event_type, create):
        if event_type in self.unbound:
            self.publish(create())

    def subscribe_keyed(self, event_type, key, action):
        if self.keyed.put_if_absent(event_type, key, action) is not None:
            raise ValueError(f"Event already registered: type={event_type!r}, key={key}")

    def subscribe_if_absent(self, event_type, key, action):
        return self.keyed.put_if_absent(event_type, key, action) is None

    def publish(self, event_type, key=None, **kwargs):
        if isinstance(event_type, UnboundEvent):
            return self.publish_unbound(type(event_type), event_type)
        if isinstance(event_type, KeyedEvent):
            action = self.keyed.get(type(event_type), event_type.id)
            if action is None:
                return False
            action(event_type)
            return True

        # Existing tag-based scripts still supply the payload as keyword arguments.
        action = self.keyed.get(event_type, key)
        if action is None:
            return False
        action(**kwargs)
        return True

    def publish_claimable(self, event_type, key, **kwargs):
        action = self.keyed.get(event_type, key)
        return bool(action(**kwargs)) if action is not None else False

    def subscribe_suspend(self, event_type, key, action):
        if self.suspend.put_if_absent(event_type, key, action) is not None:
            raise ValueError(f"Event already registered: type={event_type!r}, key={key}")

    def publish_suspend(self, receiver, event: SuspendEvent):
        action = self.suspend.get(type(event), event.id)
        if action is None:
            return False
        result = action(receiver, event)
        if isinstance(result, GeneratorType):
            yield from result
        return True

    def contains(self, event_type, key):
        return self.suspend.contains(event_type, key)

    def remove_by_loader(self, loader):
        return sum(events.remove_by_loader(loader)
                   for events in (self.unbound, self.keyed, self.suspend))

    @staticmethod
    def compose_long_key(high, low):
        # Kotlin promotes signed Ints to Long before the bitwise OR.
        return (int(high) << 32) | int(low)

    def stats(self):
        return len(self.unbound), len(self.keyed)
