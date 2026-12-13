"""
api/sailing/boat_lifecycle.py — boat lifecycle api (§3c slice 2).

Single owner of the boat selection interface (IF 934,
sailing_boat_selection). Both entry flows route here:

    gangplank boarding    purpose="board"     selection type 3
    shipwright customise  purpose="shipyard"  selection type 2

Content registers a per-purpose continuation at plugin startup
(register_selection_purpose) and calls open_boat_selection(); this
module owns the modal open, the RESUME_PAUSEBUTTON handler, and the
common teardown, then dispatches to the purpose callback with the
picked data slot:

    callback(session, dock, data_slot, server)

Why this exists: IF 934 used to have ONE pausebutton handler, in
sailing_shipyard, that delegated to sailing_gangplank._on_boat_selected
whenever `_shipyard_selection_pending` was cold (content->content
delegation), and gangplank had to defensively clear the shipyard attrs
at _board_tick0 because an abandoned shipyard modal left them set and
routed a boarding selection into the shipyard teleport (the
invisible-buttons bug, handoff_skiff_v3 §1.6). Here the selection
state is a single consume-once session attr (`_boat_selection`) — set
on open, popped on the click — so an abandoned modal leaves nothing
routable behind and re-opening simply overwrites.

Wire shape is the capture-verified boarding open (skiff/raft corpus,
selection cleanup = capture tick 259) for BOTH purposes:

    open:  selection varbits -> flush -> bank + 5 cargo holds
           (force_full, other=True) -> CS2 2524(-1,-3) -> IF_OPENSUB
           934 -> mainmodal -> CS2 8621 init -> IF_SETEVENTS 934:5
           range 1-5 PauseButton|Op1
    close: inv stops -> selection varbits zeroed + minimap 2 -> flush
           -> CS2 2158 -> IF_CLOSESUB mainmodal -> purpose callback

Deliberate unifications from the old shipyard open (flagged in
boat_lifecycle_migration_patch_v1.md): inv sends now other=True, CS2
2524 transparency now -3, and the shipyard fade now lands after the
CLOSESUB instead of before (same tick either way).

Layering note: the IF/varbit/CS2/inv constants still live in
content.skills.sailing.sailing_defs (lazy-imported below, same pattern
content already uses). Slice 3 of the §3c migration moves the defs
behind api/sailing; until then this module reaches into content for
constants only — no behaviour lives there.

Install: api/sailing/boat_lifecycle.py
         (+ empty api/sailing/__init__.py if the package is new)
"""

import logging
from collections import namedtuple

logger = logging.getLogger("rsprox.sailing.lifecycle")

# purpose -> VB_BOAT_SELECTION_TYPE (18553) value. script8621
# (sailing_boat_selection_init) branches on it: 3 = player boats
# (boarding list), 2 = customise list (shipyard).
_SELECTION_TYPE = {"board": 3, "shipyard": 2}

# purpose -> callback(session, dock, data_slot, server). Registered by
# content at plugin startup:
#   sailing_gangplank: "board"    -> _resolve_and_start_board
#   sailing_shipyard:  "shipyard" -> _shipyard_boat_selected
_PURPOSE_CALLBACKS = {}

# Consume-once selection state: stashed by open_boat_selection, popped
# by _on_boat_selected. Never outlives a completed selection.
_Selection = namedtuple("_Selection", "purpose dock server on_board_friend")


def register_selection_purpose(purpose, callback):
    """Register the continuation for one purpose and (idempotently)
    claim the IF 934 pausebutton slot. Called from content plugin
    startup; registering the same handler twice is a dict overwrite."""
    if purpose not in _SELECTION_TYPE:
        raise ValueError(f"unknown boat selection purpose: {purpose!r}")
    _PURPOSE_CALLBACKS[purpose] = callback
    from api.player_output.dialogs import register_pausebutton_handler
    from content.skills.sailing.sailing_defs import IF_BOAT_SELECTION
    register_pausebutton_handler(IF_BOAT_SELECTION, _on_boat_selected)


def open_boat_selection(session, dock, server, purpose="board", *, on_board_friend=None):
    """Open the boat selection modal (IF 934) for `dock`. The player's
    pick arrives at _on_boat_selected, which tears the modal down and
    hands (session, dock, data_slot, server) to the purpose callback."""
    from engine.game.inv import get_inv, inv_send
    from api.player_output.ui_api import (
        run_client_script, _open_sub, _note_open_modal, if_set_events,
    )
    from api.player_output.output import _flush_varps
    from api.player_output.interfaces import IfEvent
    from content.skills.sailing.sailing_defs import (
        IF_BOAT_SELECTION, COMP_BOAT_SEL_CLICK_LAYER,
        VB_BOAT_SELECTION_TYPE, VP_BOAT_SELECTION_DOCK,
        CS2_MAINMODAL_OPEN, CS2_BOAT_SELECTION_INIT,
        SLOT_MAINMODAL, INV_CARGO_HOLD, INV_BANK_ID,
    )

    # Selection varbits BEFORE the modal — script8621 reads them onload
    session.varps.set_varbit(VB_BOAT_SELECTION_TYPE,
                             _SELECTION_TYPE[purpose])
    session.varps.set_varp(VP_BOAT_SELECTION_DOCK, dock.dbrow)
    _flush_varps(session)

    # Bank + all 5 cargo holds — the interface renders their contents
    inv_send(session, get_inv(session, INV_BANK_ID),
             force_full=True, other=True)
    for slot_id in range(1, 6):
        inv_id = INV_CARGO_HOLD.get(slot_id)
        if inv_id is not None:
            inv_send(session, get_inv(session, inv_id),
                     force_full=True, other=True)

    # Open the modal
    run_client_script(session, CS2_MAINMODAL_OPEN, -1, -3)
    _open_sub(session, IF_BOAT_SELECTION, *SLOT_MAINMODAL, 0,
              "sailing_boat_selection")
    _note_open_modal(session, IF_BOAT_SELECTION)
    run_client_script(session, CS2_BOAT_SELECTION_INIT)
    if_set_events(session, COMP_BOAT_SEL_CLICK_LAYER, 1, 5,
                  IfEvent.PauseButton | IfEvent.Op1)

    if on_board_friend:
        if_set_events(session, (IF_BOAT_SELECTION, 8), -1, -1, IfEvent.Op1)
    session._boat_selection = _Selection(purpose, dock, server, on_board_friend)
    logger.info(f"[{session.username}] BOAT SELECTION: opened, "
                f"purpose={purpose}, dock={dock.name}")


