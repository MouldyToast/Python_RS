from engine.game.area.area_index import AreaIndex
from engine.map.area.map_area_definition import MapAreaDefinition
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.util.local_map_square_zone import LocalMapSquareZone
from engine.map.zone.zone_key import ZoneKey


class MapAreaDefinitions:
    @staticmethod
    def put_areas(index: AreaIndex, square: MapSquareKey, area_def: MapAreaDefinition) -> None:
        base = square.to_coords(0)
        for area, children in area_def.includes.items():
            index.register_includes(area, children)
        for area, exclusions in area_def.excludes.items():
            index.register_excludes(area, exclusions)
        if area_def.map_square_areas:
            index.register_all(square, area_def.map_square_areas)
        for packed, areas in area_def.zone_areas.items():
            zone_base = LocalMapSquareZone(packed).to_coords(base.x, base.z)
            index.register_all(ZoneKey.from_coords(zone_base), areas)
        for packed, areas in area_def.coord_areas.items():
            index.register_all(base.translate(*MapSquareGrid(packed)), areas)
