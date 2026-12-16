"""Overlap and shared-edge checks for tile rectangles."""
from engine.routefinder.flag.collision_flag import WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST
from engine.routefinder.flag.block_access_flag import BlockAccessFlag


def collides(src_x, src_z, dest_x, dest_z,
                   src_w, src_l, dest_w, dest_l):
    """Do the two footprints overlap?"""
    if src_x >= dest_x + dest_w or src_x + src_w <= dest_x:
        return False
    return src_z < dest_z + dest_l and dest_z < src_l + src_z


def reach_rectangle_1(collision, level, src_x, src_z,
                        dest_x, dest_z, dest_w, dest_l,
                        block_access_flags):
    """rsmod RectangularBounds.reachRectangle1."""
    east  = dest_x + dest_w - 1
    north = dest_z + dest_l - 1

    def f(x, z):
        return collision.get(x, z, level)

    if (src_x == dest_x - 1 and dest_z <= src_z <= north
            and (f(src_x, src_z) & WALL_EAST) == 0
            and (block_access_flags & BlockAccessFlag.WEST) == 0):
        return True
    if (src_x == east + 1 and dest_z <= src_z <= north
            and (f(src_x, src_z) & WALL_WEST) == 0
            and (block_access_flags & BlockAccessFlag.EAST) == 0):
        return True
    if (src_z + 1 == dest_z and dest_x <= src_x <= east
            and (f(src_x, src_z) & WALL_NORTH) == 0
            and (block_access_flags & BlockAccessFlag.SOUTH) == 0):
        return True
    return (src_z == north + 1 and dest_x <= src_x <= east
            and (f(src_x, src_z) & WALL_SOUTH) == 0
            and (block_access_flags & BlockAccessFlag.NORTH) == 0)


def reach_rectangle_n(collision, level, src_x, src_z,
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

    if dest_east == src_x and (block_access_flags & BlockAccessFlag.EAST) == 0:
        for sz in range(max(src_z, dest_z), min(src_north, dest_north)):
            if (f(dest_east - 1, sz) & WALL_EAST) == 0:
                return True
    elif src_east == dest_x and (block_access_flags & BlockAccessFlag.WEST) == 0:
        for sz in range(max(src_z, dest_z), min(src_north, dest_north)):
            if (f(dest_x, sz) & WALL_WEST) == 0:
                return True
    elif src_z == dest_north and (block_access_flags & BlockAccessFlag.NORTH) == 0:
        for sx in range(max(src_x, dest_x), min(src_east, dest_east)):
            if (f(sx, dest_north - 1) & WALL_NORTH) == 0:
                return True
    elif dest_z == src_north and (block_access_flags & BlockAccessFlag.SOUTH) == 0:
        for sx in range(max(src_x, dest_x), min(src_east, dest_east)):
            if (f(sx, dest_z) & WALL_SOUTH) == 0:
                return True
    return False
