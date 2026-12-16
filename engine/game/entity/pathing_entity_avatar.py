from dataclasses import dataclass

from engine.map.coord_grid import CoordGrid
from engine.map.util.bounds import Bounds


@dataclass(slots=True)
class PathingEntityAvatar:
    size: int
    coords: CoordGrid = CoordGrid.ZERO
    previous_coords: CoordGrid = CoordGrid.ZERO

    @property
    def x(self) -> int:
        return self.coords.x

    @x.setter
    def x(self, value: int):
        self.coords = self.coords.copy(x=value)

    @property
    def z(self) -> int:
        return self.coords.z

    @z.setter
    def z(self, value: int):
        self.coords = self.coords.copy(z=value)

    @property
    def level(self) -> int:
        return self.coords.level

    @level.setter
    def level(self, value: int):
        self.coords = self.coords.copy(level=value)

    def bounds(self) -> Bounds:
        return Bounds.from_coord_grid(self.coords, self.size)

    def distance_to(self, target: Bounds) -> int:
        return self.bounds().distance_to(target)

    def is_within_distance(self, target: Bounds, distance: int) -> bool:
        return self.level == target.level and self.bounds().is_within_distance(target, distance)
