from dataclasses import dataclass

from engine.game.loc.loc_angle import LocAngle
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_shape import LocShape
from engine.map.coord_grid import CoordGrid
from engine.routefinder.loc.loc_layer_constants import LocLayerConstants


@dataclass(frozen=True, slots=True)
class LocInfo:
    layer: int
    coords: CoordGrid
    entity: LocEntity

    @classmethod
    def from_parts(cls, coords: CoordGrid, id: int, shape: int, angle: int) -> "LocInfo":
        entity = LocEntity.from_parts(id, shape, angle)
        return cls(LocLayerConstants.of(shape), coords, entity)

    @property
    def id(self) -> int:
        return self.entity.id

    @property
    def shape_id(self) -> int:
        return self.entity.shape

    @property
    def angle_id(self) -> int:
        return self.entity.angle

    @property
    def shape(self) -> LocShape:
        return LocShape(self.shape_id)

    @property
    def angle(self) -> LocAngle:
        return LocAngle(self.angle_id)

    def turn_angle(self, rotations: int = 1) -> LocAngle:
        return self.angle.turn(rotations)

    def is_type(self, loc_type) -> bool:
        return loc_type.id == self.id
