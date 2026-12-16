# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/Route.kt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

from engine.routefinder.route_coordinates import RouteCoordinates


@dataclass(frozen=True, slots=True)
class Route(Sequence[RouteCoordinates]):
    waypoints: tuple[RouteCoordinates, ...]
    alternative: bool
    success: bool
    FAILED: ClassVar["Route"]

    @property
    def failed(self) -> bool:
        return not self.success

    def __len__(self):
        return len(self.waypoints)

    def __getitem__(self, index):
        return self.waypoints[index]


Route.FAILED = Route((), alternative=False, success=False)
