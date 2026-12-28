"""Apply area transitions after player movement and before logout saves."""

from engine.world import current_world
from api.areas import KOUREND_VISITED, in_kourend
from api.areas.multiway import MULTIWAY_INDICATOR_VARBIT, in_multiway
from api.instances.instance_region import in_instance_area


def process_player_areas(session):
    if not session.logged_in:
        return

    manager = current_world().instance_manager
    if manager is not None:
        manager.sync_area(session)

    coord = (session.cur_x, session.cur_z, session.cur_level)
    # A copied zone or its instance combat flag can change under a stationary player.
    previous = getattr(session, "last_processed_area_coord", None)
    if coord == previous and not in_instance_area(session.cur_x):
        return

    kourend = in_kourend(session)
    multiway = in_multiway(session)
    if kourend and not getattr(session, "kourend_active", False):
        if not session.varps.get_varbit(KOUREND_VISITED):
            session.varps.set_varbit(KOUREND_VISITED, 1)

    if multiway != getattr(session, "multiway_active", None):
        from api.player_output.output import _flush_varps

        session.varps.set_varbit(MULTIWAY_INDICATOR_VARBIT, int(multiway))
        _flush_varps(session)

    session.kourend_active = kourend
    session.multiway_active = multiway
    session.last_processed_area_coord = coord


def exit_player_areas(session):
    """Drop transient membership without sending packets or undoing a visit."""
    if getattr(session, "multiway_active", False):
        session.varps.set_varbit(MULTIWAY_INDICATOR_VARBIT, 0)
    session.multiway_active = None
    session.kourend_active = False
    session.last_processed_area_coord = None
