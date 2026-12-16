# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/ui/collection/ComponentEventMap.kt
from typing import NamedTuple


class Event(NamedTuple):
    component: int
    start: int
    end: int
    events: int


class ComponentEventMap:
    """Keep ranges in packet order. The last matching range wins, including zero."""

    def __init__(self):
        self.interfaces: dict[int, list[Event]] = {}

    def add(self, group: int, child: int, start: int, end: int, mask: int) -> None:
        event = Event(child, start, (1 << 31) - 1 if end == -1 else end, mask)
        self.interfaces.setdefault(group, []).append(event)

    def get(self, group: int, child: int, slot: int) -> Event | None:
        for event in reversed(self.interfaces.get(group, ())):
            if event.component == child and event.start <= slot <= event.end:
                return event
        return None

    def clear(self, group: int) -> None:
        self.interfaces.pop(group, None)

    def clear_all(self) -> None:
        self.interfaces.clear()

    def __contains__(self, group: int) -> bool:
        return group in self.interfaces
