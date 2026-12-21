"""
Reach strategy — ported from rsmod ReachStrategy.kt, RectangularBounds.kt,
BlockAccessFlag.kt, and Rotations.kt.

Determines whether a source entity at (src_x, src_z) can interact with a
destination at (dest_x, dest_z) given the destination's dimensions, loc
shape, angle, and access restrictions.

Used in two places:
  1. BFS termination — find_route() calls reached() at every BFS node
     instead of a simple coordinate match, so the pathfinder terminates
     the moment ANY valid interaction tile is found.
  2. Interaction range checks — interaction_processor._in_op_range()
     calls reached() to decide if the player can fire the handler.

Target path:  engine/routefinder/reach_strategy.py
"""
from engine.routefinder.collision_flags import (
    WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST,
)

# ---------------------------------------------------------------------------
# BlockAccessFlag — rsmod BlockAccessFlag.kt
# ---------------------------------------------------------------------------
BLOCK_ACCESS_NORTH = 0x1
BLOCK_ACCESS_EAST  = 0x2
BLOCK_ACCESS_SOUTH = 0x4
BLOCK_ACCESS_WEST  = 0x8

# ---------------------------------------------------------------------------
# Exit strategy constants — rsmod ReachStrategy.kt
# ---------------------------------------------------------------------------
_WALL_STRATEGY                = 0
_WALL_DECO_STRATEGY           = 1
_RECTANGLE_STRATEGY           = 2
_NO_STRATEGY                  = 3
_RECTANGLE_EXCLUSIVE_STRATEGY = 4

_WALLDECOR_DIAGONAL_NOOFFSET_SHAPE = 7

# ---------------------------------------------------------------------------
# Rotations — rsmod Rotations.kt
# ---------------------------------------------------------------------------

def _rotate_dim(angle, dim_a, dim_b):
    """Swap dimensions when angle is odd (90° or 270°)."""
    return dim_b if (angle & 0x1) != 0 else dim_a


def _rotate_flags(angle, block_access_flags):
    """Rotate block-access flags by angle (0-3)."""
    if angle == 0:
        return block_access_flags
    return ((block_access_flags << angle) & 0xF) | \
           (block_access_flags >> (4 - angle))


# ---------------------------------------------------------------------------
# RectangularBounds — rsmod RectangularBounds.kt
# ---------------------------------------------------------------------------

def footprint_distance(x, z, dest_x, dest_z, width, length):
    """Chebyshev distance to the nearest tile of an axis-aligned footprint."""
    return max(0, dest_x - x, x - (dest_x + width - 1),
               dest_z - z, z - (dest_z + length - 1))


def bounds_collide(src_x, src_z, dest_x, dest_z,
                   src_w, src_l, dest_w, dest_l):
    """Do the two footprints overlap?"""
    if src_x >= dest_x + dest_w or src_x + src_w <= dest_x:
        return False
    return src_z < dest_z + dest_l and dest_z < src_l + src_z


def _reach_rectangle_1(collision, level, src_x, src_z,
                        dest_x, dest_z, dest_w, dest_l,
                        block_access_flags):
    """rsmod RectangularBounds.reachRectangle1."""
    east  = dest_x + dest_w - 1
    north = dest_z + dest_l - 1

    def f(x, z):
        return collision.get(x, z, level)

    if (src_x == dest_x - 1 and dest_z <= src_z <= north
            and (f(src_x, src_z) & WALL_EAST) == 0
            and (block_access_flags & BLOCK_ACCESS_WEST) == 0):
        return True
    if (src_x == east + 1 and dest_z <= src_z <= north
            and (f(src_x, src_z) & WALL_WEST) == 0
            and (block_access_flags & BLOCK_ACCESS_EAST) == 0):
        return True
    if (src_z + 1 == dest_z and dest_x <= src_x <= east
            and (f(src_x, src_z) & WALL_NORTH) == 0
            and (block_access_flags & BLOCK_ACCESS_SOUTH) == 0):
        return True
    return (src_z == north + 1 and dest_x <= src_x <= east
            and (f(src_x, src_z) & WALL_SOUTH) == 0
            and (block_access_flags & BLOCK_ACCESS_NORTH) == 0)


def _reach_rectangle_n(collision, level, src_x, src_z,
                        dest_x, dest_z,
                        src_w, src_l, dest_w, dest_l,
                        block_access_flags):
    """rsmod RectangularBounds.reachRectangleN."""
    src_east  = src_x + src_w
    src_north = src_z + src_l
    dest_east  = dest_x + dest_w
    dest_north = dest_z + dest_l

    def f(x, z):
        return collision.get(x, z, level)

    if dest_east == src_x and (block_access_flags & BLOCK_ACCESS_EAST) == 0:
        for sz in range(max(src_z, dest_z), min(src_north, dest_north)):
            if (f(dest_east - 1, sz) & WALL_EAST) == 0:
                return True
    elif src_east == dest_x and (block_access_flags & BLOCK_ACCESS_WEST) == 0:
        for sz in range(max(src_z, dest_z), min(src_north, dest_north)):
            if (f(dest_x, sz) & WALL_WEST) == 0:
                return True
    elif src_z == dest_north and (block_access_flags & BLOCK_ACCESS_NORTH) == 0:
        for sx in range(max(src_x, dest_x), min(src_east, dest_east)):
            if (f(sx, dest_north - 1) & WALL_NORTH) == 0:
                return True
    elif dest_z == src_north and (block_access_flags & BLOCK_ACCESS_SOUTH) == 0:
        for sx in range(max(src_x, dest_x), min(src_east, dest_east)):
            if (f(sx, dest_z) & WALL_SOUTH) == 0:
                return True
    return False


