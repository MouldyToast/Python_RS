# OpenRune-Server: api/route/src/main/kotlin/org/rsmod/api/route/RayCastFactory.kt
from api.route.ray_cast_validator import validate_endpoints
from engine.map.coord_grid import CoordGrid
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.line_route_finding import LineRouteFinding
from engine.routefinder.ray_cast import RayCast


class RayCastFactory:
    def __init__(self, flags: CollisionFlagMap):
        self._line_path_finder = LineRouteFinding(flags)

    def create_line_of_sight(self, source: CoordGrid, destination: CoordGrid,
                             src_width=1, src_length=1, dest_width=1, dest_length=1, extra_flag=0) -> RayCast:
        validate_endpoints(source, destination, dest_width, dest_length)
        return self._line_path_finder.line_of_sight(
            source.level, source.x, source.z, destination.x, destination.z,
            src_width, src_length, dest_width, dest_length, extra_flag,
        )

    def create_line_of_walk(self, source: CoordGrid, destination: CoordGrid,
                            src_width=1, src_length=1, dest_width=1, dest_length=1, extra_flag=0) -> RayCast:
        validate_endpoints(source, destination, dest_width, dest_length)
        return self._line_path_finder.line_of_walk(
            source.level, source.x, source.z, destination.x, destination.z,
            src_width, src_length, dest_width, dest_length, extra_flag,
        )
