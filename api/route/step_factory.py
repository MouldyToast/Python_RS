# OpenRune-Server: api/route/src/main/kotlin/org/rsmod/api/route/StepFactory.kt
from typing import TYPE_CHECKING

from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.movement.route_request import (
    RouteRequest, RouteRequestCoord, RouteRequestLoc, RouteRequestPathingEntity,
)
from engine.map.coord_grid import CoordGrid
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from engine.routefinder.flag.collision_flag import BLOCK_NPCS
from engine.routefinder.reach.rectangular_bounds import collides
from engine.routefinder.route_finding import RouteFinding
from engine.routefinder.step_validator import StepValidator
from or_cache.types.move_restrict import MoveRestrict

if TYPE_CHECKING:
    from engine.game.npc_world import Npc


class StepFactory:
    def __init__(self, flags: CollisionFlagMap):
        self._validator = StepValidator(flags)

    @staticmethod
    def unvalidated(source: CoordGrid, destination: CoordGrid) -> CoordGrid:
        if source == destination:
            raise ValueError("Source and destination must differ")
        return source.translate(_sign(destination.x - source.x), _sign(destination.z - source.z))

    def validated(self, source: CoordGrid, dest: CoordGrid, size: int = 1, extra_flag: int = 0,
                  collision: CollisionStrategy = CollisionStrategy.Normal, *,
                  avoid: CoordGrid | None = None) -> CoordGrid:
        if source == dest:
            raise ValueError("Source and destination must differ")
        dx, dz = _sign(dest.x - source.x), _sign(dest.z - source.z)
        offsets = ((dx, dz), (dx, 0), (0, dz)) if dx and dz else ((dx, dz),)
        for x, z in offsets:
            if not self._validator.can_travel(source.level, source.x, source.z, x, z,
                                              size, extra_flag, collision):
                continue
            step = source.translate(x, z)
            # Legacy chase and retreat lack live player occupancy until registry admission.
            if avoid is None or not collides(step.x, step.z, avoid.x, avoid.z, size, size, 1, 1):
                return step
        return CoordGrid.NULL

    def validated_npc(self, npc: "Npc", source: CoordGrid, dest: CoordGrid,
                      collision: CollisionStrategy, *, avoid: CoordGrid | None = None) -> CoordGrid:
        if collision is CollisionStrategy.Blocked or npc.move_restrict in (
            MoveRestrict.PassThru, MoveRestrict.NoClip,
        ):
            return self.validated(source, dest, npc.size, 0, collision)
        return self.validated(source, dest, npc.size, BLOCK_NPCS, collision, avoid=avoid)

    def create_path(self, source: CoordGrid, destination: CoordGrid,
                    size: int = 1, extra_flag: int = 0,
                    collision: CollisionStrategy = CollisionStrategy.Normal) -> list[CoordGrid]:
        coords = []
        current = source
        while current != destination and len(coords) < 128 * 128:
            current = self.validated(current, destination, size, extra_flag, collision)
            if current == CoordGrid.NULL:
                break
            coords.append(current)
        return coords

    @staticmethod
    def instant_destination(request: RouteRequest, source: PathingEntityAvatar) -> CoordGrid:
        if isinstance(request, RouteRequestCoord):
            return request.destination
        if isinstance(request, RouteRequestPathingEntity):
            target = request.destination
            width = length = target.size
            angle = 0
        elif isinstance(request, RouteRequestLoc):
            target = request.destination
            width, length, angle = request.width, request.length, request.angle
        else:
            raise TypeError(f"Unsupported route request {request!r}")
        dest = RouteFinding.naive_destination(
            source.x, source.z, source.size, source.size, target.x, target.z, width, length, angle,
        )
        return CoordGrid(dest.packed)


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)
