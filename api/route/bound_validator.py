from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.loc.loc_info import LocInfo
from engine.game.obj.obj import Obj
from engine.map.coord_grid import CoordGrid
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.loc.loc_shape_constants import LocShapeConstants
from engine.routefinder.reach import reach_strategy, rectangular_bounds


class BoundValidator:
    def __init__(self, flags: CollisionFlagMap):
        self._flags = flags

    @staticmethod
    def _assert_levels(source: CoordGrid, target: CoordGrid):
        if source.level != target.level:
            raise ValueError(f"Source {source} and target {target} must be on same level")

    def touches(self, source: PathingEntityAvatar,
                target: PathingEntityAvatar | BoundLocInfo | LocInfo | Obj, loc_type=None) -> bool:
        if isinstance(target, LocInfo):
            target = BoundLocInfo.from_type(target, loc_type)
        self._assert_levels(source.coords, target.coords)
        if isinstance(target, PathingEntityAvatar):
            return reach_strategy.reach_exclusive_rectangle(
                self._flags, source.level, source.x, source.z, target.x, target.z,
                source.size, target.size, target.size,
            )
        if isinstance(target, Obj):
            return reach_strategy.reached(
                self._flags, source.level, source.x, source.z, target.x, target.z,
                1, 1, source.size, loc_shape=LocShapeConstants.CENTREPIECE_STRAIGHT,
            )
        return reach_strategy.reached(
            self._flags, source.level, source.x, source.z, target.x, target.z,
            target.width, target.length, source.size, loc_angle=target.angle_id,
            loc_shape=target.shape_id, block_access_flags=target.force_approach_flags,
        )

    def collides(self, source: PathingEntityAvatar,
                 target: PathingEntityAvatar | BoundLocInfo | LocInfo, loc_type=None) -> bool:
        if isinstance(target, LocInfo):
            target = BoundLocInfo.from_type(target, loc_type)
        self._assert_levels(source.coords, target.coords)
        if isinstance(target, PathingEntityAvatar):
            width = length = target.size
        else:
            width, length = target.adjusted_width, target.adjusted_length
        return rectangular_bounds.collides(
            source.x, source.z, target.x, target.z, source.size, source.size, width, length,
        )
