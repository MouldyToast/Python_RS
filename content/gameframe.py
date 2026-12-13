"""
content/gameframe.py — display-mode / gameframe switching.

[rsmod content/interfaces/gameframe/GameframeScript.kt]

Moved verbatim from api/player_output/tab_content.py (batch 1, move
#9). Both consumers are content plugins — content/settings_tab.py's
display-mode dropdown calls _switch_gameframe, content/worldmap.py's
fullscreen map calls move_gameframe — so the switching CHOREOGRAPHY is
content. The frame TRANSLATION layer (translate_target and friends) is
shared plumbing and lives in api/player_output/ui_api.py; the login
overlay-table data stays in api/config/gameframe_loader.py.
"""

import logging

from api.config import refs
from api.config.refs import FRAME_TARGETS
from api.player_output.interfaces import build_if_move_sub, build_if_open_top
from api.player_output.ui_api import (
    SUB_OVERLAY, _message, _open_sub, _runclientscript, _send_now,
)

logger = logging.getLogger("rsprox.gameframe")

# canonical (161) child -> component name, for cross-frame translation —
# the switch/move closures below translate against the declared
# FRAME_TARGETS table (same derivation as ui_api._BY_CHILD_161).
_BY_CHILD_161 = {c: n for n, c in FRAME_TARGETS[161].items()}

# ---------------------------------------------------------------------------
# Display-mode / gameframe switching — rsmod gameframe/GameframeScript.kt
# ---------------------------------------------------------------------------
# Official sequence (rsmod queueGameframeMove + changeGameframe):
#   tick 0: RUNCLIENTSCRIPT 3998(mode) — only when fixed↔resizable changes;
#           the move itself is soft-queued 2 ticks out (1 if no mode change)
#           so the client finishes its window-mode change first.
#   tick N: set varbit 4607 resizable_stone_arrangement (resizable dests),
#           RESYNC varps chat_filter_assist(1055) + settings_tracking(2855)
#           — the transmit fires the chatbox's onvartransmit hook
#           (chat_onsetupchange), which re-lays-out the chatbox + chat
#           buttons on the NEW toplevel. Without it they keep the old
#           frame's layout — the "modern chatbox in the wrong place" bug.
#           Then IF_OPENTOP(dest) + IF_MOVESUB every overlay via the cache
#           redirect enums, and re-open orbs on the new frame.
#           Fixed→resizable with an arrangement change inserts an
#           intermediate frame (two full opentop+move groups) — a client
#           /cs2 edge case rsmod emulates (resolveIntermediate).
#   tick N+1: CS2 2358 settings_interface_scaling(0) + CS2 5937
#           buff_bar_layout_redraw (rsmod notes these arrive 1 cycle later).

CS2_SETTINGS_CLIENT_MODE = refs.client_scripts.settings_client_mode
CS2_INTERFACE_SCALING = 2358
CS2_BUFF_BAR_REDRAW = refs.client_scripts.buff_bar_layout_redraw
VARP_CHAT_FILTER_ASSIST = refs.varps.chat_filter_assist
VARP_SETTINGS_TRACKING = refs.varps.settings_tracking
GAMEFRAME_BY_MODE = {
    0: 548,   # toplevel            — Fixed
    1: 161,   # toplevel_osrs_stretch — Resizable, Classic layout
    2: 164,   # toplevel_pre_eoc      — Resizable, Modern layout
}


def _resync_varps(session, varp_ids):
    """Force-send the CURRENT value of varps even if unchanged (rsmod
    resyncVar) — used to fire client onvartransmit hooks."""
    for vid in varp_ids:
        session.varps.dirty.add(vid)
    for prot, payload, desc in session.varps.flush_changed():
        _send_now(session, prot, payload, desc)


