"""Existing click and combat callers pending their route request migration."""
from engine.routefinder.flag.block_access_flag import BlockAccessFlag
from engine.routefinder.reach import reach_strategy
from engine.routefinder.util.rotations import Rotations


class _NullCollision:
    """Stands in for collision=None callers (boot edge / unloaded
    world) — preserves the None-tolerance of the pre-#22 private
    copies: every wall bit reads clear."""
    @staticmethod
    def get(x, z, level):
        return 0


_NULL_COLLISION = _NullCollision()


def melee_reached(collision, level, src_x, src_z, src_size,
                  dest_x, dest_z, dest_size):
    """Use the exclusive rectangle rule for scalar combat callers."""
    if collision is None:
        collision = _NULL_COLLISION
    return reach_strategy.reach_exclusive_rectangle(
        collision, level, src_x, src_z, dest_x, dest_z, src_size, dest_size, dest_size
    )


def reached(collision, level, src_x, src_z, dest_x, dest_z,
            dest_width, dest_length, src_size,
            loc_angle=0, loc_shape=-1, block_access_flags=0):
    # Existing gate scripts restrict wall ends while the closed leaf is present.
    # OpenRune passes forceApproachFlags only to rectangle strategies.
    if loc_shape in (0, 1, 2, 3, 9) and block_access_flags:
        access = Rotations.rotate(loc_angle, block_access_flags)
        if ((src_x + src_size <= dest_x and access & BlockAccessFlag.WEST)
                or (src_x > dest_x and access & BlockAccessFlag.EAST)
                or (src_z + src_size <= dest_z and access & BlockAccessFlag.SOUTH)
                or (src_z > dest_z and access & BlockAccessFlag.NORTH)):
            return False
    return reach_strategy.reached(
        collision, level, src_x, src_z, dest_x, dest_z, dest_width, dest_length,
        src_size, loc_angle, loc_shape, block_access_flags,
    )
