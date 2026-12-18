from api.areas import in_zone_aligned_area


def in_tombs(session):
    return in_zone_aligned_area(session, 3520, 5120, 3967, 5439)
