# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/StepValidator.kt
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from engine.routefinder.flag.collision_flag import (
    route_blocker,
    BLOCK_WEST, BLOCK_EAST, BLOCK_SOUTH, BLOCK_NORTH,
    BLOCK_SOUTH_WEST, BLOCK_SOUTH_EAST, BLOCK_NORTH_WEST, BLOCK_NORTH_EAST,
    BLOCK_NORTH_AND_SOUTH_EAST, BLOCK_NORTH_AND_SOUTH_WEST,
    BLOCK_NORTH_EAST_AND_WEST, BLOCK_SOUTH_EAST_AND_WEST,
)


class StepValidator:
    def __init__(self, flags: CollisionFlagMap, *, use_route_blocker_flags: bool = False):
        self._flags = flags
        self._route_blockers = use_route_blocker_flags

    def can_travel(self, level: int, x: int, z: int, offset_x: int, offset_z: int,
                   size: int = 1, extra_flag: int = 0,
                   collision: CollisionStrategy = CollisionStrategy.Normal) -> bool:
        def can_move(tx, tz, block_flag):
            if self._route_blockers:
                block_flag = route_blocker(block_flag)
            return collision.can_move(self._flags.get(tx, tz, level), block_flag | extra_flag)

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
        raise ValueError(f"Invalid step tile offset: {offset_x}, {offset_z}")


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
