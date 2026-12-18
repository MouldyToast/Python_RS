from api.instances.instance_region import get_region_manager, in_instance_area, rotate_zone_local

KOUREND_VISITED = 4897


def source_tile(session):
    x, z, level = session.cur_x, session.cur_z, session.cur_level
    if not in_instance_area(x):
        return x, z, level
    regions = get_region_manager()
    template = regions.zone_copy_at(x >> 3, z >> 3, level) if regions else None
    if template is None:
        return None
    zone_x, zone_z, source_level, rotation = template
    dx, dz = rotate_zone_local(x & 7, z & 7, -rotation & 3)
    return zone_x * 8 + dx, zone_z * 8 + dz, source_level


def in_zone_aligned_area(session, west, south, east, north):
    tile = source_tile(session)
    if tile is None:
        return False
    x, z, _ = tile
    return west <= x <= east and south <= z <= north


def record_kourend_visit(session):
    if (session.logged_in and in_zone_aligned_area(session, 1152, 3392, 1919, 4095)
            and not session.varps.get_varbit(KOUREND_VISITED)):
        session.varps.set_varbit(KOUREND_VISITED, 1)
