"""
Loc collision flag application — ported from rsmod CollisionFlagMapExtensions.kt.

Applies directional wall flags and ground/centrepiece collision based on
loc shape, angle, and blockWalk type.
"""
from engine.routefinder.collision_flags import (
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


def toggle_loc(collision, x, z, level, width, length, shape, angle,
               block_walk, block_range, break_route_finding, add=True):
    """
    Apply or remove collision flags for a loc placement.
    Matches rsmod CollisionFlagMapExtensions.toggleLoc().
    """
    # Rotate width/length for north/south angles
    rot_width = width
    rot_length = length
    if angle == Angles.NORTH or angle == Angles.SOUTH:
        rot_width = length
        rot_length = width

    if shape == Shapes.GROUND_DECOR:
        if block_walk == 1:
            _toggle_flag(collision, x, z, level, GROUND_DECOR, add)
    elif shape != Shapes.CENTREPIECE_STRAIGHT and shape != Shapes.CENTREPIECE_DIAGONAL:
        # Roof shapes (>=12), wall diagonal (9)
        is_primary = shape >= Shapes.ROOF_STRAIGHT or shape == Shapes.WALL_DIAGONAL
        is_wall = shape in (Shapes.WALL_STRAIGHT, Shapes.WALL_DIAGONAL_CORNER,
                            Shapes.WALL_L, Shapes.WALL_SQUARE_CORNER)
        if is_primary and block_walk != 0:
            _toggle_ground(collision, x, z, level, rot_width, rot_length,
                           break_route_finding, block_range, add)
        elif is_wall and block_walk != 0:
            _toggle_wall(collision, x, z, level, angle, shape, block_range, add)
    else:
        # Centrepiece (shapes 10, 11)
        if block_walk != 0:
            _toggle_ground(collision, x, z, level, rot_width, rot_length,
                           break_route_finding, block_range, add)
