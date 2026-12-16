# OpenRune-Server: api/route/src/main/kotlin/org/rsmod/api/route/RayCastValidator.kt
from engine.map.coord_grid import CoordGrid
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.line_validator import LineValidator


def validate_endpoints(source: CoordGrid, destination: CoordGrid, width: int, length: int) -> None:
    if source.level != destination.level:
        raise ValueError("Source and destination must be on the same level")
    if width <= 0 or length <= 0:
        raise ValueError("Destination dimensions must be positive")


class RayCastValidator:
    def __init__(self, flags: CollisionFlagMap):
        self._line_validator = LineValidator(flags)

    def has_line_of_sight(self, source: CoordGrid, destination: CoordGrid,
                          src_width=1, src_length=1, dest_width=1, dest_length=1, extra_flag=0) -> bool:
        validate_endpoints(source, destination, dest_width, dest_length)
        return self._line_validator.has_line_of_sight(
            source.level, source.x, source.z, destination.x, destination.z,
            src_width, src_length, dest_width, dest_length, extra_flag,
        )

    def has_line_of_walk(self, source: CoordGrid, destination: CoordGrid,
                         src_width=1, src_length=1, dest_width=1, dest_length=1, extra_flag=0) -> bool:
        validate_endpoints(source, destination, dest_width, dest_length)
        return self._line_validator.has_line_of_walk(
            source.level, source.x, source.z, destination.x, destination.z,
            src_width, src_length, dest_width, dest_length, extra_flag,
        )
