"""Reach rules shared by the routefinder and BoundValidator."""
from engine.routefinder.flag.collision_flag import (
    BLOCK_NORTH, BLOCK_SOUTH, BLOCK_EAST, BLOCK_WEST,
    WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST,
)
from engine.routefinder.reach.rectangular_bounds import collides, reach_rectangle_1, reach_rectangle_n
from engine.routefinder.util.rotations import Rotations


# Exit strategy constants — rsmod ReachStrategy.kt
# ---------------------------------------------------------------------------
_WALL_STRATEGY                = 0
_WALL_DECO_STRATEGY           = 1
_RECTANGLE_STRATEGY           = 2
_NO_STRATEGY                  = 3
_RECTANGLE_EXCLUSIVE_STRATEGY = 4

_WALLDECOR_DIAGONAL_NOOFFSET_SHAPE = 7


def _exit_strategy(loc_shape):
    """Determine which reach strategy to use based on loc shape."""
    if loc_shape == -2:
        return _RECTANGLE_EXCLUSIVE_STRATEGY
    if loc_shape == -1:
        return _NO_STRATEGY
    if loc_shape in (0, 1, 2, 3, 9):
        return _WALL_STRATEGY
    if loc_shape < 9:
        return _WALL_DECO_STRATEGY
    if loc_shape in (10, 11, 22):
        return _RECTANGLE_STRATEGY
    return _NO_STRATEGY


def _altered_angle(angle, shape):
    """Wall deco shape 7 has its angle rotated +2."""
    if shape == _WALLDECOR_DIAGONAL_NOOFFSET_SHAPE:
        return (angle + 2) & 0x3
    return angle


def reached(collision, level, src_x, src_z, dest_x, dest_z,
            dest_width, dest_length, src_size,
            loc_angle=0, loc_shape=-1, block_access_flags=0):
    """
    Main entry point — rsmod ReachStrategy.reached().

    Returns True if an entity of src_size at (src_x, src_z) can interact
    with a destination at (dest_x, dest_z) with the given dimensions,
    shape, angle, and access restrictions.
    """
    strategy = _exit_strategy(loc_shape)

    if strategy != _RECTANGLE_EXCLUSIVE_STRATEGY:
        if src_x == dest_x and src_z == dest_z:
            return True

    if strategy == _WALL_STRATEGY:
        return reach_wall(collision, level, src_x, src_z,
                           dest_x, dest_z, src_size,
                           loc_shape, loc_angle)
    elif strategy == _WALL_DECO_STRATEGY:
        return reach_wall_deco(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                loc_shape, loc_angle)
    elif strategy == _RECTANGLE_STRATEGY:
        return reach_rectangle(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                dest_width, dest_length,
                                loc_angle, block_access_flags)
    elif strategy == _RECTANGLE_EXCLUSIVE_STRATEGY:
        return reach_exclusive_rectangle(collision, level, src_x, src_z,
                                          dest_x, dest_z, src_size,
                                          dest_width, dest_length,
                                          loc_angle, block_access_flags)
    return False


# ---------------------------------------------------------------------------
# Rectangle reach (shapes 10, 11, 22 — centrepiece, ground decor)
# ---------------------------------------------------------------------------

def reach_rectangle(collision, level, src_x, src_z, dest_x, dest_z,
                     src_size, dest_width, dest_length,
                     loc_angle=0, block_access_flags=0):
    """rsmod ReachStrategy.reachRectangle."""
    rot_w = Rotations.rotate(loc_angle, dest_width, dest_length)
    rot_l = Rotations.rotate(loc_angle, dest_length, dest_width)
    rot_flags = Rotations.rotate(loc_angle, block_access_flags)

    if src_size > 1:
        return (collides(src_x, src_z, dest_x, dest_z,
                               src_size, src_size, rot_w, rot_l)
                or reach_rectangle_n(collision, level, src_x, src_z,
                                      dest_x, dest_z,
                                      src_size, src_size, rot_w, rot_l,
                                      rot_flags))
    else:
        return (collides(src_x, src_z, dest_x, dest_z,
                               src_size, src_size, rot_w, rot_l)
                or reach_rectangle_1(collision, level, src_x, src_z,
                                      dest_x, dest_z, rot_w, rot_l,
                                      rot_flags))


