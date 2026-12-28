from engine.routefinder.reach_strategy import footprint_distance


def edge_distance(source, target):
    return tile_distance(target, source.cur_x, source.cur_z)


def tile_distance(target, x, z):
    size = max(1, target.size)
    return footprint_distance(x, z, target.cur_x, target.cur_z, size, size)
