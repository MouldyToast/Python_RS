"""Validate the leading edges swept by a square footprint in one step."""
from enum import IntEnum

from engine.routefinder.collision_flags import (
    BLOCK_WALK, LOC, ROOF,
    BLOCK_WEST, BLOCK_EAST, BLOCK_SOUTH, BLOCK_NORTH,
    BLOCK_SOUTH_WEST, BLOCK_SOUTH_EAST, BLOCK_NORTH_WEST, BLOCK_NORTH_EAST,
    BLOCK_NORTH_AND_SOUTH_EAST, BLOCK_NORTH_AND_SOUTH_WEST,
    BLOCK_NORTH_EAST_AND_WEST, BLOCK_SOUTH_EAST_AND_WEST,
)


class MoveRestrict(IntEnum):
    NORMAL = 0
    BLOCKED = 1
    BLOCKED_NORMAL = 2
    INDOORS = 3
    OUTDOORS = 4
    NO_MOVE = 5
    PASS_THRU = 6
    NO_CLIP = 7


def can_travel(collision, level, x, z, offset_x, offset_z, size=1,
               extra_flag=0, restrict=MoveRestrict.NORMAL):
    """
    Check if a size x size entity at south-west corner (x,z) can move by
    (offset_x, offset_z). Returns True if the step is allowed.
    """
    if restrict == MoveRestrict.NO_MOVE:
        return False

    def can_move(tx, tz, block_flag):
        if restrict == MoveRestrict.NO_CLIP:
            return True
        tile_flag = collision.get(tx, tz, level)
        mask = block_flag | extra_flag
        if restrict == MoveRestrict.NORMAL:
            return not tile_flag & mask
        if restrict == MoveRestrict.BLOCKED:
            return bool(tile_flag & BLOCK_WALK) and not tile_flag & (mask & ~BLOCK_WALK)
        if restrict == MoveRestrict.BLOCKED_NORMAL:
            # Step masks use the low eight wall bits and LOC. Their
            # projectile equivalents are nine bits higher.
            mask = (block_flag & (LOC | 0xff)) << 9
        elif restrict == MoveRestrict.INDOORS:
            return bool(tile_flag & ROOF) and not tile_flag & mask
        elif restrict == MoveRestrict.OUTDOORS:
            mask |= ROOF
        return not tile_flag & mask

    if offset_x == 0 and offset_z == -1:  # south
        return not _blocked_south(can_move, x, z, size)
    elif offset_x == 0 and offset_z == 1:  # north
        return not _blocked_north(can_move, x, z, size)
    elif offset_x == -1 and offset_z == 0:  # west
        return not _blocked_west(can_move, x, z, size)
    elif offset_x == 1 and offset_z == 0:  # east
        return not _blocked_east(can_move, x, z, size)
    elif offset_x == -1 and offset_z == -1:  # south-west
        return not _blocked_south_west(can_move, x, z, size)
    elif offset_x == -1 and offset_z == 1:  # north-west
        return not _blocked_north_west(can_move, x, z, size)
    elif offset_x == 1 and offset_z == -1:  # south-east
        return not _blocked_south_east(can_move, x, z, size)
    elif offset_x == 1 and offset_z == 1:  # north-east
        return not _blocked_north_east(can_move, x, z, size)
    return False


# Each _blocked_* below transcribes the same-named isBlocked* function
# from rsmod StepValidator.kt, size cases 1 / 2 / else in source order.

def _blocked_south(can_move, x, z, size):
    if size == 1:
        return not can_move(x, z - 1, BLOCK_SOUTH)
    if size == 2:
        return (not can_move(x, z - 1, BLOCK_SOUTH_WEST)
                or not can_move(x + 1, z - 1, BLOCK_SOUTH_EAST))
    if (not can_move(x, z - 1, BLOCK_SOUTH_WEST)
            or not can_move(x + size - 1, z - 1, BLOCK_SOUTH_EAST)):
        return True
    for mid_x in range(x + 1, x + size - 1):
        if not can_move(mid_x, z - 1, BLOCK_NORTH_EAST_AND_WEST):
            return True
    return False


def _blocked_north(can_move, x, z, size):
    if size == 1:
        return not can_move(x, z + 1, BLOCK_NORTH)
    if size == 2:
        return (not can_move(x, z + 2, BLOCK_NORTH_WEST)
                or not can_move(x + 1, z + 2, BLOCK_NORTH_EAST))
    if (not can_move(x, z + size, BLOCK_NORTH_WEST)
            or not can_move(x + size - 1, z + size, BLOCK_NORTH_EAST)):
        return True
    for mid_x in range(x + 1, x + size - 1):
        if not can_move(mid_x, z + size, BLOCK_SOUTH_EAST_AND_WEST):
            return True
    return False


