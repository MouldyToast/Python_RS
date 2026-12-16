# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/movement/RouteDestination.kt
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Self

from engine.map.coord_grid import CoordGrid


@dataclass(slots=True)
class RouteDestination:
    _waypoints: deque[CoordGrid] = field(default_factory=deque)

    @property
    def size(self) -> int:
        return len(self._waypoints)

    def add(self, coord: CoordGrid) -> None:
        self._waypoints.append(coord)

    def add_all(self, coords: Iterable[CoordGrid]) -> None:
        self._waypoints.extend(coords)

    def clear(self) -> None:
        self._waypoints.clear()

    def peek_first(self) -> CoordGrid | None:
        return self._waypoints[0] if self._waypoints else None

    def poll_first(self) -> CoordGrid | None:
        return self._waypoints.popleft() if self._waypoints else None

    def peek_last(self) -> CoordGrid | None:
        return self._waypoints[-1] if self._waypoints else None

    def last_or_null(self) -> CoordGrid | None:
        return self.peek_last()

    def is_empty(self) -> bool:
        return not self._waypoints

    def is_not_empty(self) -> bool:
        return bool(self._waypoints)

    def to_list(self) -> list[CoordGrid]:
        return list(self._waypoints)

    def __iadd__(self, coords: CoordGrid | Iterable[CoordGrid]) -> Self:
        if isinstance(coords, CoordGrid):
            self.add(coords)
        else:
            self.add_all(coords)
        return self
