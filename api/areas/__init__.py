from api.instances.instance_region import get_region_manager, in_instance_area

KOUREND_VISITED = 4897


def in_zone_aligned_area(session, west, south, east, north):
    x, z = session.cur_x, session.cur_z
    if in_instance_area(x):
        regions = get_region_manager()
        template = regions.zone_copy_at(x >> 3, z >> 3, session.cur_level) if regions else None
        if template is None:
            return False
        source_x, source_z, _, _ = template
        x, z = source_x << 3, source_z << 3
    return west <= x <= east and south <= z <= north


def record_kourend_visit(session):
    if (session.logged_in and in_zone_aligned_area(session, 1152, 3392, 1919, 4095)
            and not session.varps.get_varbit(KOUREND_VISITED)):
        session.varps.set_varbit(KOUREND_VISITED, 1)
