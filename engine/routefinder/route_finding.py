# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/RouteFinding.kt
from collections import deque

from engine.routefinder.collision_flags import (
    SEARCH_MAP_SIZE, RING_BUFFER_SIZE, DEFAULT_DISTANCE, DEFAULT_SRC_DIR,
    DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST,
    DIR_SOUTH_WEST, DIR_NORTH_WEST, DIR_SOUTH_EAST, DIR_NORTH_EAST,
)
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.reach_strategy import reached as _reached
from engine.routefinder.route import Route
from engine.routefinder.route_coordinates import RouteCoordinates
from engine.routefinder.step_validator import can_travel
from engine.routefinder.util.rotations import Rotations

# Search order breaks ties. Each flag records the reverse step for backtracking.
_DIRECTIONS = (
    (-1, 0, DIR_EAST), (1, 0, DIR_WEST), (0, -1, DIR_NORTH), (0, 1, DIR_SOUTH),
    (-1, -1, DIR_NORTH_EAST), (1, -1, DIR_NORTH_WEST),
    (-1, 1, DIR_SOUTH_EAST), (1, 1, DIR_SOUTH_WEST),
)


class RouteFinding:
    def __init__(self, flags: CollisionFlagMap):
        self._flags = flags

    def find_route(self, level, src_x, src_z, dest_x, dest_z, src_size=1,
                   dest_width=1, dest_length=1, loc_angle=0, loc_shape=-1,
                   move_near=True, block_access_flags=0,
                   max_waypoints=SEARCH_MAP_SIZE * SEARCH_MAP_SIZE) -> Route:
        if not all(0 <= v <= 0x7FFF for v in (src_x, src_z, dest_x, dest_z)) or not 0 <= level <= 3:
            raise ValueError("Invalid route coordinates")
        collision = self._flags
        # Search grid centered on source
        base_x = src_x - (SEARCH_MAP_SIZE // 2)
        base_z = src_z - (SEARCH_MAP_SIZE // 2)
        local_src_x = src_x - base_x
        local_src_z = src_z - base_z
        local_dest_x = dest_x - base_x
        local_dest_z = dest_z - base_z

        # BFS state
        sz = SEARCH_MAP_SIZE
        directions = [0] * (sz * sz)
        distances = [DEFAULT_DISTANCE] * (sz * sz)
        buf_x = [0] * RING_BUFFER_SIZE
        buf_z = [0] * RING_BUFFER_SIZE
        buf_read = 0
        buf_write = 0

        def idx(lx, lz):
            return lx * sz + lz

        # Seed source
        directions[idx(local_src_x, local_src_z)] = DEFAULT_SRC_DIR
        distances[idx(local_src_x, local_src_z)] = 0
        buf_x[buf_write] = local_src_x
        buf_z[buf_write] = local_src_z
        buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

        curr_x = local_src_x
        curr_z = local_src_z
        path_found = False
        max_local = sz - src_size

        while buf_write != buf_read:
            curr_x = buf_x[buf_read]
            curr_z = buf_z[buf_read]
            buf_read = (buf_read + 1) & (RING_BUFFER_SIZE - 1)

            if _reached(collision, level,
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
                if directions[index] or not can_travel(
                    collision, level, base_x + curr_x, base_z + curr_z, dx, dz, size=src_size,
                ):
                    continue
                directions[index] = direction
                distances[index] = next_dist
                buf_x[buf_write] = nx
                buf_z[buf_write] = nz
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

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
            if curr_dir & DIR_EAST:
                curr_x += 1
            elif curr_dir & DIR_WEST:
                curr_x -= 1
            if curr_dir & DIR_NORTH:
                curr_z += 1
            elif curr_dir & DIR_SOUTH:
                curr_z -= 1
            next_dir = directions[idx(curr_x, curr_z)]

        return Route(tuple(waypoints), alternative=not path_found, success=True)
