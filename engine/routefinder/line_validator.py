# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/LineValidator.kt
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
from engine.routefinder.flag.collision_flag import LOC, LOC_PROJ_BLOCKER
from engine.routefinder.line_route_finding import (
    SIGHT_BLOCKED_WEST, SIGHT_BLOCKED_EAST, SIGHT_BLOCKED_SOUTH, SIGHT_BLOCKED_NORTH,
    WALK_BLOCKED_WEST, WALK_BLOCKED_EAST, WALK_BLOCKED_SOUTH, WALK_BLOCKED_NORTH, _trace,
)


class LineValidator:
    def __init__(self, flags: CollisionFlagMap):
        self._flags = flags

    def has_line_of_sight(self, level, src_x, src_z, dest_x, dest_z, src_width=1, src_length=1,
                          dest_width=1, dest_length=1, extra_flag=0) -> bool:
        return self.ray_cast(
            level, src_x, src_z, dest_x, dest_z, src_width, src_length, dest_width, dest_length,
            SIGHT_BLOCKED_WEST | extra_flag, SIGHT_BLOCKED_EAST | extra_flag,
            SIGHT_BLOCKED_SOUTH | extra_flag, SIGHT_BLOCKED_NORTH | extra_flag,
            LOC | extra_flag, LOC_PROJ_BLOCKER | extra_flag, True,
        )

    def has_line_of_walk(self, level, src_x, src_z, dest_x, dest_z, src_width=1, src_length=1,
                         dest_width=1, dest_length=1, extra_flag=0) -> bool:
        return self.ray_cast(
            level, src_x, src_z, dest_x, dest_z, src_width, src_length, dest_width, dest_length,
            WALK_BLOCKED_WEST | extra_flag, WALK_BLOCKED_EAST | extra_flag,
            WALK_BLOCKED_SOUTH | extra_flag, WALK_BLOCKED_NORTH | extra_flag,
            LOC | extra_flag, LOC_PROJ_BLOCKER | extra_flag, False,
        )

    def ray_cast(self, level, src_x, src_z, dest_x, dest_z, src_width, src_length,
                 dest_width, dest_length, flag_west, flag_east, flag_south, flag_north,
                 flag_location, flag_projectile_blocker, los) -> bool:
        return _trace(
            self._flags, level, src_x, src_z, dest_x, dest_z,
            src_width, src_length, dest_width, dest_length,
            flag_west, flag_east, flag_south, flag_north,
            flag_location, flag_projectile_blocker, los, coordinates=None,
        )
