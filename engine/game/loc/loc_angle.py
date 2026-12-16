from enum import IntEnum

from engine.game.loc.loc_entity import LocEntity
from engine.routefinder.loc.loc_angle_constants import LocAngleConstants


class LocAngle(IntEnum):
    West = LocAngleConstants.WEST
    North = LocAngleConstants.NORTH
    East = LocAngleConstants.EAST
    South = LocAngleConstants.SOUTH

    @property
    def id(self) -> int:
        return self.value

    def turn(self, rotations: int) -> "LocAngle":
        return LocAngle((self.id + rotations) & LocEntity.ANGLE_BIT_MASK)
