from dataclasses import dataclass, field

from engine.game.area.polygon.polygon_map_square import PolygonMapSquare


@dataclass(slots=True)
class MapAreaDefinition:
    map_square_areas: list[int] = field(default_factory=list)
    zone_areas: dict[int, list[int]] = field(default_factory=dict)
    coord_areas: dict[int, list[int]] = field(default_factory=dict)
    includes: dict[int, set[int]] = field(default_factory=dict)
    excludes: dict[int, set[int]] = field(default_factory=dict)

    @classmethod
    def from_polygon(cls, polygon: PolygonMapSquare, includes: dict[int, set[int]],
                     excludes: dict[int, set[int]]) -> "MapAreaDefinition":
        result = cls(map_square_areas=polygon.map_square_areas.copy())
        for areas, target in ((polygon.zone_areas, result.zone_areas),
                              (polygon.coord_areas, result.coord_areas)):
            for area, positions in areas.items():
                for position in sorted(positions):
                    target.setdefault(position, []).append(area)
        for area in polygon.map_square_areas:
            if area in includes:
                result.includes[area] = includes[area].copy()
            if area in excludes:
                result.excludes[area] = excludes[area].copy()
        return result