def _blocked_west(can_move, x, z, size):
    if size == 1:
        return not can_move(x - 1, z, BLOCK_WEST)
    if size == 2:
        return (not can_move(x - 1, z, BLOCK_SOUTH_WEST)
                or not can_move(x - 1, z + 1, BLOCK_NORTH_WEST))
    if (not can_move(x - 1, z, BLOCK_SOUTH_WEST)
            or not can_move(x - 1, z + size - 1, BLOCK_NORTH_WEST)):
        return True
    for mid_z in range(z + 1, z + size - 1):
        if not can_move(x - 1, mid_z, BLOCK_NORTH_AND_SOUTH_EAST):
            return True
    return False


def _blocked_east(can_move, x, z, size):
    if size == 1:
        return not can_move(x + 1, z, BLOCK_EAST)
    if size == 2:
        return (not can_move(x + 2, z, BLOCK_SOUTH_EAST)
                or not can_move(x + 2, z + 1, BLOCK_NORTH_EAST))
    if (not can_move(x + size, z, BLOCK_SOUTH_EAST)
            or not can_move(x + size, z + size - 1, BLOCK_NORTH_EAST)):
        return True
    for mid_z in range(z + 1, z + size - 1):
        if not can_move(x + size, mid_z, BLOCK_NORTH_AND_SOUTH_WEST):
            return True
    return False


def _blocked_south_west(can_move, x, z, size):
    if size == 1:
        return (not can_move(x - 1, z - 1, BLOCK_SOUTH_WEST)
                or not can_move(x - 1, z, BLOCK_WEST)
                or not can_move(x, z - 1, BLOCK_SOUTH))
    if size == 2:
        return (not can_move(x - 1, z, BLOCK_NORTH_AND_SOUTH_EAST)
                or not can_move(x - 1, z - 1, BLOCK_SOUTH_WEST)
                or not can_move(x, z - 1, BLOCK_NORTH_EAST_AND_WEST))
    if not can_move(x - 1, z - 1, BLOCK_SOUTH_WEST):
        return True
    for mid in range(1, size):
        if (not can_move(x - 1, z + mid - 1, BLOCK_NORTH_AND_SOUTH_EAST)
                or not can_move(x + mid - 1, z - 1,
                                BLOCK_NORTH_EAST_AND_WEST)):
            return True
    return False


def _blocked_north_west(can_move, x, z, size):
    if size == 1:
        return (not can_move(x - 1, z + 1, BLOCK_NORTH_WEST)
                or not can_move(x - 1, z, BLOCK_WEST)
                or not can_move(x, z + 1, BLOCK_NORTH))
    if size == 2:
        return (not can_move(x - 1, z + 1, BLOCK_NORTH_AND_SOUTH_EAST)
                or not can_move(x - 1, z + 2, BLOCK_NORTH_WEST)
                or not can_move(x, z + 2, BLOCK_SOUTH_EAST_AND_WEST))
    if not can_move(x - 1, z + size, BLOCK_NORTH_WEST):
        return True
    for mid in range(1, size):
        if (not can_move(x - 1, z + mid, BLOCK_NORTH_AND_SOUTH_EAST)
                or not can_move(x + mid - 1, z + size,
                                BLOCK_SOUTH_EAST_AND_WEST)):
            return True
    return False


def _blocked_south_east(can_move, x, z, size):
    if size == 1:
        return (not can_move(x + 1, z - 1, BLOCK_SOUTH_EAST)
                or not can_move(x + 1, z, BLOCK_EAST)
                or not can_move(x, z - 1, BLOCK_SOUTH))
    if size == 2:
        return (not can_move(x + 1, z - 1, BLOCK_NORTH_EAST_AND_WEST)
                or not can_move(x + 2, z - 1, BLOCK_SOUTH_EAST)
                or not can_move(x + 2, z, BLOCK_NORTH_AND_SOUTH_WEST))
    if not can_move(x + size, z - 1, BLOCK_SOUTH_EAST):
        return True
    for mid in range(1, size):
        if (not can_move(x + size, z + mid - 1, BLOCK_NORTH_AND_SOUTH_WEST)
                or not can_move(x + mid, z - 1,
                                BLOCK_NORTH_EAST_AND_WEST)):
            return True
    return False


def _blocked_north_east(can_move, x, z, size):
    if size == 1:
        return (not can_move(x + 1, z + 1, BLOCK_NORTH_EAST)
                or not can_move(x + 1, z, BLOCK_EAST)
                or not can_move(x, z + 1, BLOCK_NORTH))
    if size == 2:
        return (not can_move(x + 1, z + 2, BLOCK_SOUTH_EAST_AND_WEST)
                or not can_move(x + 2, z + 2, BLOCK_NORTH_EAST)
                or not can_move(x + 2, z + 1, BLOCK_NORTH_AND_SOUTH_WEST))
    if not can_move(x + size, z + size, BLOCK_NORTH_EAST):
        return True
    for mid in range(1, size):
        if (not can_move(x + mid, z + size, BLOCK_SOUTH_EAST_AND_WEST)
                or not can_move(x + size, z + mid,
                                BLOCK_NORTH_AND_SOUTH_WEST)):
            return True
    return False
