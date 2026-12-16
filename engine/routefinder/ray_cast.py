# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/RayCast.kt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

from engine.routefinder.route_coordinates import RouteCoordinates


@dataclass(frozen=True, slots=True)
class RayCast(Sequence[RouteCoordinates]):
    coordinates: tuple[RouteCoordinates, ...]
    alternative: bool
    success: bool
    FAILED: ClassVar["RayCast"]
    SUCCESS_NOCOORDS: ClassVar["RayCast"]

    def __len__(self):
        return len(self.coordinates)

    def __getitem__(self, index):
        return self.coordinates[index]


RayCast.FAILED = RayCast((), alternative=False, success=False)
RayCast.SUCCESS_NOCOORDS = RayCast((), alternative=False, success=True)
