"""
BFS Pathfinder — ported from rsmod RouteFinding.kt (size-1).

Returns waypoints (direction-change points) from source to destination.
"""
from collections import deque
from engine.routefinder.collision_flags import (
    SEARCH_MAP_SIZE, RING_BUFFER_SIZE, DEFAULT_DISTANCE, DEFAULT_SRC_DIR,
    DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST,
    DIR_SOUTH_WEST, DIR_NORTH_WEST, DIR_SOUTH_EAST, DIR_NORTH_EAST,
    BLOCK_WEST, BLOCK_EAST, BLOCK_SOUTH, BLOCK_NORTH,
    BLOCK_SOUTH_WEST, BLOCK_SOUTH_EAST, BLOCK_NORTH_WEST, BLOCK_NORTH_EAST,
)
from engine.routefinder.reach_strategy import reached as _reached


def find_route(collision, level, src_x, src_z, dest_x, dest_z,
               move_near=True, max_waypoints=25,
               dest_width=1, dest_length=1,
               loc_shape=-1, loc_angle=0, block_access_flags=0):
    """
    BFS pathfinder for a size-1 entity.
    Returns (waypoints, alternative, success):
      waypoints: list of (x, z) tuples
      alternative: True if path goes to closest reachable tile, not dest
      success: True if any path was found

    When loc_shape >= 0 (or -2 for NPC exclusive rectangle), the BFS
    terminates via ReachStrategy.reached() instead of a simple coordinate
    match — this finds ANY valid interaction tile, not just one
    pre-computed adjacent tile.
    """
    # NO src==dest early return (rsmod RouteFinding parity — it has
    # none). The strategy decides arrival, not coordinates: reached()
    # already short-circuits src==dest for every strategy EXCEPT
    # exclusive rectangle, so the first BFS pop (the source tile)
    # reproduces the old early return for plain walks (-1) and loc
    # shapes, while the exclusive case (-2, NPC) correctly FAILS at
    # the source and expands one step — clicking an NPC on your own
    # tile walks you off it instead of "I can't reach that!".

    # Search grid centered on source
    base_x = src_x - (SEARCH_MAP_SIZE // 2)
    base_z = src_z - (SEARCH_MAP_SIZE // 2)
    local_src_x = src_x - base_x
    local_src_z = src_z - base_z
    local_dest_x = dest_x - base_x
    local_dest_z = dest_z - base_z

    # Check destination is within search range
    if not (0 <= local_dest_x < SEARCH_MAP_SIZE and 0 <= local_dest_z < SEARCH_MAP_SIZE):
        return [], False, False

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
    max_local = sz - 1

    while buf_write != buf_read:
        curr_x = buf_x[buf_read]
        curr_z = buf_z[buf_read]
        buf_read = (buf_read + 1) & (RING_BUFFER_SIZE - 1)

        if _reached(collision, level,
                    base_x + curr_x, base_z + curr_z,
                    base_x + local_dest_x, base_z + local_dest_z,
                    dest_width, dest_length, src_size=1,
                    loc_angle=loc_angle, loc_shape=loc_shape,
                    block_access_flags=block_access_flags):
            path_found = True
            break

        next_dist = distances[idx(curr_x, curr_z)] + 1

        def _flags(lx, lz):
            return collision.get(base_x + lx, base_z + lz, level)

        def try_dir(nx, nz, clip_flag, dir_flag):
            nonlocal buf_write
            if directions[idx(nx, nz)] == 0 and (_flags(nx, nz) & clip_flag) == 0:
                directions[idx(nx, nz)] = dir_flag
                distances[idx(nx, nz)] = next_dist
                buf_x[buf_write] = nx
                buf_z[buf_write] = nz
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

        # Cardinals
        if curr_x > 0:
            try_dir(curr_x - 1, curr_z, BLOCK_WEST, DIR_EAST)
        if curr_x < max_local:
            try_dir(curr_x + 1, curr_z, BLOCK_EAST, DIR_WEST)
        if curr_z > 0:
            try_dir(curr_x, curr_z - 1, BLOCK_SOUTH, DIR_NORTH)
        if curr_z < max_local:
            try_dir(curr_x, curr_z + 1, BLOCK_NORTH, DIR_SOUTH)

        # Diagonals — must also check adjacent cardinal tiles
        if curr_x > 0 and curr_z > 0:
            f = _flags
            if (directions[idx(curr_x - 1, curr_z - 1)] == 0 and
                    (f(curr_x - 1, curr_z - 1) & BLOCK_SOUTH_WEST) == 0 and
                    (f(curr_x - 1, curr_z) & BLOCK_WEST) == 0 and
                    (f(curr_x, curr_z - 1) & BLOCK_SOUTH) == 0):
                directions[idx(curr_x - 1, curr_z - 1)] = DIR_NORTH_EAST
                distances[idx(curr_x - 1, curr_z - 1)] = next_dist
                buf_x[buf_write] = curr_x - 1
                buf_z[buf_write] = curr_z - 1
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

        if curr_x < max_local and curr_z > 0:
            f = _flags
            if (directions[idx(curr_x + 1, curr_z - 1)] == 0 and
                    (f(curr_x + 1, curr_z - 1) & BLOCK_SOUTH_EAST) == 0 and
                    (f(curr_x + 1, curr_z) & BLOCK_EAST) == 0 and
                    (f(curr_x, curr_z - 1) & BLOCK_SOUTH) == 0):
                directions[idx(curr_x + 1, curr_z - 1)] = DIR_NORTH_WEST
                distances[idx(curr_x + 1, curr_z - 1)] = next_dist
                buf_x[buf_write] = curr_x + 1
                buf_z[buf_write] = curr_z - 1
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

        if curr_x > 0 and curr_z < max_local:
            f = _flags
            if (directions[idx(curr_x - 1, curr_z + 1)] == 0 and
                    (f(curr_x - 1, curr_z + 1) & BLOCK_NORTH_WEST) == 0 and
                    (f(curr_x - 1, curr_z) & BLOCK_WEST) == 0 and
                    (f(curr_x, curr_z + 1) & BLOCK_NORTH) == 0):
                directions[idx(curr_x - 1, curr_z + 1)] = DIR_SOUTH_EAST
                distances[idx(curr_x - 1, curr_z + 1)] = next_dist
                buf_x[buf_write] = curr_x - 1
                buf_z[buf_write] = curr_z + 1
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

        if curr_x < max_local and curr_z < max_local:
            f = _flags
            if (directions[idx(curr_x + 1, curr_z + 1)] == 0 and
                    (f(curr_x + 1, curr_z + 1) & BLOCK_NORTH_EAST) == 0 and
                    (f(curr_x + 1, curr_z) & BLOCK_EAST) == 0 and
                    (f(curr_x, curr_z + 1) & BLOCK_NORTH) == 0):
                directions[idx(curr_x + 1, curr_z + 1)] = DIR_SOUTH_WEST
                distances[idx(curr_x + 1, curr_z + 1)] = next_dist
                buf_x[buf_write] = curr_x + 1
                buf_z[buf_write] = curr_z + 1
                buf_write = (buf_write + 1) & (RING_BUFFER_SIZE - 1)

    # If no path found, try to find closest approach point
    if not path_found:
        if not move_near:
            return [], False, False
        # Find closest reachable tile to destination
        lowest_cost = 1000
        max_alt = 100
        found_alt = False
        for ax in range(max(0, local_dest_x - 10), min(sz, local_dest_x + 11)):
            for az in range(max(0, local_dest_z - 10), min(sz, local_dest_z + 11)):
                if distances[idx(ax, az)] >= 100:
                    continue
                dx = local_dest_x - ax if ax < local_dest_x else (
                    ax - local_dest_x if ax > local_dest_x else 0)
                dz = local_dest_z - az if az < local_dest_z else (
                    az - local_dest_z if az > local_dest_z else 0)
                cost = dx * dx + dz * dz
                if cost < lowest_cost or (cost == lowest_cost and max_alt > distances[idx(ax, az)]):
                    curr_x = ax
                    curr_z = az
                    lowest_cost = cost
                    max_alt = distances[idx(ax, az)]
                    found_alt = True
        if not found_alt:
            return [], False, False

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
            waypoints.appendleft((base_x + curr_x, base_z + curr_z))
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

    return list(waypoints), not path_found, True
