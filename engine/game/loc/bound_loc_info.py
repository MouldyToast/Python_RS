# OpenRune-Server: or-cache/src/main/kotlin/org/rsmod/game/loc/BoundLocInfo.kt
from dataclasses import dataclass

from or_cache.types.object_server_type import ObjectServerType
from engine.game.loc.loc_angle import LocAngle
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_shape import LocShape
from engine.map.coord_grid import CoordGrid
from engine.map.util.bounds import Bounds
from engine.routefinder.util.rotations import Rotations


@dataclass(frozen=True, slots=True)
class BoundLocInfo:
    coords: CoordGrid
    entity: LocEntity
    layer: int
    width: int
    length: int
    force_approach_flags: int

    @classmethod
    def from_info(cls, info: LocInfo, width: int, length: int, force_approach_flags: int) -> "BoundLocInfo":
        return cls(info.coords, info.entity, info.layer, width, length, force_approach_flags)

    @classmethod
    def from_type(cls, info: LocInfo, loc_type: ObjectServerType) -> "BoundLocInfo":
        return cls.from_info(info, loc_type.width, loc_type.length,
                             loc_type.force_approach_flags)

    @property
    def id(self) -> int:
        return self.entity.id

    @property
    def shape(self) -> LocShape:
        return LocShape(self.shape_id)

    @property
    def shape_id(self) -> int:
        return self.entity.shape

    @property
    def angle(self) -> LocAngle:
        return LocAngle(self.angle_id)

    @property
    def angle_id(self) -> int:
        return self.entity.angle

    @property
    def x(self) -> int:
        return self.coords.x

    @property
    def z(self) -> int:
        return self.coords.z

    @property
    def level(self) -> int:
        return self.coords.level

    @property
    def adjusted_width(self) -> int:
        return Rotations.rotate(self.angle_id, self.width, self.length)

    @property
    def adjusted_length(self) -> int:
        return Rotations.rotate(self.angle_id, self.length, self.width)

    @property
    def adjusted_centre(self) -> CoordGrid:
        return self.coords.translate(self.adjusted_width // 2, self.adjusted_length // 2)

    def bounds(self) -> Bounds:
        return Bounds.from_coord_grid(self.coords, self.adjusted_width, self.adjusted_length)

    def turn_angle(self, rotations: int = 1) -> LocAngle:
        return self.angle.turn(rotations)

    def is_type(self, loc_type) -> bool:
        return loc_type.id == self.id

    def __str__(self):
        return (f"BoundLocInfo(coords={self.coords}, id={self.id}, shape={self.shape}, angle={self.angle}, "
                f"adjustedWidth={self.adjusted_width}, adjustedLength={self.adjusted_length}, "
                f"width={self.width}, length={self.length}, forceApproachFlags={self.force_approach_flags})")