# ---------------------------------------------------------------------------
# Exclusive rectangle reach (NPC pathing, shape -2)
# ---------------------------------------------------------------------------

def reach_exclusive_rectangle(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                dest_width, dest_length,
                                loc_angle=0, block_access_flags=0):
    """rsmod ReachStrategy.reachExclusiveRectangle — adjacent but NOT overlapping."""
    rot_w = Rotations.rotate(loc_angle, dest_width, dest_length)
    rot_l = Rotations.rotate(loc_angle, dest_length, dest_width)
    rot_flags = Rotations.rotate(loc_angle, block_access_flags)

    if src_size > 1:
        return (not collides(src_x, src_z, dest_x, dest_z,
                                    src_size, src_size, rot_w, rot_l)
                and reach_rectangle_n(collision, level, src_x, src_z,
                                       dest_x, dest_z,
                                       src_size, src_size, rot_w, rot_l,
                                       rot_flags))
    else:
        return (not collides(src_x, src_z, dest_x, dest_z,
                                    src_size, src_size, rot_w, rot_l)
                and reach_rectangle_1(collision, level, src_x, src_z,
                                       dest_x, dest_z, rot_w, rot_l,
                                       rot_flags))


# ---------------------------------------------------------------------------
# Wall reach (shapes 0, 2, 9) — rsmod ReachStrategy.reachWall
# ---------------------------------------------------------------------------

def reach_wall(collision, level, src_x, src_z, dest_x, dest_z,
                src_size, loc_shape, loc_angle):
    if src_size == 1:
        if src_x == dest_x and src_z == dest_z:
            return True
        return reach_wall_1(collision, level, src_x, src_z,
                              dest_x, dest_z, loc_shape, loc_angle)
    else:
        if (dest_x >= src_x and src_size + src_x - 1 >= dest_x
                and dest_z >= src_z and src_size + src_z - 1 >= dest_z):
            return True
        return _reach_wall_n(collision, level, src_x, src_z,
                              dest_x, dest_z, src_size,
                              loc_shape, loc_angle)


def reach_wall_1(collision, level, src_x, src_z, dest_x, dest_z,
                   loc_shape, loc_angle):
    """rsmod ReachStrategy.reachWall1 — full transcription of every branch."""
    def f(x, z):
        return collision.get(x, z, level)

    if loc_shape == 0:
        if loc_angle == 0:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 1:
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_WEST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_EAST) == 0):
                return True
        elif loc_angle == 2:
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 3:
            if src_x == dest_x and src_z == dest_z - 1:
                return True
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_WEST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_EAST) == 0):
                return True

    elif loc_shape == 2:
        if loc_angle == 0:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_EAST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 1:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_WEST) == 0):
                return True
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 2:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_WEST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if src_x == dest_x and src_z == dest_z - 1:
                return True
        elif loc_angle == 3:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & BLOCK_EAST) == 0):
                return True
            if src_x == dest_x and src_z == dest_z - 1:
                return True

    elif loc_shape == 9:
        if (src_x == dest_x and src_z == dest_z + 1
                and (f(src_x, src_z) & WALL_SOUTH) == 0):
            return True
        if (src_x == dest_x and src_z == dest_z - 1
                and (f(src_x, src_z) & WALL_NORTH) == 0):
            return True
        if (src_x == dest_x - 1 and src_z == dest_z
                and (f(src_x, src_z) & WALL_EAST) == 0):
            return True
        return (src_x == dest_x + 1 and src_z == dest_z
                and (f(src_x, src_z) & WALL_WEST) == 0)

    return False


