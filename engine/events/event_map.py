from functools import partial
from inspect import getmodule, unwrap


def handler_module(action):
    action = unwrap(action)
    while isinstance(action, partial):
        action = unwrap(action.func)
    return getmodule(action)


class EventMap:
    def __init__(self):
        self.events = {}

    def __contains__(self, event_type):
        return event_type in self.events

    def __len__(self):
        return sum(map(len, self.events.values()))


class UnboundEventMap(EventMap):
    def get(self, event_type):
        return self.events.get(event_type)

    def add(self, event_type, action):
        self.events.setdefault(event_type, []).append(action)

    def remove_by_loader(self, loader):
        removed = 0
        for actions in self.events.values():
            before = len(actions)
            actions[:] = [a for a in actions if handler_module(a) is not loader]
            removed += before - len(actions)
        return removed
