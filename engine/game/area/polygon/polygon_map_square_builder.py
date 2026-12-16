"""Promote the Python polygon reader's row-major masks to OpenRune area tiers."""
from engine.game.area.polygon.polygon_map_square import PolygonMapSquare
from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.util.local_map_square_zone import LocalMapSquareZone
from engine.map.zone.zone_grid import ZoneGrid


_SQUARE_LENGTH = MapSquareGrid.LENGTH
_ZONE_LENGTH = ZoneGrid.LENGTH
_FULL_PLANE = (1 << (_SQUARE_LENGTH ** 2)) - 1
_ZONE_MASK = sum(((1 << _ZONE_LENGTH) - 1) << (row * _SQUARE_LENGTH) for row in range(_ZONE_LENGTH))


class PolygonMapSquareBuilder:
    def __init__(self):
        self._coord_areas: dict[int, list[int]] = {}

    def add_plane(self, area: int, level: int, mask: int) -> None:
        if not 0 <= level < CoordGrid.LEVEL_COUNT or not 0 <= mask <= _FULL_PLANE:
            raise ValueError("Invalid polygon plane or tile mask")
        planes = self._coord_areas.setdefault(area, [0] * CoordGrid.LEVEL_COUNT)
        planes[level] |= mask

    def build(self) -> PolygonMapSquare:
        result = PolygonMapSquare()
        for area, planes in self._coord_areas.items():
            if all(mask == _FULL_PLANE for mask in planes):
                result.map_square_areas.append(area)
                continue
            for level, mask in enumerate(planes):
                if not mask:
                    continue
                for x in range(LocalMapSquareZone.LENGTH):
                    for z in range(LocalMapSquareZone.LENGTH):
                        zone = _ZONE_MASK << ((z * _SQUARE_LENGTH + x) * _ZONE_LENGTH)
                        if mask & zone == zone:
                            local = LocalMapSquareZone.from_coords(x, z, level)
                            result.zone_areas.setdefault(area, set()).add(local.packed)
                            mask ^= zone
                while mask:
                    tile = mask & -mask
                    z, x = divmod(tile.bit_length() - 1, _SQUARE_LENGTH)
                    grid = MapSquareGrid.from_coords(x, z, level)
                    result.coord_areas.setdefault(area, set()).add(grid.packed)
                    mask ^= tile
        return result