def _reach_wall_n(collision, level, src_x, src_z, dest_x, dest_z,
                   src_size, loc_shape, loc_angle):
    """rsmod ReachStrategy.reachWallN — full transcription."""
    east  = src_x + src_size - 1
    north = src_z + src_size - 1

    def f(x, z):
        return collision.get(x, z, level)

    if loc_shape == 0:
        if loc_angle == 0:
            if src_x == dest_x - src_size and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 1:
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & BLOCK_WEST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & BLOCK_EAST) == 0):
                return True
        elif loc_angle == 2:
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 3:
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & BLOCK_WEST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & BLOCK_EAST) == 0):
                return True

    elif loc_shape == 2:
        if loc_angle == 0:
            if src_x == dest_x - src_size and src_z <= dest_z <= north:
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & BLOCK_EAST) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 1:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & BLOCK_WEST) == 0):
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & BLOCK_SOUTH) == 0):
                return True
        elif loc_angle == 2:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & BLOCK_WEST) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True
        elif loc_angle == 3:
            if src_x == dest_x - src_size and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & BLOCK_NORTH) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & BLOCK_EAST) == 0):
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True

    elif loc_shape == 9:
        if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                and (f(dest_x, src_z) & BLOCK_NORTH) == 0):
            return True
        if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                and (f(dest_x, north) & BLOCK_SOUTH) == 0):
            return True
        if (src_x == dest_x - src_size and src_z <= dest_z <= north
                and (f(east, dest_z) & BLOCK_WEST) == 0):
            return True
        return (src_x == dest_x + 1 and src_z <= dest_z <= north
                and (f(src_x, dest_z) & BLOCK_EAST) == 0)

    return False


# ---------------------------------------------------------------------------
# Wall deco reach (shapes 4–8) — rsmod ReachStrategy.reachWallDeco
# ---------------------------------------------------------------------------

def reach_wall_deco(collision, level, src_x, src_z, dest_x, dest_z,
                     src_size, loc_shape, loc_angle):
    if src_size == 1:
        if src_x == dest_x and src_z == dest_z:
            return True
        return _reach_wall_deco_1(collision, level, src_x, src_z,
                                   dest_x, dest_z, loc_shape, loc_angle)
    else:
        if (dest_x >= src_x and src_size + src_x - 1 >= dest_x
                and dest_z >= src_z and src_size + src_z - 1 >= dest_z):
            return True
        return _reach_wall_deco_n(collision, level, src_x, src_z,
                                   dest_x, dest_z, src_size,
                                   loc_shape, loc_angle)


def _reach_wall_deco_1(collision, level, src_x, src_z, dest_x, dest_z,
                        loc_shape, loc_angle):
    """rsmod ReachStrategy.reachWallDeco1."""
    def f(x, z):
        return collision.get(x, z, level)

    if loc_shape in (6, 7):
        aa = _altered_angle(loc_angle, loc_shape)
        if aa == 0:
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif aa == 1:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif aa == 2:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True
        elif aa == 3:
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True

    elif loc_shape == 8:
        if (src_x == dest_x and src_z == dest_z + 1
                and (f(src_x, src_z) & WALL_SOUTH) == 0):
            return True
        if (src_x == dest_x and src_z == dest_z - 1
                and (f(src_x, src_z) & WALL_NORTH) == 0):
            return True
        if (src_x == dest_x - 1 and src_z == dest_z
                and (f(src_x, src_z) & WALL_EAST) == 0):
            return True
        return (src_x == dest_x + 1 and src_z == dest_z
                and (f(src_x, src_z) & WALL_WEST) == 0)

    return False


def _reach_wall_deco_n(collision, level, src_x, src_z, dest_x, dest_z,
                        src_size, loc_shape, loc_angle):
    """rsmod ReachStrategy.reachWallDecoN."""
    east  = src_x + src_size - 1
    north = src_z + src_size - 1

    def f(x, z):
        return collision.get(x, z, level)

    if loc_shape in (6, 7):
        aa = _altered_angle(loc_angle, loc_shape)
        if aa == 0:
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True
            if (src_x <= dest_x <= east and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif aa == 1:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if (src_x <= dest_x <= east and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif aa == 2:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if (src_x <= dest_x <= east and src_z == dest_z + 1
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True
        elif aa == 3:
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True
            if (src_x <= dest_x <= east and src_z == dest_z + 1
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True

    elif loc_shape == 8:
        if (src_x <= dest_x <= east and src_z == dest_z + 1
                and (f(dest_x, src_z) & WALL_SOUTH) == 0):
            return True
        if (src_x <= dest_x <= east and src_z == dest_z - src_size
                and (f(dest_x, north) & WALL_NORTH) == 0):
            return True
        if (src_x == dest_x - src_size and src_z <= dest_z <= north
                and (f(east, dest_z) & WALL_EAST) == 0):
            return True
        return (src_x == dest_x + 1 and src_z <= dest_z <= north
                and (f(src_x, dest_z) & WALL_WEST) == 0)

    return False
