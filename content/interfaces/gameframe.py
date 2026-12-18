from api.config.refs import FRAME_TARGETS, client_scripts, components, interfaces, varbits, varps
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    current_toplevel, if_close_floater, if_move_gameframe, if_open_overlay, mes, run_client_script,
)

GAMEFRAME_BY_MODE = {0: 548, 1: 161, 2: 164}


def move_gameframe(session, dest, *, display_mode=None):
    source = current_toplevel(session)
    if source == dest:
        return False
    if source not in FRAME_TARGETS or dest not in FRAME_TARGETS:
        mes(session, "That display mode isn't available.")
        return False

    if_close_floater(session)
    source = current_toplevel(session)
    if source == dest:
        return False

    if (source == 548) != (dest == 548):
        mode = display_mode if display_mode is not None else int(dest != 548)
        run_client_script(session, client_scripts.settings_client_mode, mode)

    intermediate = None
    if display_mode is not None and dest != 548:
        arrangement = varbits.resizable_stone_arrangement
        current = session.varps.get_varbit(arrangement)
        desired = int(dest == 164)
        if source == 548 and current != desired:
            intermediate = GAMEFRAME_BY_MODE[1 + current]
        session.varps.set_varbit(arrangement, desired)
        _flush_varps(session)

    session.varps.resync_varp(varps.chat_filter_assist)
    session.varps.resync_varp(varps.settings_tracking)
    _flush_varps(session)
    if intermediate is not None:
        if_move_gameframe(session, intermediate)
    if_move_gameframe(session, dest)
    orbs = interfaces.orbs_nomap if session.ui.contains_overlay(interfaces.orbs_nomap) else interfaces.orbs
    if_open_overlay(session, orbs, components.toplevel_osrs_stretch_orbs)
    return True
