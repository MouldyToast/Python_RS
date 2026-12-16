"""Direct membership checks for normal and copied regions."""
from api.registry.region.region_registry import RegionRegistry
from engine.game.area.area_index import AreaIndex
from engine.map.area.area_symbols import area_id
from engine.map.coord_grid import CoordGrid


class AreaChecker:
    def __init__(self, regions: RegionRegistry, area_index: AreaIndex):
        self._regions = regions
        self._area_index = area_index
        self._area_buffer: list[int] = []
        self._visited: set[int] = set()

    def in_area(self, area: str, coords: CoordGrid) -> bool:
        self._area_buffer.clear()
        self._visited.clear()
        target = area_id(area)
        if RegionRegistry.in_working_area(coords):
            coords = self._regions.normalize_coords(coords)
        self._area_index.put_areas(coords, self._area_buffer)
        if self._area_index.is_excluded_by(target, self._area_buffer):
            return False
        return any(self._contains(found, target) for found in self._area_buffer)

    def _contains(self, current: int, target: int) -> bool:
        pending = [current]
        while pending:
            current = pending.pop()
            if current == target:
                return True
            if current in self._visited:
                continue
            self._visited.add(current)
            parents = self._area_index.get_parents(current)
            if parents:
                pending.extend(reversed(parents))
        return False
