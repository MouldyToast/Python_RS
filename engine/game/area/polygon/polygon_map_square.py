from dataclasses import dataclass, field

from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.util.local_map_square_zone import LocalMapSquareZone


@dataclass(slots=True)
class PolygonMapSquare:
    coord_areas: dict[int, set[int]] = field(default_factory=dict)
    zone_areas: dict[int, set[int]] = field(default_factory=dict)
    map_square_areas: list[int] = field(default_factory=list)

    def contains_area(self, area: int, position: MapSquareGrid | LocalMapSquareZone) -> bool:
        areas = self.coord_areas if isinstance(position, MapSquareGrid) else self.zone_areas
        return position.packed in areas.get(area, ())

    def has_map_square_area(self, area: int) -> bool:
        return area in self.map_square_areas

    def has_coord_area(self, area: int) -> bool:
        return area in self.coord_areas

    def has_zone_area(self, area: int) -> bool:
        return area in self.zone_areas
