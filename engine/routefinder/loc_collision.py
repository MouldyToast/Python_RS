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
    LOC_WALL_STRAIGHT, LOC_WALL_DIAGONAL_CORNER, LOC_WALL_L,
    LOC_WALL_SQUARE_CORNER, LOC_WALL_DIAGONAL,
    LOC_CENTREPIECE_STRAIGHT, LOC_CENTREPIECE_DIAGONAL,
    LOC_ROOF_STRAIGHT, LOC_GROUND_DECOR,
    LOC_ANGLE_NORTH, LOC_ANGLE_SOUTH,
)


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
    if shape == LOC_WALL_STRAIGHT:
        if angle == 0:
            _toggle_flag(collision, x, z, level, WALL_WEST, add)
            _toggle_flag(collision, x - 1, z, level, WALL_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z, level, WALL_EAST_PROJ_BLOCKER, add)
        elif angle == 1:
            _toggle_flag(collision, x, z, level, WALL_NORTH, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
        elif angle == 2:
            _toggle_flag(collision, x, z, level, WALL_EAST, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
        elif angle == 3:
            _toggle_flag(collision, x, z, level, WALL_SOUTH, add)
            _toggle_flag(collision, x, z - 1, level, WALL_NORTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z - 1, level, WALL_NORTH_PROJ_BLOCKER, add)

    elif shape in (LOC_WALL_DIAGONAL_CORNER, LOC_WALL_SQUARE_CORNER):
        if angle == 0:
            _toggle_flag(collision, x, z, level, WALL_NORTH_WEST, add)
            _toggle_flag(collision, x - 1, z + 1, level, WALL_SOUTH_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z + 1, level, WALL_SOUTH_EAST_PROJ_BLOCKER, add)
        elif angle == 1:
            _toggle_flag(collision, x, z, level, WALL_NORTH_EAST, add)
            _toggle_flag(collision, x + 1, z + 1, level, WALL_SOUTH_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_NORTH_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z + 1, level, WALL_SOUTH_WEST_PROJ_BLOCKER, add)
        elif angle == 2:
            _toggle_flag(collision, x, z, level, WALL_SOUTH_EAST, add)
            _toggle_flag(collision, x + 1, z - 1, level, WALL_NORTH_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z - 1, level, WALL_NORTH_WEST_PROJ_BLOCKER, add)
        elif angle == 3:
            _toggle_flag(collision, x, z, level, WALL_SOUTH_WEST, add)
            _toggle_flag(collision, x - 1, z - 1, level, WALL_NORTH_EAST, add)
            if block_range:
                _toggle_flag(collision, x, z, level, WALL_SOUTH_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z - 1, level, WALL_NORTH_EAST_PROJ_BLOCKER, add)

    elif shape == LOC_WALL_L:
        if angle == 0:
            _toggle_flag(collision, x, z, level, WALL_WEST | WALL_NORTH, add)
            _toggle_flag(collision, x - 1, z, level, WALL_EAST, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_WEST_PROJ_BLOCKER | WALL_NORTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x - 1, z, level, WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
        elif angle == 1:
            _toggle_flag(collision, x, z, level, WALL_NORTH | WALL_EAST, add)
            _toggle_flag(collision, x, z + 1, level, WALL_SOUTH, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_NORTH_PROJ_BLOCKER | WALL_EAST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z + 1, level, WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
        elif angle == 2:
            _toggle_flag(collision, x, z, level, WALL_EAST | WALL_SOUTH, add)
            _toggle_flag(collision, x + 1, z, level, WALL_WEST, add)
            _toggle_flag(collision, x, z - 1, level, WALL_NORTH, add)
            if block_range:
                _toggle_flag(collision, x, z, level,
                             WALL_EAST_PROJ_BLOCKER | WALL_SOUTH_PROJ_BLOCKER, add)
                _toggle_flag(collision, x + 1, z, level, WALL_WEST_PROJ_BLOCKER, add)
                _toggle_flag(collision, x, z - 1, level, WALL_NORTH_PROJ_BLOCKER, add)
        elif angle == 3:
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
    if angle == LOC_ANGLE_NORTH or angle == LOC_ANGLE_SOUTH:
        rot_width = length
        rot_length = width

    if shape == LOC_GROUND_DECOR:
        if block_walk == 1:
            _toggle_flag(collision, x, z, level, GROUND_DECOR, add)
    elif shape != LOC_CENTREPIECE_STRAIGHT and shape != LOC_CENTREPIECE_DIAGONAL:
        # Roof shapes (>=12), wall diagonal (9)
        is_primary = shape >= LOC_ROOF_STRAIGHT or shape == LOC_WALL_DIAGONAL
        is_wall = shape in (LOC_WALL_STRAIGHT, LOC_WALL_DIAGONAL_CORNER,
                            LOC_WALL_L, LOC_WALL_SQUARE_CORNER)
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


class _WallOffsets:
    """Collect the existing directional flags in first-write order at the origin."""
    def __init__(self):
        self.masks = {}

    def add(self, x, z, level, mask):
        self.masks[x, z] = self.masks.get((x, z), 0) | mask


def _wall_offsets(shape, angle, projectiles):
    offsets = _WallOffsets()
    toggle_loc(offsets, 0, 0, 0, 1, 1, shape, angle, 1, projectiles, False)
    return tuple((x, z, mask) for (x, z), mask in offsets.masks.items())


# Derive the 32 small wall patterns from the production rules. A wall and
# its projectile flags can share one OR per affected tile on static insertion.
_WALLS = tuple(_wall_offsets(shape, angle, projectiles)
               for projectiles in (False, True) for shape in range(4) for angle in range(4))


def add_static_loc(collision, x, z, level, width, length, shape, angle,
                   block_walk, block_range, break_route_finding):
    """Only combine flags for static additions. Leave runtime removal untouched."""
    if not block_walk:
        return
    if shape == LOC_GROUND_DECOR:
        if block_walk == 1:
            collision.add(x, z, level, GROUND_DECOR)
        return
    if shape < 4:
        pattern = (16 if block_range else 0) + shape * 4 + angle
        for dx, dz, mask in _WALLS[pattern]:
            collision.add(x + dx, z + dz, level, mask)
        return
    if shape < LOC_WALL_DIAGONAL:
        return  # Wall decorations.
    mask = LOC
    if block_range:
        mask |= LOC_PROJ_BLOCKER
    if break_route_finding:
        mask |= LOC_ROUTE_BLOCKER
    if width == length == 1:
        collision.add(x, z, level, mask)
        return
    if angle & 1:
        width, length = length, width
    for tx in range(x, x + width):
        for tz in range(z, z + length):
            collision.add(tx, tz, level, mask)