def register_boarding_buttons(bus):
    from api.script.script_dsl import on_if_button_id, on_if_close_id
    from content.skills.sailing.sailing_defs import IF_BOAT_SELECTION
    on_if_button_id(bus, IF_BOAT_SELECTION, 8, _on_board_friend)
    on_if_button_id(bus, IF_BOAT_SELECTION, 5, _on_boat_slot)
    on_if_close_id(bus, IF_BOAT_SELECTION, _forget_selection)


def _forget_selection(session, **_):
    if getattr(session, "_boat_selection", None) is None:
        return
    session._boat_selection = None
    _teardown_selection(session, close=False)


def _on_boat_slot(session, op, sub, **_):
    if op == 1:
        _on_boat_selected(session, 5, sub)


def _on_board_friend(session, op, **_):
    selection = getattr(session, "_boat_selection", None)
    if op != 1 or selection is None or selection.on_board_friend is None:
        return
    from content.skills.sailing.sailing_defs import IF_BOAT_SELECTION
    if IF_BOAT_SELECTION not in getattr(session, "open_modal_ifaces", ()):
        return
    session._boat_selection = None
    _teardown_selection(session)
    selection.on_board_friend(session, selection.dock, selection.server)


def _on_boat_selected(session, child, sub):
    """RESUME_PAUSEBUTTON on IF 934 — the only registered handler.
    sub = data slot 1-5 (boats_click_layer 934:5)."""
    from content.skills.sailing.sailing_defs import IF_BOAT_SELECTION
    if child != 5 or IF_BOAT_SELECTION not in getattr(session, "open_modal_ifaces", ()):
        return
    sel = getattr(session, "_boat_selection", None)
    if sel is None:
        logger.warning(f"[{session.username}] BOAT SELECTION: "
                       f"pausebutton with no live selection (sub={sub})")
        return
    if not (1 <= sub <= 5):
        # Leave the state live — the modal is still open and the
        # player can click a valid slot.
        logger.warning(f"[{session.username}] BOAT SELECTION: "
                       f"invalid sub={sub}")
        return
    session._boat_selection = None  # consume-once

    _teardown_selection(session)

    cb = _PURPOSE_CALLBACKS.get(sel.purpose)
    if cb is None:
        logger.error(f"[{session.username}] BOAT SELECTION: no "
                     f"callback for purpose {sel.purpose!r}")
        return
    logger.info(f"[{session.username}] BOAT SELECTION: "
                f"purpose={sel.purpose}, picked slot {sub}")
    cb(session, sel.dock, sub, sel.server)


def _teardown_selection(session, *, close=True):
    """Common close-out (capture tick 259): stop the inv transmits,
    zero the selection varbits, hide the minimap, restore chat input,
    close the modal. Purpose callbacks continue from here (fade etc.)."""
    from api.player_output.ui_api import run_client_script, _close_sub
    from api.player_output.output import _flush_varps, _send_inv_stop
    from content.skills.sailing.sailing_defs import (
        IF_BOAT_SELECTION, VB_BOAT_SELECTION_TYPE, VP_BOAT_SELECTION_DOCK,
        VB_MINIMAP_STATE, CS2_CHAT_RESTORE_INPUT, SLOT_MAINMODAL,
        INV_CARGO_HOLD, INV_BANK_ID,
    )

    for inv_id in [INV_BANK_ID] + list(INV_CARGO_HOLD.values()):
        _send_inv_stop(session, inv_id)
    session.varps.set_varbit(VB_BOAT_SELECTION_TYPE, 0)
    session.varps.set_varp(VP_BOAT_SELECTION_DOCK, -1)
    session.varps.set_varbit(VB_MINIMAP_STATE, 2)
    _flush_varps(session)
    run_client_script(session, CS2_CHAT_RESTORE_INPUT)
    if close:
        session.open_modal_ifaces = [group for group in getattr(session, "open_modal_ifaces", ())
                                     if group != IF_BOAT_SELECTION]
        _close_sub(session, *SLOT_MAINMODAL, "sailing_boat_selection")
