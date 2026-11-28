"""
Line validator — ported from rsmod
``engine/routefinder/LineValidator.kt`` (raycast) plus the line
constants from ``LineRouteFinding.kt``'s companion object.

Answers "can A see / walk in a straight line to B" by walking a
fixed-point Bresenham-style ray from the nearest edge of the source
footprint to the nearest edge of the destination footprint, testing
the directional wall/projectile flags of every tile it enters.

Two entry points, both rsmod-named:

  * ``has_line_of_sight`` — projectile flags (walls, fences, windows).
    Used by the interaction processor's ap-range check and by the
    NPC-side ranged/magic gate.
  * ``has_line_of_walk``  — walk flags (LOC / ground decor / walls).
    Ported for parity; no caller yet.

Target path:  engine/routefinder/line_validator.py

Fidelity notes (rsmod parity):
  * ``_scale_down`` reproduces Kotlin's ``ushr`` on a 32-bit Int, so a
    negative accumulator wraps exactly as it does in rsmod rather than
    floor-shifting as Python's ``>>`` would.
  * ``_trunc_div`` reproduces Kotlin Int division (truncates toward
    zero); Python's ``//`` floors, which would shift the tangent by one
    scaled unit on negative slopes.
  * The blocked-flag composites live here, not in collision_flags.py,
    because rsmod keeps them in LineRouteFinding.kt beside the
    algorithm rather than in CollisionFlag.kt.
"""
from engine.routefinder.collision_flags import (
    BLOCK_WALK,
    GROUND_DECOR,
    LOC,
    LOC_PROJ_BLOCKER,
    WALL_EAST,
    WALL_EAST_PROJ_BLOCKER,
    WALL_NORTH,
    WALL_NORTH_PROJ_BLOCKER,
    WALL_SOUTH,
    WALL_SOUTH_PROJ_BLOCKER,
    WALL_WEST,
    WALL_WEST_PROJ_BLOCKER,
)

# ---------------------------------------------------------------------------
# Line constants — rsmod LineRouteFinding.Companion
# ---------------------------------------------------------------------------
WALK_BLOCKED_NORTH = WALL_NORTH | LOC | GROUND_DECOR | BLOCK_WALK
WALK_BLOCKED_EAST = WALL_EAST | LOC | GROUND_DECOR | BLOCK_WALK
WALK_BLOCKED_SOUTH = WALL_SOUTH | LOC | GROUND_DECOR | BLOCK_WALK
WALK_BLOCKED_WEST = WALL_WEST | LOC | GROUND_DECOR | BLOCK_WALK

SIGHT_BLOCKED_NORTH = LOC_PROJ_BLOCKER | WALL_NORTH_PROJ_BLOCKER
SIGHT_BLOCKED_EAST = LOC_PROJ_BLOCKER | WALL_EAST_PROJ_BLOCKER
SIGHT_BLOCKED_SOUTH = LOC_PROJ_BLOCKER | WALL_SOUTH_PROJ_BLOCKER
SIGHT_BLOCKED_WEST = LOC_PROJ_BLOCKER | WALL_WEST_PROJ_BLOCKER

_SCALE = 16
_MASK32 = 0xFFFFFFFF


def _scale_up(tiles):
    return tiles << _SCALE


def _scale_down(tiles):
    """Kotlin ``ushr``: unsigned 32-bit right shift."""
    return (tiles & _MASK32) >> _SCALE


_HALF_TILE = _scale_up(1) // 2


def _trunc_div(a, b):
    """Kotlin Int division — truncates toward zero, not toward -inf."""
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def _coordinate(a, b, size):
    """rsmod LineRouteFinding.coordinate — the edge tile of a's
    footprint nearest to b."""
    if a >= b:
        return a
    if a + size - 1 <= b:
        return a + size - 1
    return b


def _flagged(collision, x, z, level, flags):
    return (collision.get(x, z, level) & flags) != 0


# ---------------------------------------------------------------------------
# Public API — rsmod LineValidator
# ---------------------------------------------------------------------------

