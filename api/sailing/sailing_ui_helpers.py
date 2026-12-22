"""Sailing UI and revision 243 fade sequences (boarding.txt ticks 32 and 34)."""

from contextlib import contextmanager
from functools import partial

from api.player_output.ui_api import (
    _claim_busy, _release_busy, _send_now, if_open_overlay, overlay_at,
)
from net import interface_output, player_codecs as player_packets, script_codecs
from net.effect_codecs import midi_song


FADE_CYCLES = 15


def _pkt(session, prot, payload, ctx):
    _send_now(session, prot, payload, ctx)


def _set_varbit(session, varbit_id, value):
    session.varps.set_varbit(varbit_id, value)


def _set_varp(session, varp_id, value):
    session.varps.set_varp(varp_id, value)


def supplemental_defence_varps(stats):
    """Shared authored per-style defence projection, in existing write order."""
    from content.skills.sailing.sailing_defs import (
        VP_SIDEPANEL_STAB_DEF, VP_SIDEPANEL_SLASH_DEF, VP_SIDEPANEL_CRUSH_DEF,
        VP_SIDEPANEL_HEAVY_RANGE, VP_SIDEPANEL_STD_RANGE,
        VP_SIDEPANEL_LIGHT_RANGE, VP_SIDEPANEL_MAGIC_DEF,
    )
    return (
        (VP_SIDEPANEL_STAB_DEF, stats.stab_def),
        (VP_SIDEPANEL_SLASH_DEF, stats.slash_def),
        (VP_SIDEPANEL_CRUSH_DEF, stats.crush_def),
        (VP_SIDEPANEL_HEAVY_RANGE, stats.heavy_ranged_def),
        (VP_SIDEPANEL_STD_RANGE, stats.std_ranged_def),
        (VP_SIDEPANEL_LIGHT_RANGE, stats.light_ranged_def),
        (VP_SIDEPANEL_MAGIC_DEF, stats.magic_def),
    )


def _flush_varps(session):
    """Flush all pending varp/varbit changes to the wire."""
    for prot, payload, desc in session.varps.flush_changed():
        _send_now(session, prot, payload, desc)


def _minimap_toggle(session, state):
    _pkt(session, *player_packets.minimap(state),
         f"MINIMAP({state})")


def _play_music(session, midi_id):
    from content.skills.sailing.sailing_defs import (
        MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
        MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED,
    )
    _pkt(session, *midi_song(midi_id,
                             MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
                             MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED),
         f"MIDI({midi_id})")


def login_fade(session, send):
    """Buffer an opaque first frame. Flushing before login completes desynchronises ISAAC."""
    from content.skills.sailing.sailing_defs import VB_MINIMAP_STATE
    _set_varbit(session, VB_MINIMAP_STATE, 2)
    _fade_overlay(session, (255, 255, 0, 0, 0), send=send)
    send(*player_packets.minimap(2), "MINIMAP(2)")


def _fade_to_black(session):
    from content.skills.sailing.sailing_defs import VB_MINIMAP_STATE
    fade_out(session, FADE_CYCLES, hide_hp=False)
    _set_varbit(session, VB_MINIMAP_STATE, 2)
    _flush_varps(session)
    _minimap_toggle(session, 2)


def _fade_from_black(session, *, cycles=FADE_CYCLES):
    from content.skills.sailing.sailing_defs import IF_FADE_OVERLAY, SLOT_OVERLAY_ATMO, VB_MINIMAP_STATE
    if overlay_at(session, SLOT_OVERLAY_ATMO) == IF_FADE_OVERLAY:
        fade_in(session, cycles, hide_hp=False)
    _minimap_toggle(session, session.varps.get_varbit(VB_MINIMAP_STATE))


def fade_out(session, cycles, *, hide_hp=True):
    _fade_overlay(session, (0, 255, 0, 0, cycles), hide_hp=hide_hp)


def fade_in(session, cycles, *, hide_hp=True):
    _fade_overlay(session, (0, 0, 0, 255, cycles), hide_hp=hide_hp)


def _fade_overlay(session, args, *, send=None, hide_hp=True):
    from content.skills.sailing.sailing_defs import (
        IF_FADE_OVERLAY, COMP_FADE_MESSAGE,
        COMP_HPBAR_HP, COMP_HPBAR_CONTAINER, SLOT_OVERLAY_ATMO,
        CS2_FADE_OVERLAY, CS2_CC_DELETEALL,
    )
    emit = send or partial(_send_now, session)
    emit(*interface_output.set_text(*COMP_FADE_MESSAGE, ""), "IF_SETTEXT(fade_msg)")
    if_open_overlay(session, IF_FADE_OVERLAY, SLOT_OVERLAY_ATMO, send=send)
    emit(*script_codecs.run_client_script(CS2_FADE_OVERLAY, *args), "CS2_948_FADE_OVERLAY")
    if not hide_hp:
        return
    emit(*interface_output.set_hide(*COMP_HPBAR_HP, True), "IF_SETHIDE(hpbar)")
    hpbar = (COMP_HPBAR_CONTAINER[0] << 16) | COMP_HPBAR_CONTAINER[1]
    emit(*script_codecs.run_client_script(CS2_CC_DELETEALL, hpbar), "CS2_2249_CC_DELETEALL(hpbar)")


@contextmanager
def work_fade(player, cycles):
    """Fade over a shipyard service while leaving the minimap alone."""
    from content.skills.sailing.sailing_defs import IF_FADE_OVERLAY, SLOT_OVERLAY_ATMO
    fade_out(player, cycles)
    try:
        yield
    finally:
        if getattr(player, "logged_in", True) and overlay_at(player, SLOT_OVERLAY_ATMO) == IF_FADE_OVERLAY:
            fade_in(player, cycles)


@contextmanager
def travel_fade(player, *, busy=False, restore_minimap=None):
    """Restore the previous minimap and busy state on return or interruption."""
    from content.skills.sailing.sailing_defs import VB_MINIMAP_STATE

    if restore_minimap is None:
        restore_minimap = player.varps.get_varbit(VB_MINIMAP_STATE)
    token = object()

    claim_busy = partial(_claim_busy, player, token, flush=False)
    if busy:
        claim_busy()
    try:
        _fade_to_black(player)
        yield claim_busy
    finally:
        _release_busy(player, token, flush=False)
        if player.varps.get_varbit(VB_MINIMAP_STATE) == 2:
            _set_varbit(player, VB_MINIMAP_STATE, restore_minimap)
        if getattr(player, "logged_in", True):
            _fade_from_black(player)
            _flush_varps(player)
