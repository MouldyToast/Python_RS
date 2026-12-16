# OpenRune-Server: api/route/src/main/kotlin/org/rsmod/api/route/RouteFactory.kt
from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.movement.route_request import (
    RouteRequest, RouteRequestCoord, RouteRequestLoc, RouteRequestPathingEntity,
)
from engine.map.coord_grid import CoordGrid
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from engine.routefinder.route import Route
from engine.routefinder.route_finding import RouteFinding


class RouteFactory:
    RECTANGLE_EXCLUSIVE_STRATEGY = -2

    def __init__(self, flags: CollisionFlagMap):
        self._route_finding = RouteFinding(flags)

    def create(self, source: PathingEntityAvatar,
               request: RouteRequest | CoordGrid | PathingEntityAvatar,
               collision: CollisionStrategy = CollisionStrategy.Normal) -> Route:
        # The standalone BFS allocates its search buffers per call.
        if isinstance(request, (RouteRequestCoord, RouteRequestPathingEntity)):
            request = request.destination
        width = length = 1
        shape, angle, flags = -1, 0, 0
        if isinstance(request, RouteRequestLoc):
            dest = request.destination
            width, length = request.width, request.length
            shape, angle, flags = request.shape, request.angle, request.force_approach_flags
        elif isinstance(request, PathingEntityAvatar):
            dest = request.coords
            width = length = request.size
            shape = self.RECTANGLE_EXCLUSIVE_STRATEGY
        elif isinstance(request, CoordGrid):
            dest = request
        else:
            raise TypeError(f"Unsupported route destination {request!r}")
        return self._route_finding.find_route(
            source.level, source.x, source.z, dest.x, dest.z, src_size=source.size,
            dest_width=width, dest_length=length, loc_shape=shape, loc_angle=angle,
            block_access_flags=flags, collision=collision,
        )
