def edge_distance(source, target):
    return tile_distance(target, source.cur_x, source.cur_z)


def tile_distance(target, x, z):
    size = max(1, target.size)
    dx = max(0, target.cur_x - x, x - (target.cur_x + size - 1))
    dz = max(0, target.cur_z - z, z - (target.cur_z + size - 1))
    return max(dx, dz)
