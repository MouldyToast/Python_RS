# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/LineRouteFinding.kt
# /*
#  * Redistribution and use in source and binary forms, with or without
#  * modification, are permitted provided that the following conditions are met:
#  *
#  * 1. Redistributions of source code must retain the above copyright notice, this
#  *    list of conditions and the following disclaimer.
#  * 2. Redistributions in binary form must reproduce the above copyright notice,
#  *    this list of conditions and the following disclaimer in the documentation
#  *    and/or other materials provided with the distribution.
#  *
#  * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
#  * ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
#  * WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
#  * DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
#  * ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
#  * (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
#  * LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
#  * ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
#  * (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
#  * SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#  */
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.ray_cast import RayCast
from engine.routefinder.route_coordinates import RouteCoordinates
from engine.routefinder.flag.collision_flag import (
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


def _trace(flags: CollisionFlagMap, level, src_x, src_z, dest_x, dest_z,
           src_width, src_length, dest_width, dest_length,
           flag_west, flag_east, flag_south, flag_north, flag_location,
           flag_projectile_blocker, los, coordinates: list[RouteCoordinates] | None) -> bool:
    """Visit both edges of each diagonal crossing, optionally collecting clear tiles."""
    start_x = _coordinate(src_x, dest_x, src_width)
    start_z = _coordinate(src_z, dest_z, src_length)
    end_x = _coordinate(dest_x, src_x, dest_width)
    end_z = _coordinate(dest_z, src_z, dest_length)
    if start_x == end_x and start_z == end_z:
        return True
    if los and flags.get(start_x, start_z, level) & flag_location:
        return False

    dx, dz = end_x - start_x, end_z - start_z
    x_flags = flag_west if dx >= 0 else flag_east
    z_flags = flag_south if dz >= 0 else flag_north
    # On ties the first crossing is along Z. Mirror steep rays for one traversal.
    along_x = abs(dx) > abs(dz)
    if along_x:
        start, end, minor, delta = start_x, end_x, start_z, dz
        major_flags, minor_flags = x_flags, z_flags
    else:
        start, end, minor, delta = start_z, end_z, start_x, dx
        major_flags, minor_flags = z_flags, x_flags
    step = 1 if end > start else -1
    scaled = _scale_up(minor) + _HALF_TILE - int(delta < 0)
    tangent = _trunc_div(_scale_up(delta), abs(end - start))

    def enter(major, minor, mask):
        x, z = (major, minor) if along_x else (minor, major)
        if los and x == end_x and z == end_z:
            mask &= ~flag_projectile_blocker
        if flags.get(x, z, level) & mask:
            return False
        if coordinates is not None:
            coordinates.append(RouteCoordinates.from_coords(x, z, level))
        return True

    for major in range(start + step, end + step, step):
        minor = _scale_down(scaled)
        if not enter(major, minor, major_flags):
            return False
        scaled += tangent
        following = _scale_down(scaled)
        if following != minor and not enter(major, following, minor_flags):
            return False
    return True


class LineRouteFinding:
    def __init__(self, flags: CollisionFlagMap):
        self._flags = flags

    def line_of_sight(self, level, src_x, src_z, dest_x, dest_z, src_width=1, src_length=1,
                      dest_width=1, dest_length=1, extra_flag=0) -> RayCast:
        return self.ray_cast(
            level, src_x, src_z, dest_x, dest_z, src_width, src_length, dest_width, dest_length,
            SIGHT_BLOCKED_WEST | extra_flag, SIGHT_BLOCKED_EAST | extra_flag,
            SIGHT_BLOCKED_SOUTH | extra_flag, SIGHT_BLOCKED_NORTH | extra_flag,
            LOC | extra_flag, LOC_PROJ_BLOCKER | extra_flag, True,
        )

    def line_of_walk(self, level, src_x, src_z, dest_x, dest_z, src_width=1, src_length=1,
                     dest_width=1, dest_length=1, extra_flag=0) -> RayCast:
        return self.ray_cast(
            level, src_x, src_z, dest_x, dest_z, src_width, src_length, dest_width, dest_length,
            WALK_BLOCKED_WEST | extra_flag, WALK_BLOCKED_EAST | extra_flag,
            WALK_BLOCKED_SOUTH | extra_flag, WALK_BLOCKED_NORTH | extra_flag,
            LOC | extra_flag, LOC_PROJ_BLOCKER | extra_flag, False,
        )

    def ray_cast(self, level, src_x, src_z, dest_x, dest_z, src_width, src_length,
                 dest_width, dest_length, flag_west, flag_east, flag_south, flag_north,
                 flag_location, flag_projectile_blocker, los) -> RayCast:
        coordinates = []
        success = _trace(
            self._flags, level, src_x, src_z, dest_x, dest_z,
            src_width, src_length, dest_width, dest_length,
            flag_west, flag_east, flag_south, flag_north,
            flag_location, flag_projectile_blocker, los, coordinates,
        )
        if not coordinates:
            return RayCast.SUCCESS_NOCOORDS if success else RayCast.FAILED
        return RayCast(tuple(coordinates), alternative=not success, success=success)
