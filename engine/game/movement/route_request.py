# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/movement/RouteRequest.kt
from dataclasses import dataclass
from typing import Self

from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.loc.loc_info import LocInfo
from engine.map.coord_grid import CoordGrid
from or_cache.types.object_server_type import ObjectServerType


class RouteRequest:
    __slots__ = ()
    client_request: bool


@dataclass(frozen=True, slots=True, eq=False)
class RouteRequestPathingEntity(RouteRequest):
    destination: PathingEntityAvatar
    client_request: bool = False


@dataclass(frozen=True, slots=True, eq=False)
class RouteRequestCoord(RouteRequest):
    destination: CoordGrid
    client_request: bool = False


@dataclass(frozen=True, slots=True, eq=False)
class RouteRequestLoc(RouteRequest):
    destination: CoordGrid
    width: int
    length: int
    shape: int
    angle: int
    force_approach_flags: int
    client_request: bool = False

    @classmethod
    def from_info(cls, loc: LocInfo, width: int, length: int, force_approach_flags: int) -> Self:
        return cls(loc.coords, width, length, loc.shape_id, loc.angle_id, force_approach_flags)

    @classmethod
    def from_type(cls, loc: LocInfo, loc_type: ObjectServerType) -> Self:
        return cls.from_info(loc, loc_type.width, loc_type.length, loc_type.force_approach_flags)