def has_line_of_sight(collision, level, src_x, src_z, dest_x, dest_z,
                      src_w=1, src_l=1, dest_w=1, dest_l=1, extra_flag=0):
    """True when a projectile can travel src -> dest unobstructed."""
    return ray_cast(
        collision, level, src_x, src_z, dest_x, dest_z,
        src_w, src_l, dest_w, dest_l,
        flag_west=SIGHT_BLOCKED_WEST | extra_flag,
        flag_east=SIGHT_BLOCKED_EAST | extra_flag,
        flag_south=SIGHT_BLOCKED_SOUTH | extra_flag,
        flag_north=SIGHT_BLOCKED_NORTH | extra_flag,
        flag_location=LOC | extra_flag,
        flag_projectile_blocker=LOC_PROJ_BLOCKER | extra_flag,
        los=True,
    )


def has_line_of_walk(collision, level, src_x, src_z, dest_x, dest_z,
                     src_w=1, src_l=1, dest_w=1, dest_l=1, extra_flag=0):
    """True when an entity can walk src -> dest in a straight line."""
    return ray_cast(
        collision, level, src_x, src_z, dest_x, dest_z,
        src_w, src_l, dest_w, dest_l,
        flag_west=WALK_BLOCKED_WEST | extra_flag,
        flag_east=WALK_BLOCKED_EAST | extra_flag,
        flag_south=WALK_BLOCKED_SOUTH | extra_flag,
        flag_north=WALK_BLOCKED_NORTH | extra_flag,
        flag_location=LOC | extra_flag,
        flag_projectile_blocker=LOC_PROJ_BLOCKER | extra_flag,
        los=False,
    )


def ray_cast(collision, level, src_x, src_z, dest_x, dest_z,
             src_w, src_l, dest_w, dest_l,
             flag_west, flag_east, flag_south, flag_north,
             flag_location, flag_projectile_blocker, los):
    """rsmod LineValidator.rayCast — line-identical port."""
    start_x = _coordinate(src_x, dest_x, src_w)
    start_z = _coordinate(src_z, dest_z, src_l)

    end_x = _coordinate(dest_x, src_x, dest_w)
    end_z = _coordinate(dest_z, src_z, dest_l)

    if start_x == end_x and start_z == end_z:
        return True

    if los and _flagged(collision, start_x, start_z, level, flag_location):
        return False

    delta_x = end_x - start_x
    delta_z = end_z - start_z

    travel_east = delta_x >= 0
    travel_north = delta_z >= 0

    x_flags = flag_west if travel_east else flag_east
    z_flags = flag_south if travel_north else flag_north

    if abs(delta_x) > abs(delta_z):
        offset_x = 1 if travel_east else -1
        offset_z = 0 if travel_north else -1

        scaled_z = _scale_up(start_z) + _HALF_TILE + offset_z
        tangent = _trunc_div(_scale_up(delta_z), abs(delta_x))

        curr_x = start_x
        while curr_x != end_x:
            curr_x += offset_x
            curr_z = _scale_down(scaled_z)
            if los and curr_x == end_x and curr_z == end_z:
                x_flags = x_flags & ~flag_projectile_blocker
            if _flagged(collision, curr_x, curr_z, level, x_flags):
                return False

            scaled_z += tangent
            next_z = _scale_down(scaled_z)
            if los and curr_x == end_x and next_z == end_z:
                z_flags = z_flags & ~flag_projectile_blocker
            if next_z != curr_z and _flagged(collision, curr_x, next_z,
                                             level, z_flags):
                return False
    else:
        offset_x = 0 if travel_east else -1
        offset_z = 1 if travel_north else -1

        scaled_x = _scale_up(start_x) + _HALF_TILE + offset_x
        tangent = _trunc_div(_scale_up(delta_x), abs(delta_z))

        curr_z = start_z
        while curr_z != end_z:
            curr_z += offset_z
            curr_x = _scale_down(scaled_x)
            if los and curr_x == end_x and curr_z == end_z:
                z_flags = z_flags & ~flag_projectile_blocker
            if _flagged(collision, curr_x, curr_z, level, z_flags):
                return False

            scaled_x += tangent
            next_x = _scale_down(scaled_x)
            if los and next_x == end_x and curr_z == end_z:
                x_flags = x_flags & ~flag_projectile_blocker
            if next_x != curr_x and _flagged(collision, next_x, curr_z,
                                             level, x_flags):
                return False
    return True