# --- BoundValidator equivalents (rsmod api/route/BoundValidator.kt) ---
# rsmod keeps entity-vs-entity touch checks in a BoundValidator beside
# the routefinder, delegating to the ONE RectangularBounds. Ours holds
# the single function this server uses (audit v4 move #22 folded it in
# from combat_formulas — no new file: one function is not a subsystem).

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
    """rsmod BoundValidator.touches for two pathing entities: NOT
    overlapping AND rectangle-adjacent. Overlap is exclusive —
    standing inside the target's footprint is NOT melee reach.
    src_size is the SOURCE entity's size (rsmod touches passes
    srcSize — NPC-side melee calls this with the NPC as source).
    Delegates to the RectangularBounds implementations above with
    blockAccessFlags=0 (pathing entities carry no access flags)."""
    if collision is None:
        collision = _NULL_COLLISION
    if bounds_collide(src_x, src_z, dest_x, dest_z,
                      src_size, src_size, dest_size, dest_size):
        return False
    if src_size > 1:
        return _reach_rectangle_n(collision, level, src_x, src_z,
                                  dest_x, dest_z,
                                  src_size, src_size,
                                  dest_size, dest_size, 0)
    return _reach_rectangle_1(collision, level, src_x, src_z,
                              dest_x, dest_z,
                              dest_size, dest_size, 0)


# ---------------------------------------------------------------------------
# ReachStrategy — rsmod ReachStrategy.kt
# ---------------------------------------------------------------------------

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
        access = _rotate_flags(loc_angle, block_access_flags)
        if ((src_x + src_size <= dest_x and access & BLOCK_ACCESS_WEST)
                or (src_x > dest_x and access & BLOCK_ACCESS_EAST)
                or (src_z + src_size <= dest_z and access & BLOCK_ACCESS_SOUTH)
                or (src_z > dest_z and access & BLOCK_ACCESS_NORTH)):
            return False
        return _reach_wall(collision, level, src_x, src_z,
                           dest_x, dest_z, src_size,
                           loc_shape, loc_angle)
    elif strategy == _WALL_DECO_STRATEGY:
        return _reach_wall_deco(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                loc_shape, loc_angle)
    elif strategy == _RECTANGLE_STRATEGY:
        return _reach_rectangle(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                dest_width, dest_length,
                                loc_angle, block_access_flags)
    elif strategy == _RECTANGLE_EXCLUSIVE_STRATEGY:
        return _reach_exclusive_rectangle(collision, level, src_x, src_z,
                                          dest_x, dest_z, src_size,
                                          dest_width, dest_length,
                                          loc_angle, block_access_flags)
    return False


# ---------------------------------------------------------------------------
# Rectangle reach (shapes 10, 11, 22 — centrepiece, ground decor)
# ---------------------------------------------------------------------------

def _reach_rectangle(collision, level, src_x, src_z, dest_x, dest_z,
                     src_size, dest_width, dest_length,
                     loc_angle, block_access_flags):
    """rsmod ReachStrategy.reachRectangle."""
    rot_w = _rotate_dim(loc_angle, dest_width, dest_length)
    rot_l = _rotate_dim(loc_angle, dest_length, dest_width)
    rot_flags = _rotate_flags(loc_angle, block_access_flags)

    if src_size > 1:
        return (bounds_collide(src_x, src_z, dest_x, dest_z,
                               src_size, src_size, rot_w, rot_l)
                or _reach_rectangle_n(collision, level, src_x, src_z,
                                      dest_x, dest_z,
                                      src_size, src_size, rot_w, rot_l,
                                      rot_flags))
    else:
        return (bounds_collide(src_x, src_z, dest_x, dest_z,
                               1, 1, rot_w, rot_l)
                or _reach_rectangle_1(collision, level, src_x, src_z,
                                      dest_x, dest_z, rot_w, rot_l,
                                      rot_flags))


# ---------------------------------------------------------------------------
# Exclusive rectangle reach (NPC pathing, shape -2)
# ---------------------------------------------------------------------------

