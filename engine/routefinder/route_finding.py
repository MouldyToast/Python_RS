# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/RouteFinding.kt
from collections import deque

from engine.routefinder.flag.direction_flag import (
    NORTH, EAST, SOUTH, WEST,
    SOUTH_WEST, NORTH_WEST, SOUTH_EAST, NORTH_EAST,
)
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.reach_strategy import reached as _reached
from engine.routefinder.route import Route
from engine.routefinder.route_coordinates import RouteCoordinates
from engine.routefinder.step_validator import StepValidator
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from engine.routefinder.util.rotations import Rotations

DEFAULT_DISTANCE = 99_999_999
DEFAULT_SRC_DIR = 99

# Search order breaks ties. Each flag records the reverse step for backtracking.
_DIRECTIONS = (
    (-1, 0, EAST), (1, 0, WEST), (0, -1, NORTH), (0, 1, SOUTH),
    (-1, -1, NORTH_EAST), (1, -1, NORTH_WEST),
    (-1, 1, SOUTH_EAST), (1, 1, SOUTH_WEST),
)


class RouteFinding:
    def __init__(self, flags: CollisionFlagMap, search_map_size: int = 128,
                 ring_buffer_size: int = 4096, use_route_blocker_flags: bool = False):
        self._flags = flags
        self._steps = StepValidator(flags, use_route_blocker_flags=use_route_blocker_flags)
        self._search_map_size = search_map_size
        self._ring_buffer_size = ring_buffer_size

    def find_route(self, level, src_x, src_z, dest_x, dest_z, src_size=1,
                   dest_width=1, dest_length=1, loc_angle=0, loc_shape=-1,
                   move_near=True, block_access_flags=0,
                   max_waypoints=None, collision: CollisionStrategy = CollisionStrategy.Normal) -> Route:
        if not all(0 <= v <= 0x7FFF for v in (src_x, src_z, dest_x, dest_z)) or not 0 <= level <= 3:
            raise ValueError("Invalid route coordinates")
        sz = self._search_map_size
        ring_size = self._ring_buffer_size
        if max_waypoints is None:
            max_waypoints = sz * sz
        # Search grid centered on source
        base_x = src_x - (sz // 2)
        base_z = src_z - (sz // 2)
        local_src_x = src_x - base_x
        local_src_z = src_z - base_z
        local_dest_x = dest_x - base_x
        local_dest_z = dest_z - base_z

        # BFS state
        directions = [0] * (sz * sz)
        distances = [DEFAULT_DISTANCE] * (sz * sz)
        buf_x = [0] * ring_size
        buf_z = [0] * ring_size
        buf_read = 0
        buf_write = 0

        def idx(lx, lz):
            return lx * sz + lz

        # Seed source
        directions[idx(local_src_x, local_src_z)] = DEFAULT_SRC_DIR
        distances[idx(local_src_x, local_src_z)] = 0
        buf_x[buf_write] = local_src_x
        buf_z[buf_write] = local_src_z
        buf_write = (buf_write + 1) & (ring_size - 1)

        curr_x = local_src_x
        curr_z = local_src_z
        path_found = False
        max_local = sz - src_size

        while buf_write != buf_read:
            curr_x = buf_x[buf_read]
            curr_z = buf_z[buf_read]
            buf_read = (buf_read + 1) & (ring_size - 1)

            if _reached(self._flags, level,
                        base_x + curr_x, base_z + curr_z,
                        base_x + local_dest_x, base_z + local_dest_z,
                        dest_width, dest_length, src_size=src_size,
                        loc_angle=loc_angle, loc_shape=loc_shape,
                        block_access_flags=block_access_flags):
                path_found = True
                break

            next_dist = distances[idx(curr_x, curr_z)] + 1

            for dx, dz, direction in _DIRECTIONS:
                nx, nz = curr_x + dx, curr_z + dz
                if not (0 <= nx <= max_local and 0 <= nz <= max_local):
                    continue
                index = idx(nx, nz)
                if directions[index] or not self._steps.can_travel(
                    level, base_x + curr_x, base_z + curr_z, dx, dz, size=src_size, collision=collision,
                ):
                    continue
                directions[index] = direction
                distances[index] = next_dist
                buf_x[buf_write] = nx
                buf_z[buf_write] = nz
                buf_write = (buf_write + 1) & (ring_size - 1)

        # If no path found, try to find closest approach point
        if not path_found:
            if not move_near:
                return Route.FAILED
            # Find closest reachable tile to destination
            lowest_cost = 1000
            max_alt = 100
            width = Rotations.rotate(loc_angle, dest_width, dest_length)
            length = Rotations.rotate(loc_angle, dest_length, dest_width)
            found_alt = False
            for ax in range(max(0, local_dest_x - 10), min(sz, local_dest_x + 11)):
                for az in range(max(0, local_dest_z - 10), min(sz, local_dest_z + 11)):
                    if distances[idx(ax, az)] >= 100:
                        continue
                    dx = max(local_dest_x - ax, ax - (local_dest_x + width - 1), 0)
                    dz = max(local_dest_z - az, az - (local_dest_z + length - 1), 0)
                    cost = dx * dx + dz * dz
                    if cost < lowest_cost or (cost == lowest_cost and max_alt > distances[idx(ax, az)]):
                        curr_x = ax
                        curr_z = az
                        lowest_cost = cost
                        max_alt = distances[idx(ax, az)]
                        found_alt = True
            if not found_alt:
                return Route.FAILED

        # Reconstruct path
        waypoints = deque()
        next_dir = directions[idx(curr_x, curr_z)]
        curr_dir = -1
        for _ in range(sz * sz):
            if curr_x == local_src_x and curr_z == local_src_z:
                break
            if curr_dir != next_dir:
                curr_dir = next_dir
                if len(waypoints) >= max_waypoints:
                    waypoints.pop()
                waypoints.appendleft(RouteCoordinates.from_coords(base_x + curr_x, base_z + curr_z, level))
            # Trace back from destination to source
            if curr_dir & EAST:
                curr_x += 1
            elif curr_dir & WEST:
                curr_x -= 1
            if curr_dir & NORTH:
                curr_z += 1
            elif curr_dir & SOUTH:
                curr_z -= 1
            next_dir = directions[idx(curr_x, curr_z)]

        return Route(tuple(waypoints), alternative=not path_found, success=True)

    @staticmethod
    def naive_destination(source_x: int, source_z: int, source_width: int, source_length: int,
                          target_x: int, target_z: int, target_width: int, target_length: int,
                          target_angle: int = 0) -> RouteCoordinates:
        """Find the contact tile on the side selected by the footprint diagonals."""
        dx, dz = source_x - target_x, source_z - target_z
        diagonal, anti = dx + dz, dx - dz
        width = Rotations.rotate(target_angle, target_width, target_length)
        length = Rotations.rotate(target_angle, target_length, target_width)
        sw = anti < 0
        nw = diagonal >= length - source_width
        ne = anti > source_width - source_length
        se = diagonal <= width - source_length
        target = RouteCoordinates.from_coords(target_x, target_z)
        offset = 0
        if sw and not nw:
            if diagonal >= -source_width:
                offset = min(diagonal + source_width, length - 1)
            elif anti > -source_width:
                offset = -(source_width + anti)
            return target.translate(-source_width, offset)
        if nw and not ne:
            if anti >= -length:
                offset = min(anti + length, width - 1)
            elif diagonal < length:
                offset = max(diagonal - length, 1 - source_width)
            return target.translate(offset, length)
        if ne and not se:
            if anti <= width:
                offset = length - anti
            elif diagonal < width:
                offset = max(diagonal - width, 1 - source_length)
            return target.translate(width, offset)
        if not se or sw:
            raise ValueError("Cannot select a contact side")
        if diagonal > -source_length:
            offset = min(diagonal + source_length, width - 1)
        elif anti < source_length:
            offset = max(anti - source_length, 1 - source_length)
        return target.translate(offset, -source_length)
