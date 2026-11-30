"""Shared sailing UI helpers — fade transitions.

Pure UI packet sequences with no gangplank or shipyard state, used by
both the dock boarding flow (sailing_gangplank) and the shipyard
(sailing_shipyard).

Lives in api/sailing (next to boat_scene) — shared sailing code stays
OUT of content/ so load_plugins never walks it as a plugin candidate
and it never participates in plugin import order. Same convention as
boat_scene.py: content imports (sailing_defs) are function-local.

Wire shapes are capture-proven (boarding.txt ticks 32/34):
fade_overlay(948) via CS2_FADE_OVERLAY, hpbar hide + cc_deleteall,
minimap disable/restore.

NOTE: not usable inside the login sequence — _flush_varps and _send_now
flush immediately, which desyncs ISAAC there (see the gangplank’s
login-embark mirror, which rebuilds the same payloads through the
login buffer instead).
"""

import logging

from api.player_output.ui_api import (
    run_client_script, _send_now, _open_sub, SUB_OVERLAY,
)
from api.player_output.interfaces import (
    build_if_set_hide, build_if_set_text,
    build_if_set_events_from_mask,
)
from api.player_output.output import _build_midi_song_v2
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import ServerProt as ServerProt243

logger = logging.getLogger("rsprox.sailing.ui")


# ── Tiny senders (same shapes as the gangplank locals) ──

def _pkt(session, prot, payload, ctx):
    """Send a single packet to session."""
    _send_now(session, prot, payload, ctx)


def _set_varbit(session, varbit_id, value):
    session.varps.set_varbit(varbit_id, value)


def _set_varp(session, varp_id, value):
    session.varps.set_varp(varp_id, value)


def _flush_varps(session):
    """Flush all pending varp/varbit changes to the wire."""
    for prot, payload, desc in session.varps.flush_changed():
        _send_now(session, prot, payload, desc)


def _if_sethide(session, iface, child, hidden):
    _pkt(session, ServerProt243.IF_SETHIDE,
         build_if_set_hide(iface, child, hidden),
         f"IF_SETHIDE({iface}:{child}={hidden})")


def _if_settext(session, iface, child, text):
    _pkt(session, ServerProt243.IF_SETTEXT,
         build_if_set_text(iface, child, text),
         f"IF_SETTEXT({iface}:{child})")


def _minimap_toggle(session, state):
    buf = JagBuf(capacity=1)
    buf.p1(state)
    _pkt(session, ServerProt.MINIMAP_TOGGLE, buf.to_bytes(),
         f"MINIMAP({state})")


def _play_music(session, midi_id):
    from content.skills.sailing.sailing_defs import (
        MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
        MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED,
    )
    _pkt(session, ServerProt243.MIDI_SONG_V2,
         _build_midi_song_v2(midi_id,
                             MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
                             MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED),
         f"MIDI({midi_id})")


def _if_setevents(session, iface, child, start, end, *ops):
    mask = 0
    for op in ops:
        mask |= op
    _pkt(session, ServerProt243.IF_SETEVENTS_V2,
         build_if_set_events_from_mask(iface, child, start=start, end=end,
                                       mask=mask),
         f"IF_SETEVENTS({iface}:{child})")

def _fade_to_black(session):
    """Tick 32: disable minimap, open fade overlay, fade to black."""
    from content.skills.sailing.sailing_defs import (
        VB_MINIMAP_STATE,
        IF_FADE_OVERLAY, COMP_FADE_MESSAGE,
        COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
        SLOT_OVERLAY_ATMO,
        CS2_FADE_OVERLAY, CS2_CC_DELETEALL,
    )
    _set_varbit(session, VB_MINIMAP_STATE, 2)
    _flush_varps(session)
    _if_settext(session, *COMP_FADE_MESSAGE, "")
    _open_sub(session, IF_FADE_OVERLAY, *SLOT_OVERLAY_ATMO, SUB_OVERLAY,
              "fade_overlay")
    # fade_overlay(948): from_alpha=0, to_alpha=255, r=0, g=0, ticks=15
    run_client_script(session, CS2_FADE_OVERLAY, 0, 255, 0, 0, 1)
    _if_sethide(session, *COMP_HPBAR_HP, True)
    # Clear hpbar container children
    run_client_script(session, CS2_CC_DELETEALL,
                      (COMP_HPBAR_CONTAINER[0] << 16) | COMP_HPBAR_CONTAINER[1])
    _minimap_toggle(session, 2)


def _fade_from_black(session):
    """Tick 34: fade back from black, restore minimap."""
    from content.skills.sailing.sailing_defs import (
        VB_MINIMAP_STATE,
        IF_FADE_OVERLAY, COMP_FADE_MESSAGE,
        COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
        SLOT_OVERLAY_ATMO,
        CS2_FADE_OVERLAY, CS2_CC_DELETEALL,
    )
    _if_settext(session, *COMP_FADE_MESSAGE, "")
    _open_sub(session, IF_FADE_OVERLAY, *SLOT_OVERLAY_ATMO, SUB_OVERLAY,
              "fade_overlay")
    # fade_overlay(948): from_alpha=0, to_alpha=0, r=0, g=255?,ticks=15
    run_client_script(session, CS2_FADE_OVERLAY, 0, 0, 0, 255, 1)
    _if_sethide(session, *COMP_HPBAR_HP, True)
    run_client_script(session, CS2_CC_DELETEALL,
                      (COMP_HPBAR_CONTAINER[0] << 16) | COMP_HPBAR_CONTAINER[1])
    _minimap_toggle(session, 0)
