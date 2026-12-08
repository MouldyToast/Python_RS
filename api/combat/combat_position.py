"""Footprint geometry shared by the combat methods, from TSPS CombatPosition."""


def edge_distance(source, target):
    size = max(1, target.size)
    dx = max(0, target.cur_x - source.cur_x, source.cur_x - (target.cur_x + size - 1))
    dz = max(0, target.cur_z - source.cur_z, source.cur_z - (target.cur_z + size - 1))
    return max(dx, dz)
