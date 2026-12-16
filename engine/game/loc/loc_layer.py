from enum import IntEnum

from engine.routefinder.loc.loc_layer_constants import LocLayerConstants


class LocLayer(IntEnum):
    Wall = LocLayerConstants.WALL
    WallDecor = LocLayerConstants.WALL_DECOR
    Ground = LocLayerConstants.GROUND
    GroundDecor = LocLayerConstants.GROUND_DECOR

    @property
    def id(self) -> int:
        return self.value
