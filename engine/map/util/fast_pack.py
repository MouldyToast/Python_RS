"""Packed keys for trusted coordinates, without constructing validated key objects."""
from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


class FastPack:
    @staticmethod
    def zone_key(coords: CoordGrid) -> int:
        return (
            ((coords.x // ZoneGrid.LENGTH & ZoneKey.X_BIT_MASK) << ZoneKey.X_BIT_OFFSET)
            | ((coords.z // ZoneGrid.LENGTH & ZoneKey.Z_BIT_MASK) << ZoneKey.Z_BIT_OFFSET)
            | ((coords.level & ZoneKey.LEVEL_BIT_MASK) << ZoneKey.LEVEL_BIT_OFFSET)
        )

    @staticmethod
    def map_square_key(coords: CoordGrid) -> int:
        return (
            ((coords.x // MapSquareGrid.LENGTH & MapSquareKey.X_BIT_MASK) << MapSquareKey.X_BIT_OFFSET)
            | ((coords.z // MapSquareGrid.LENGTH & MapSquareKey.Z_BIT_MASK) << MapSquareKey.Z_BIT_OFFSET)
        )
