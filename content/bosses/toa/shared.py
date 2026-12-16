"""Shared location checks for Tombs of Amascut."""

from api.instances.instance_region import in_instance_area


def in_tombs(session):
    """TSPS Shared.TombsOfAmascut.inTombs on the source map."""
    x, z = session.cur_x, session.cur_z
    if in_instance_area(x):
        manager = getattr(session, "instance_manager", None)
        regions = manager.region_repo.registry if manager is not None else None
        template = regions.zone_copy_at(x >> 3, z >> 3, session.cur_level) if regions else None
        if template is None:
            return False
        # The Tombs rectangle is zone-aligned, so rotation and local offsets cannot change membership.
        source_x, source_z, _, _ = template
        x, z = source_x << 3, source_z << 3
    return 3520 <= x <= 3967 and 5120 <= z <= 5439
