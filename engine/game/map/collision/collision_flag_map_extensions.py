# OpenRune-Server: or-cache/src/main/kotlin/org/rsmod/game/map/collision/CollisionFlagMapExtensions.kt
"""Apply scenery collision to a world using its decoded cache types."""
from or_cache.types.object_server_type import ObjectServerType
from engine.game.loc.loc_info import LocInfo
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.flag.collision_flag import (
    WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST,
    WALL_NORTH_WEST, WALL_NORTH_EAST, WALL_SOUTH_WEST, WALL_SOUTH_EAST,
    WALL_NORTH_PROJ_BLOCKER, WALL_SOUTH_PROJ_BLOCKER,
    WALL_EAST_PROJ_BLOCKER, WALL_WEST_PROJ_BLOCKER,
    WALL_NORTH_WEST_PROJ_BLOCKER, WALL_NORTH_EAST_PROJ_BLOCKER,
    WALL_SOUTH_WEST_PROJ_BLOCKER, WALL_SOUTH_EAST_PROJ_BLOCKER,
    LOC, LOC_PROJ_BLOCKER, LOC_ROUTE_BLOCKER, GROUND_DECOR,
)
from engine.routefinder.loc.loc_angle_constants import LocAngleConstants as Angles
from engine.routefinder.loc.loc_shape_constants import LocShapeConstants as Shapes


def _toggle_flag(collision, x, z, level, mask, add):
    """Add or remove a collision flag."""
    if add:
        collision.add(x, z, level, mask)
    else:
        collision.remove(x, z, level, mask)


def _toggle_ground(collision, x, z, level, width, length, block_route, block_range, add):
    """Apply LOC collision flag over a width x length area."""
    for dx in range(width):
        for dz in range(length):
            _toggle_flag(collision, x + dx, z + dz, level, LOC, add)
            if block_range:
                _toggle_flag(collision, x + dx, z + dz, level, LOC_PROJ_BLOCKER, add)
            if block_route:
                _toggle_flag(collision, x + dx, z + dz, level, LOC_ROUTE_BLOCKER, add)


def _toggle_wall(collision, x, z, level, angle, shape, block_range, add):
    """Apply directional wall collision flags."""
    if shape == Shapes.WALL_STRAIGHT:
        if angle == Angles.WEST:
            _toggle_flag(collision, x, z, level, WALL_WEST, add)
            _toggle_flag(collision, x - 1, z, level, WALL_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z, level, WALL_EAST_PROJ_BLOCKER, add)
        elif angle == Angles.NORTH:
            _toggle_flag(collision, x, z, level, WALL_NORTH, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
        elif angle == Angles.EAST:
            _toggle_flag(collision, x, z, level, WALL_EAST, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
        elif angle == Angles.SOUTH:
            _toggle_flag(collision, x, z, level, WALL_SOUTH, add)
            _toggle_flag(collision, x, z - 1, level, WALL_NORTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z - 1, level, WALL_NORTH_PROJ_BLOCKER, add)

    elif shape in (Shapes.WALL_DIAGONAL_CORNER, Shapes.WALL_SQUARE_CORNER):
        if angle == Angles.WEST:
            _toggle_flag(collision, x, z, level, WALL_NORTH_WEST, add)
            _toggle_flag(collision, x - 1, z + 1, level, WALL_SOUTH_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z + 1, level, WALL_SOUTH_EAST_PROJ_BLOCKER, add)
        elif angle == Angles.NORTH:
            _toggle_flag(collision, x, z, level, WALL_NORTH_EAST, add)
            _toggle_flag(collision, x + 1, z + 1, level, WALL_SOUTH_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z + 1, level, WALL_SOUTH_WEST_PROJ_BLOCKER, add)
        elif angle == Angles.EAST:
            _toggle_flag(collision, x, z, level, WALL_SOUTH_EAST, add)
            _toggle_flag(collision, x + 1, z - 1, level, WALL_NORTH_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z - 1, level, WALL_NORTH_WEST_PROJ_BLOCKER, add)
        elif angle == Angles.SOUTH:
            _toggle_flag(collision, x, z, level, WALL_SOUTH_WEST, add)
            _toggle_flag(collision, x - 1, z - 1, level, WALL_NORTH_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z - 1, level, WALL_NORTH_EAST_PROJ_BLOCKER, add)

    elif shape == Shapes.WALL_L:
        if angle == Angles.WEST:
            _toggle_flag(collision, x, z, level, WALL_WEST | WALL_NORTH, add)
            _toggle_flag(collision, x - 1, z, level, WALL_EAST, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_WEST_PROJ_BLOCKER | WALL_NORTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z, level, WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
        elif angle == Angles.NORTH:
            _toggle_flag(collision, x, z, level, WALL_NORTH | WALL_EAST, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_NORTH_PROJ_BLOCKER | WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
        elif angle == Angles.EAST:
            _toggle_flag(collision, x, z, level, WALL_EAST | WALL_SOUTH, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            _toggle_flag(collision, x, z - 1, level, WALL_NORTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_EAST_PROJ_BLOCKER | WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z - 1, level, WALL_NORTH_PROJ_BLOCKER, add)
        elif angle == Angles.SOUTH:
            _toggle_flag(collision, x, z, level, WALL_SOUTH | WALL_WEST, add)
            _toggle_flag(collision, x, z - 1, level, WALL_NORTH, add)
            _toggle_flag(collision, x - 1, z, level, WALL_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_SOUTH_PROJ_BLOCKER | WALL_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z - 1, level, WALL_NORTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z, level, WALL_EAST_PROJ_BLOCKER, add)


def add_loc(collision: CollisionFlagMap, loc: LocInfo, loc_type: ObjectServerType) -> None:
    toggle_loc(collision, loc, loc_type, add=True)


def remove_loc(collision: CollisionFlagMap, loc: LocInfo, loc_type: ObjectServerType) -> None:
    toggle_loc(collision, loc, loc_type, add=False)


def toggle_loc(collision: CollisionFlagMap, loc: LocInfo, loc_type: ObjectServerType, *, add: bool) -> None:
    x, z, level = loc.coords.x, loc.coords.z, loc.coords.level
    shape, angle = loc.shape_id, loc.angle_id
    block_walk, block_range = loc_type.block_walk, loc_type.block_range
    if shape == Shapes.GROUND_DECOR:
        if block_walk == 1:
            _toggle_flag(collision, x, z, level, GROUND_DECOR, add)
        return
    if not block_walk:
        return
    if shape in (Shapes.WALL_STRAIGHT, Shapes.WALL_DIAGONAL_CORNER,
                 Shapes.WALL_L, Shapes.WALL_SQUARE_CORNER):
        _toggle_wall(collision, x, z, level, angle, shape, block_range, add)
    elif shape >= Shapes.WALL_DIAGONAL:
        width, length = loc_type.width, loc_type.length
        if angle in (Angles.NORTH, Angles.SOUTH):
            width, length = length, width
        _toggle_ground(collision, x, z, level, width, length,
                       loc_type.break_route_finding, block_range, add)