def _switch_gameframe(session, mode, vb_arrangement):
    gf = session._gameframe
    canonical = gf.toplevel_id or 161
    cur = getattr(session, "current_toplevel", canonical)
    dest = GAMEFRAME_BY_MODE.get(mode)
    if dest is None or dest == cur:
        return

    def translate(toplevel, child):
        """canonical (161) child → child on the given toplevel.

        Resolved through the declared FRAME_TARGETS table rather than the
        cache redirect enums. Child ids are not related by any offset --
        chat_container is 96 on 161 and 93 on 164, where 96 is
        side_container -- so each frame's ids are written down.
        """
        if toplevel == canonical:
            return child
        name = _BY_CHILD_161.get(child)
        if name is None:
            return None
        return FRAME_TARGETS.get(toplevel, {}).get(name)

    for t in (cur, dest):
        if t != canonical and t not in FRAME_TARGETS:
            _message(session, "That display mode isn't available.")
            logger.warning(f"gameframe switch {cur}→{dest}: "
                           f"no FRAME_TARGETS entry for {t}")
            return

    cur_resizable = cur != 548
    dest_resizable = dest != 548
    mode_change = cur_resizable != dest_resizable
    dest_arrangement = 1 if dest == 164 else 0
    cur_arrangement = (session.varps.get_varbit(vb_arrangement)
                       if vb_arrangement is not None else 0)

    # rsmod resolveIntermediate: fixed→resizable while the arrangement
    # varbit must also change routes through the resizable frame that
    # matches the CURRENT arrangement first.
    intermediate = None
    if dest_resizable and not cur_resizable and \
            cur_arrangement != dest_arrangement:
        intermediate = 161 if cur_arrangement == 0 else 164

    from net.protocol_defs_r243 import ServerProt as ServerProt243

    def move_frame(src_top, dst_top):
        _send_now(session, ServerProt243.IF_OPENTOP, build_if_open_top(dst_top),
                  f"IF_OPENTOP({dst_top})")
        for sub_if, child, name in gf.overlays:
            src = translate(src_top, child)
            dst = translate(dst_top, child)
            if src is None or dst is None:
                logger.warning(f"gameframe move: no frame target for {name} "
                               f"(161:{child}) {src_top}→{dst_top}")
                continue
            _send_now(session, ServerProt243.IF_MOVESUB,
                      build_if_move_sub(src_top, src, dst_top, dst),
                      f"IF_MOVESUB({name} {src_top}:{src}→{dst_top}:{dst})")

    # --- Execute immediately (no deferred ticks) ---

    # Window-mode CS2 if fixed↔resizable changes.
    if mode_change:
        _runclientscript(session, CS2_SETTINGS_CLIENT_MODE, mode)

    # Arrangement varbit before the move (rsmod changeGameframe).
    if dest_resizable and vb_arrangement is not None:
        session.varps.set_varbit(vb_arrangement, dest_arrangement)
        for prot, payload, desc in session.varps.flush_changed():
            _send_now(session, prot, payload, desc)

    # Resync — triggers chat_onsetupchange on the client so the
    # chatbox/chat buttons re-layout for the new frame.
    _resync_varps(session, [VARP_CHAT_FILTER_ASSIST, VARP_SETTINGS_TRACKING])

    if intermediate is not None and intermediate != cur:
        move_frame(cur, intermediate)
        move_frame(intermediate, dest)
    else:
        move_frame(cur, dest)
    session.current_toplevel = dest

    # Re-open orbs on the new frame (rsmod changeGameframe tail).
    orbs_child = FRAME_TARGETS.get(dest, {}).get("orbs")
    if orbs_child is not None:
        _open_sub(session, 160, dest, orbs_child, SUB_OVERLAY,
                  "orbs re-open after gameframe move")

    # CS2 2358 (interface scaling) + 5937 (buff bar redraw) are omitted —
    # they require a one-tick delay after the move (rsmod sends them one
    # cycle later) and crash with AIOOBE when sent in the same batch.
    # The client re-layouts on its own from the IF_OPENTOP + varp resync.

    logger.info(f"[{session.username}] gameframe → {dest} (mode {mode}"
                f"{', via ' + str(intermediate) if intermediate else ''})")


def move_gameframe(session, dest, orb_interface=160):
    """Move the player to toplevel `dest`, preserving the overlay table.

    The frame-move half of _switch_gameframe with the display-mode
    choreography removed. Used by content/worldmap.py to swap between
    the player's normal frame and 165 (toplevel_display) for the
    fullscreen map — that is not a display-mode change, so it must not
    write resizable_stone_arrangement or route through an intermediate
    frame.

    IMPORTANT: IF_OPENTOP tears down every sub not explicitly moved,
    and only gf.overlays (the login table) is moved here. Anything the
    caller has open on a modal/floater slot must be closed before the
    move and reopened after, or it is silently orphaned.

    Returns True if the move happened, False if it was refused (no
    FRAME_TARGETS entry) or was already there.
    """
    gf = session._gameframe
    canonical = gf.toplevel_id or 161
    cur = getattr(session, "current_toplevel", canonical)
    if dest == cur:
        return False

    for t in (cur, dest):
        if t != canonical and t not in FRAME_TARGETS:
            logger.warning(f"move_gameframe {cur}→{dest}: no FRAME_TARGETS "
                           f"entry for {t}")
            return False

    def translate(toplevel, child):
        if toplevel == canonical:
            return child
        name = _BY_CHILD_161.get(child)
        if name is None:
            return None
        return FRAME_TARGETS.get(toplevel, {}).get(name)

    from net.protocol_defs_r243 import ServerProt as ServerProt243

    # Window-mode CS2 only if fixed↔resizable actually changes. 165 is
    # resizable, so 161/164 → 165 is a no-op here; 548 → 165 is not.
    if (cur == 548) != (dest == 548):
        _runclientscript(session, CS2_SETTINGS_CLIENT_MODE,
                         0 if dest == 548 else 1)

    # Fires chat_onsetupchange so the chatbox re-lays-out for the frame.
    _resync_varps(session, [VARP_CHAT_FILTER_ASSIST, VARP_SETTINGS_TRACKING])

    _send_now(session, ServerProt243.IF_OPENTOP, build_if_open_top(dest),
              f"IF_OPENTOP({dest})")
    for sub_if, child, name in gf.overlays:
        src = translate(cur, child)
        dst = translate(dest, child)
        if src is None or dst is None:
            logger.warning(f"move_gameframe: no frame target for {name} "
                           f"(161:{child}) {cur}→{dest}")
            continue
        _send_now(session, ServerProt243.IF_MOVESUB,
                  build_if_move_sub(cur, src, dest, dst),
                  f"IF_MOVESUB({name} {cur}:{src}→{dest}:{dst})")

    session.current_toplevel = dest

    # Re-open orbs on the new frame. Unlike _switch_gameframe this takes
    # the interface id from the caller, so a minimised minimap (895
    # orbs_nomap) survives a fullscreen round-trip.
    orbs_child = FRAME_TARGETS.get(dest, {}).get("orbs")
    if orbs_child is not None:
        _open_sub(session, orb_interface, dest, orbs_child, SUB_OVERLAY,
                  f"orbs({orb_interface}) re-open after gameframe move")

    logger.info(f"[{session.username}] gameframe → {dest} (move_gameframe)")
    return True