def _reach_exclusive_rectangle(collision, level, src_x, src_z,
                                dest_x, dest_z, src_size,
                                dest_width, dest_length,
                                loc_angle, block_access_flags):
    """rsmod ReachStrategy.reachExclusiveRectangle — adjacent but NOT overlapping."""
    rot_w = _rotate_dim(loc_angle, dest_width, dest_length)
    rot_l = _rotate_dim(loc_angle, dest_length, dest_width)
    rot_flags = _rotate_flags(loc_angle, block_access_flags)

    if src_size > 1:
        return (not bounds_collide(src_x, src_z, dest_x, dest_z,
                                    src_size, src_size, rot_w, rot_l)
                and _reach_rectangle_n(collision, level, src_x, src_z,
                                       dest_x, dest_z,
                                       src_size, src_size, rot_w, rot_l,
                                       rot_flags))
    else:
        return (not bounds_collide(src_x, src_z, dest_x, dest_z,
                                    1, 1, rot_w, rot_l)
                and _reach_rectangle_1(collision, level, src_x, src_z,
                                       dest_x, dest_z, rot_w, rot_l,
                                       rot_flags))


# ---------------------------------------------------------------------------
# Wall reach (shapes 0, 2, 9) — rsmod ReachStrategy.reachWall
# ---------------------------------------------------------------------------

def _reach_wall(collision, level, src_x, src_z, dest_x, dest_z,
                src_size, loc_shape, loc_angle):
    if src_size == 1:
        if src_x == dest_x and src_z == dest_z:
            return True
        return _reach_wall_1(collision, level, src_x, src_z,
                              dest_x, dest_z, loc_shape, loc_angle)
    else:
        if (dest_x >= src_x and src_size + src_x - 1 >= dest_x
                and dest_z >= src_z and src_size + src_z - 1 >= dest_z):
            return True
        return _reach_wall_n(collision, level, src_x, src_z,
                              dest_x, dest_z, src_size,
                              loc_shape, loc_angle)


def _reach_wall_1(collision, level, src_x, src_z, dest_x, dest_z,
                   loc_shape, loc_angle):
    """rsmod ReachStrategy.reachWall1 — full transcription of every branch."""
    def f(x, z):
        return collision.get(x, z, level)

    if loc_shape == 0:
        if loc_angle == 0:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 1:
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
                return True
        elif loc_angle == 2:
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 3:
            if src_x == dest_x and src_z == dest_z - 1:
                return True
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
                return True

    elif loc_shape == 2:
        if loc_angle == 0:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 1:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if src_x == dest_x and src_z == dest_z + 1:
                return True
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z - 1
                    and (f(src_x, src_z) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 2:
            if (src_x == dest_x - 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True
            if src_x == dest_x + 1 and src_z == dest_z:
                return True
            if src_x == dest_x and src_z == dest_z - 1:
                return True
        elif loc_angle == 3:
            if src_x == dest_x - 1 and src_z == dest_z:
                return True
            if (src_x == dest_x and src_z == dest_z + 1
                    and (f(src_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (src_x == dest_x + 1 and src_z == dest_z
                    and (f(src_x, src_z) & WALL_WEST) == 0):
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
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 1:
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True
        elif loc_angle == 2:
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 3:
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True

    elif loc_shape == 2:
        if loc_angle == 0:
            if src_x == dest_x - src_size and src_z <= dest_z <= north:
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 1:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z + 1:
                return True
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                    and (f(dest_x, north) & WALL_NORTH) == 0):
                return True
        elif loc_angle == 2:
            if (src_x == dest_x - src_size and src_z <= dest_z <= north
                    and (f(east, dest_z) & WALL_EAST) == 0):
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True
            if src_x == dest_x + 1 and src_z <= dest_z <= north:
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True
        elif loc_angle == 3:
            if src_x == dest_x - src_size and src_z <= dest_z <= north:
                return True
            if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                    and (f(dest_x, src_z) & WALL_SOUTH) == 0):
                return True
            if (src_x == dest_x + 1 and src_z <= dest_z <= north
                    and (f(src_x, dest_z) & WALL_WEST) == 0):
                return True
            if dest_x in range(src_x, east + 1) and src_z == dest_z - src_size:
                return True

    elif loc_shape == 9:
        if (dest_x in range(src_x, east + 1) and src_z == dest_z + 1
                and (f(dest_x, src_z) & WALL_SOUTH) == 0):
            return True
        if (dest_x in range(src_x, east + 1) and src_z == dest_z - src_size
                and (f(dest_x, north) & WALL_NORTH) == 0):
            return True
        if (src_x == dest_x - src_size and src_z <= dest_z <= north
                and (f(east, dest_z) & WALL_EAST) == 0):
            return True
        return (src_x == dest_x + 1 and src_z <= dest_z <= north
                and (f(src_x, dest_z) & WALL_WEST) == 0)

    return False


# ---------------------------------------------------------------------------
# Wall deco reach (shapes 4–8) — rsmod ReachStrategy.reachWallDeco
# ---------------------------------------------------------------------------

def _reach_wall_deco(collision, level, src_x, src_z, dest_x, dest_z,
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
