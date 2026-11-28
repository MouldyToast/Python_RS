"""
content/skills/sailing/sailing_tasks.py — Port task system.

Sitting 1: Notice board open + task info popup + accept/decline.
Sitting 2: Cargo pickup from ledger + deposit into cargo hold.
Sitting 3: Cargo delivery at destination + reward (coins, XP, dialog).

Implements the capture-confirmed courier task cycle:
  1. Click noticeboard → board shows 8 tasks from dock pool
  2. Click task → info popup → accept assigns slot varbit
  3. Click ledger at cargo port → pick up crate to worn weapon slot
  4. Click cargo hold while carrying → deposit crate into hold inv
  5. Click ledger at delivery port → deliver crate → coins + XP + dialog

All 606 tasks and 23 dock pools from sailing_task_registry.py.

Install: content/skills/sailing/sailing_tasks.py
"""

from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING, Dict, Optional, Set

if TYPE_CHECKING:
    pass

logger = logging.getLogger("rsprox.sailing.tasks")

# ── Data imports ──────────────────────────────────────────────────

from content.skills.sailing.sailing_task_registry import (
    TASK_REGISTRY,
    DBROW_TO_TASK_ID,
    DOCK_TASK_POOL,
)
from content.skills.sailing.sailing_task_defs import (
    TASK_SLOTS,
    IF_NOTICEBOARD,
    COMP_NOTICEBOARD_LIST,
    TASK_BOARD_SLOTS,
    TASK_BOARD_EVENTS_END,
    CS2_MAINMODAL_OPEN,
    CS2_TASK_BOARD_INIT,
    CS2_TASK_INFO_DRAW,
    IF_TASK_INFO,
    COMP_TASK_BOARD_POPUP,
    MSG_TASK_ACCEPTED,
    VB_CARRYING_CARGO,
    VB_LAST_CARGO_TAKEN,
    INV_WORN,
    CARGO_WORN_SLOT,
    SEQ_PICKUP_TABLE,
    SYNTH_CARGO_PICKUP,
    SYNTH_CARGO_PICKUP_DELAY,
    SYNTH_CARGO_DEPOSIT,
    SYNTH_TASK_COMPLETE,
    MSG_CARGO_PICKUP,
    MSG_CARGO_DEPOSIT,
    MSG_CARGO_DELIVER,
    MSG_TASK_REWARD,
    MSG_TASK_MASTER_THANKS,
    IF_OBJECTBOX,
    COMP_OBJECTBOX_ITEM,
    COMP_OBJECTBOX_TEXT,
    CARGO_ITEM_ZOOM,
    VP_TASKS_COMPLETED,
    VB_TASKS_COMPLETED_TODAY,
    NPC_TASK_MASTER_PORT_SARIM,
    NPC_TASK_MASTER_PANDEMONIUM,
    task_reward_xp,
)
from content.skills.sailing.sailing_defs import (
    DOCK_LIST,
    DOCK_BY_DBROW,
    VB_BUSY,
    DockDef,
)

# ── Constants ─────────────────────────────────────────────────────

TASK_BOARD_WIDGET_STRIDE = 6

MSG_TASK_CANCELLED = ("You have cancelled the <col=0090bc>{name}</col> "
                      "port task.")

CS2_OBJBOX_SETBUTTONS   = 2868
COMP_OBJECTBOX_CONTINUE = (193, 0)
EV_PAUSEBUTTON          = 1 << 0
CHAT_MODAL              = (162, 567)

COMP_COMBAT_TITLE       = (593, 3)
COMP_COMBAT_CATEGORY    = (593, 5)
CS2_PVP_ICONS           = 5224

INV_CARGOHOLD = 963
OBJ_COINS     = 995

# Multiloc-resolved ledger variants (all 23 dock ledgers resolve to these)
LOC_LEDGER_WITHDRAW = 60320   # dock_loading_bay_ledger_table_withdraw
LOC_LEDGER_DEPOSIT  = 60321   # dock_loading_bay_ledger_table_deposit

# Chat left (NPC dialog) components
IF_CHAT_LEFT            = 231
COMP_CHAT_LEFT_HEAD     = (231, 2)
COMP_CHAT_LEFT_NAME     = (231, 4)
COMP_CHAT_LEFT_TEXT     = (231, 6)
COMP_CHAT_LEFT_CONTINUE = (231, 5)
CHATHEAD_ANIM_HAPPY     = 567         # chathap1 (happy) — capture-confirmed
VB_CHATMODAL_UNCLAMP    = 10670       # varbit.sym: chatmodal_unclamp
CS2_CHATBOX_RESETBACKGROUND = 2379    # toplevel_chatbox_resetbackground
CS2_IF_SETTEXTALIGN     = 600         # if_settextalign(xalign, yalign, flags, com)

# Task master NPCs per dock dbrow (capture-confirmed subset,
# expand as more docks are captured).
TASK_MASTER_NPC: Dict[int, int] = {
    8587: NPC_TASK_MASTER_PORT_SARIM,     # Port Sarim
    8588: NPC_TASK_MASTER_PANDEMONIUM,     # Pandemonium
}


# ── Dock lookups ──────────────────────────────────────────────────

_DOCK_BY_NOTICEBOARD: Dict[int, DockDef] = {
    d.noticeboard_loc_id: d for d in DOCK_LIST
    if d.noticeboard_loc_id > 0
}

_DOCK_BY_LEDGER: Dict[int, DockDef] = {
    d.ledger_loc_id: d for d in DOCK_LIST
    if d.ledger_loc_id > 0
}

ALL_CARGO_OBJ_IDS: Set[int] = frozenset(
    t[5] for t in TASK_REGISTRY.values()
    if t[1] == 0 and t[5] > 0
)

# BAS set 24 (dttd_carrying_crate_ready) from bas_anim_data.py:
# (ready=4193, turn=4194, walk_f=4194, walk_b=4194,
#  walk_l=4194, walk_r=4194, run=7274)
_CARGO_BAS_OVERRIDE = {0: 4193, 1: 4194, 2: 4194, 3: 4194,
                       4: 4194, 5: 4194, 6: 7274}


def _refresh_appearance(session, server):
    """Recalculate worn_objs + hidden_wearpos from session.worn.

    Mirrors combat_equipment_ops._update_appearance but without
    needing an EquipCtx — reads wearpos2/wearpos3 directly from
    entity_defs.  Must be called after any worn[] mutation so that
    _build_appearance reads the correct item IDs and hides the
    correct identkit slots.
    """
    from api.combat.combat_weapon.combat_equipment import WEARPOS_BY_NAME
    pis = session.player_info_state
    pis.worn_objs = [
        session.worn[wp][0] if session.worn[wp] is not None else None
        for wp in range(12)
    ]
    hidden = set()
    for item in session.worn:
        if item is None:
            continue
        defn = server.entity_defs.objs.get(item[0])
        if defn is None:
            continue
        for key in ("wearpos2", "wearpos3"):
            name = defn.raw.get(key)
            if name:
                wp = WEARPOS_BY_NAME.get(name)
                if wp is not None:
                    hidden.add(wp)
    pis.hidden_wearpos = hidden
    pis.needs_appearance = True


# ═══════════════════════════════════════════════════════════════════
# SLOT HELPERS
# ═══════════════════════════════════════════════════════════════════

def _find_empty_slot(session) -> Optional[int]:
    """Return the first task slot (0-4) whose ID varbit is 0."""
    for slot_idx, vbs in TASK_SLOTS.items():
        if session.varps.get_varbit(vbs["id"]) == 0:
            return slot_idx
    return None


def _slot_holding_task(session, task_id: int) -> Optional[int]:
    """Return the slot index (0-4) that holds this task_id, or None."""
    for slot_idx, vbs in TASK_SLOTS.items():
        if session.varps.get_varbit(vbs["id"]) == task_id:
            return slot_idx
    return None


def _active_task_for_dock(session, dock_dbrow: int, field: str):
    """Find an active task matching a dock for pickup or delivery.

    field="cargo":    cargo_port match + TAKEN==0
    field="delivery": delivery_port match + TAKEN==1

    Returns (task_id, task_tuple, slot_index) or None.
    """
    cargo_mode = (field == "cargo")
    port_idx = 3 if cargo_mode else 4

    for slot_idx, vbs in TASK_SLOTS.items():
        task_id = session.varps.get_varbit(vbs["id"])
        if task_id == 0:
            continue
        task = TASK_REGISTRY.get(task_id)
        if task is None:
            continue
        if task[port_idx] != dock_dbrow:
            continue
        taken = session.varps.get_varbit(vbs["taken"])
        if cargo_mode and taken != 0:
            continue
        if not cargo_mode and taken != 1:
            continue
        return (task_id, task, slot_idx)
    return None


# ═══════════════════════════════════════════════════════════════════
# OBJECTBOX DIALOG
# ═══════════════════════════════════════════════════════════════════

def _show_objectbox(session, obj_id: int, text: str, callback=None):
    """Open objectbox (193) on chatbox modal with item + text."""
    from api.player_output.ui_api import (
        _open_sub, SUB_MODAL, run_client_script, if_set_events, if_set_text,
    )
    from api.player_output.output import _send
    from api.player_output.interfaces import build_if_set_object
    from net.protocol_defs_r239 import ServerProt

    run_client_script(session, 2379)  # chatbox_resetbackground (before open)
    _open_sub(session, IF_OBJECTBOX,
              CHAT_MODAL[0], CHAT_MODAL[1], SUB_MODAL, "objectbox")
    run_client_script(session, CS2_OBJBOX_SETBUTTONS,
                      "Click here to continue")
    if_set_events(session, COMP_OBJECTBOX_CONTINUE,
                  0, 1, EV_PAUSEBUTTON)
    _send(session, ServerProt.IF_SETOBJECT,
          build_if_set_object(COMP_OBJECTBOX_ITEM[0], COMP_OBJECTBOX_ITEM[1],
                              obj_id, CARGO_ITEM_ZOOM),
          "objectbox_item")
    if_set_text(session, COMP_OBJECTBOX_TEXT, text)
    session._objectbox_callback = callback


def _on_objectbox_continue(session, child, sub):
    """RESUME_PAUSEBUTTON for interface 193."""
    from api.player_output.ui_api import _close_sub
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "objectbox")
    cb = getattr(session, "_objectbox_callback", None)
    session._objectbox_callback = None
    if cb is not None:
        try:
            cb()
        except Exception:
            logger.exception(f"[{session.username}] objectbox cb failed")


# ═══════════════════════════════════════════════════════════════════
# NPC CHAT-LEFT DIALOG
# ═══════════════════════════════════════════════════════════════════

def _show_npc_dialog(session, npc_id: int, npc_name: str,
                     text: str, callback=None):
    """Open chat_left (231) with NPC chathead + text + continue.

    Capture-confirmed sequence (tick 195):
      chatmodal_unclamp=1 → cs2 2379 → if_opensub chat_left →
      if_setnpchead → if_setanim 567 → if_settext name →
      if_settext text → cs2 600 (textalign) → if_setevents
      PAUSEBUTTON → if_settext "Click here to continue"
    """
    from api.player_output.ui_api import (
        _open_sub, SUB_MODAL, run_client_script, if_set_events, if_set_text,
    )
    from api.player_output.output import _send, _flush_varps
    from api.player_output.interfaces import (
        build_if_set_npc_head, build_if_set_anim,
    )
    from net.protocol_defs_r239 import ServerProt

    # Unclamp the chatmodal slot so the NPC dialog renders at full size
    session.varps.set_varbit(VB_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)

    # Reset chatbox background before opening
    run_client_script(session, CS2_CHATBOX_RESETBACKGROUND)

    _open_sub(session, IF_CHAT_LEFT,
              CHAT_MODAL[0], CHAT_MODAL[1], SUB_MODAL, "chat_left")

    # NPC chathead model
    _send(session, ServerProt.IF_SETNPCHEAD,
          build_if_set_npc_head(COMP_CHAT_LEFT_HEAD[0],
                                COMP_CHAT_LEFT_HEAD[1], npc_id),
          f"npc_head_{npc_id}")

    # Chathead animation (happy expression for thank-you)
    _send(session, ServerProt.IF_SETANIM,
          build_if_set_anim(COMP_CHAT_LEFT_HEAD[0],
                            COMP_CHAT_LEFT_HEAD[1],
                            CHATHEAD_ANIM_HAPPY),
          "chathead_anim")

    # Name + text
    if_set_text(session, COMP_CHAT_LEFT_NAME, npc_name)
    if_set_text(session, COMP_CHAT_LEFT_TEXT, text)

    # Text alignment (cs2 600 = if_settextalign)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 16,
                      (COMP_CHAT_LEFT_TEXT[0] << 16) | COMP_CHAT_LEFT_TEXT[1])

    # Continue button — events + visible text
    if_set_events(session, COMP_CHAT_LEFT_CONTINUE,
                  -1, -1, EV_PAUSEBUTTON)
    if_set_text(session, COMP_CHAT_LEFT_CONTINUE, "Click here to continue")

    session._chat_left_callback = callback


def _on_chat_left_continue(session, child, sub):
    """RESUME_PAUSEBUTTON for interface 231."""
    from api.player_output.ui_api import _close_sub
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "chat_left")
    cb = getattr(session, "_chat_left_callback", None)
    session._chat_left_callback = None
    if cb is not None:
        try:
            cb()
        except Exception:
            logger.exception(f"[{session.username}] chat_left cb failed")


# ═══════════════════════════════════════════════════════════════════
# NOTICE BOARD — OPEN
# ═══════════════════════════════════════════════════════════════════

def open_task_board(session, dock: DockDef):
    """Open the task notice board for a dock."""
    from api.player_output.ui_api import (
        _open_sub, SUB_MODAL, run_client_script, if_set_events,
    )
    from api.player_output.interfaces import IfEvent

    pool = DOCK_TASK_POOL.get(dock.dbrow)
    if not pool:
        from api.player_output.ui_api import mes
        mes(session, "This notice board has no tasks available.")
        return

    board_dbrows = random.sample(pool, min(TASK_BOARD_SLOTS, len(pool)))
    while len(board_dbrows) < TASK_BOARD_SLOTS:
        board_dbrows.append(0)

    session._task_board_dbrows = board_dbrows
    session._task_board_dock = dock

    run_client_script(session, CS2_MAINMODAL_OPEN, -1, -3)
    _open_sub(session, IF_NOTICEBOARD, 161, 16, SUB_MODAL, "task_board")
    run_client_script(session, CS2_TASK_BOARD_INIT, *board_dbrows)
    if_set_events(session, COMP_NOTICEBOARD_LIST,
                  0, TASK_BOARD_EVENTS_END, IfEvent.Op1)

    logger.info(f"[{session.username}] Task board at {dock.name} "
                f"({len([d for d in board_dbrows if d])} tasks)")


# ═══════════════════════════════════════════════════════════════════
# TASK LIST CLICK → INFO POPUP
# ═══════════════════════════════════════════════════════════════════

def _on_task_board_click(session, op=1, sub=-1, **_):
    from api.player_output.ui_api import (
        _open_sub, SUB_OVERLAY, run_client_script,
    )
    board = getattr(session, "_task_board_dbrows", None)
    if board is None:
        return
    task_index = sub // TASK_BOARD_WIDGET_STRIDE
    if task_index < 0 or task_index >= len(board):
        return
    dbrow = board[task_index]
    if dbrow == 0:
        return

    _open_sub(session, IF_TASK_INFO,
              IF_NOTICEBOARD, COMP_TASK_BOARD_POPUP[1],
              SUB_OVERLAY, "task_info")
    packed_popup = (IF_NOTICEBOARD << 16) | COMP_TASK_BOARD_POPUP[1]
    run_client_script(session, CS2_TASK_INFO_DRAW,
                      packed_popup, dbrow, 0, 0)

    session.pending_count_input = (
        lambda count, _s=session, _d=dbrow:
            _on_task_accept_decline(_s, count, _d)
    )


# ═══════════════════════════════════════════════════════════════════
# ACCEPT / DECLINE
# ═══════════════════════════════════════════════════════════════════

def _on_task_accept_decline(session, count: int, dbrow: int):
    from api.player_output.ui_api import _close_sub, mes
    from api.player_output.output import _flush_varps

    _close_sub(session, IF_NOTICEBOARD, COMP_TASK_BOARD_POPUP[1],
               "task_info")

    if count == 1:
        task_id = DBROW_TO_TASK_ID.get(dbrow)
        if task_id is None:
            return
        task = TASK_REGISTRY.get(task_id)
        if task is None:
            return

        # ── Already holding this task? → cancel confirmation ──────
        existing_slot = _slot_holding_task(session, task_id)
        if existing_slot is not None:
            _show_cancel_confirm(session, task_id, task, existing_slot)
            return

        slot_idx = _find_empty_slot(session)
        if slot_idx is None:
            mes(session, "You already have the maximum number of "
                "active port tasks.")
            dock = getattr(session, "_task_board_dock", None)
            if dock is not None:
                open_task_board(session, dock)
            return

        slot_vbs = TASK_SLOTS[slot_idx]
        session.varps.set_varbit(slot_vbs["id"], task_id)
        _flush_varps(session)
        mes(session, MSG_TASK_ACCEPTED.format(name=task[7]))
        logger.info(f"[{session.username}] Accepted '{task[7]}' "
                    f"(id={task_id}) → slot {slot_idx}")

    dock = getattr(session, "_task_board_dock", None)
    if dock is not None:
        open_task_board(session, dock)


def _show_cancel_confirm(session, task_id, task, slot_idx):
    """Close the board and show the cancel confirmation chatmenu.

    Capture-confirmed sequence (tick 204):
      if_closesub 941:5 (info popup — already done by caller)
      runclientscript 2379 (chatbox_resetbackground)
      if_closesub 161:16 (task board)
      chatbox_multi_init "Cancel port task: {name}?"
        options: "Yes." / "Yes, and don't ask again." / "No."
    """
    from api.player_output.ui_api import _close_sub, run_client_script
    from api.player_output.dialogs import choice_dialog

    # Close the task board before opening the chatmenu
    run_client_script(session, 2379)  # toplevel_chatbox_resetbackground
    _close_sub(session, 161, 16, "task_board")

    task_name = task[7]
    title = f"Cancel port task: {task_name}?"
    options = ["Yes.", "Yes, and don't ask again.", "No."]

    def _on_cancel_choice(pick):
        _handle_cancel_choice(session, pick, task_id, task_name, slot_idx)

    choice_dialog(session, title, options, _on_cancel_choice)


def _handle_cancel_choice(session, pick, task_id, task_name, slot_idx):
    """Handle the cancel confirmation choice.

    pick=1: "Yes." — cancel and reopen board
    pick=2: "Yes, and don't ask again." — cancel + skip future confirms
    pick=3: "No." — reopen board without cancelling
    """
    from api.player_output.ui_api import mes
    from api.player_output.output import _flush_varps

    if pick in (1, 2):
        # Clear the slot
        slot_vbs = TASK_SLOTS[slot_idx]
        session.varps.set_varbit(slot_vbs["id"], 0)
        session.varps.set_varbit(slot_vbs["taken"], 0)
        session.varps.set_varbit(slot_vbs["delivered"], 0)
        _flush_varps(session)

        mes(session, MSG_TASK_CANCELLED.format(name=task_name))
        logger.info(f"[{session.username}] Cancelled '{task_name}' "
                    f"(id={task_id}) from slot {slot_idx}")

        # pick=2: "don't ask again" — TODO: needs a varbit to
        # suppress future cancel confirms. For now, same as pick=1.

    # Reopen the board (all three choices)
    dock = getattr(session, "_task_board_dock", None)
    if dock is not None:
        open_task_board(session, dock)


# ═══════════════════════════════════════════════════════════════════
# CARGO PICKUP
# ═══════════════════════════════════════════════════════════════════

def _do_cargo_pickup(session, server, task_id, task, slot_idx):
    from api.player_output.output import _flush_varps, _synth_sound
    from api.player_output.ui_api import mes, if_set_text, run_client_script
    from engine.game.inv import get_inv, inv_send
    from engine.game.player_queue import queue_action

    slot_vbs = TASK_SLOTS[slot_idx]
    cargo_obj_id = task[5]

    # Tick N+1
    session.varps.set_varbit(slot_vbs["taken"], 1)
    session.varps.set_varbit(VB_LAST_CARGO_TAKEN, 1)
    session.varps.set_varbit(VB_CARRYING_CARGO, 1)
    _flush_varps(session)
    session.varps.set_varbit(VB_BUSY, 1)
    _flush_varps(session)

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)

    worn = get_inv(session, INV_WORN)
    worn[CARGO_WORN_SLOT] = (cargo_obj_id, 1)
    inv_send(session, worn)
    _refresh_appearance(session, server)
    pis.set_bas_override(_CARGO_BAS_OVERRIDE)

    _synth_sound(session, SYNTH_CARGO_PICKUP,
                 delay=SYNTH_CARGO_PICKUP_DELAY)

    # Tick N+1: objectbox — VB_BUSY cleared on continue (tick N+2)
    def _pickup_tick2(session):
        cargo_name = _obj_display_name(server, cargo_obj_id)
        mes(session, MSG_CARGO_PICKUP.format(cargo=cargo_name))

        def _pickup_continue():
            session.varps.set_varbit(VB_BUSY, 0)
            _flush_varps(session)

        _show_objectbox(session, cargo_obj_id,
                        MSG_CARGO_PICKUP.format(cargo=cargo_name),
                        callback=_pickup_continue)
        if_set_text(session, COMP_COMBAT_TITLE, cargo_name)
        if_set_text(session, COMP_COMBAT_CATEGORY, "Category: Unarmed")
        combat_level = getattr(session.player_info_state,
                               "combat_level", 3)
        run_client_script(session, CS2_PVP_ICONS, combat_level)
        logger.info(f"[{session.username}] Picked up cargo: "
                    f"{cargo_name} (obj {cargo_obj_id})")

    queue_action(session, 1, _pickup_tick2)


# ═══════════════════════════════════════════════════════════════════
# CARGO DEPOSIT INTO HOLD
# ═══════════════════════════════════════════════════════════════════

def deposit_carried_cargo(session, server):
    """Deposit carried crate into cargo hold. Exported for hold patch."""
    from api.player_output.output import _flush_varps, _synth_sound
    from api.player_output.ui_api import mes
    from engine.game.inv import get_inv, inv_add, inv_send
    from engine.game.player_queue import queue_action

    worn = get_inv(session, INV_WORN)
    entry = worn[CARGO_WORN_SLOT]
    if entry is None:
        return
    cargo_obj_id = entry[0]

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)
    worn[CARGO_WORN_SLOT] = None
    inv_send(session, worn)
    _refresh_appearance(session, server)
    pis.set_bas_override(None)

    def _deposit_tick2(session):
        session.varps.set_varbit(VB_CARRYING_CARGO, 0)
        _flush_varps(session)
        mes(session, MSG_CARGO_DEPOSIT)
        _synth_sound(session, SYNTH_CARGO_DEPOSIT)
        cargo_inv = get_inv(session, INV_CARGOHOLD)
        inv_add(cargo_inv, server, cargo_obj_id, 1)
        inv_send(session, cargo_inv, other=True)
        logger.info(f"[{session.username}] Deposited cargo "
                    f"obj {cargo_obj_id}")

    queue_action(session, 1, _deposit_tick2)


# ═══════════════════════════════════════════════════════════════════
# CARGO WITHDRAW FROM HOLD TO WORN
# ═══════════════════════════════════════════════════════════════════

def withdraw_cargo_to_worn(session, server, slot: int, obj_id: int):
    """Withdraw cargo crate from hold to worn weapon slot."""
    from api.player_output.output import _flush_varps, _synth_sound
    from api.player_output.ui_api import _close_sub
    from content.skills.sailing.sailing_task_defs import (
        SYNTH_CARGO_WITHDRAW, SYNTH_HOLD_CLOSE_WITHDRAW,
    )
    from engine.game.inv import get_inv, inv_remove, inv_send
    from engine.game.player_queue import queue_action

    if session.varps.get_varbit(VB_CARRYING_CARGO) == 1:
        from api.player_output.ui_api import mes
        mes(session, "You are already carrying cargo.")
        return

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)

    worn = get_inv(session, INV_WORN)
    worn[CARGO_WORN_SLOT] = (obj_id, 1)
    inv_send(session, worn)
    _refresh_appearance(session, server)
    pis.set_bas_override(_CARGO_BAS_OVERRIDE)

    _synth_sound(session, SYNTH_CARGO_WITHDRAW)
    _synth_sound(session, SYNTH_HOLD_CLOSE_WITHDRAW)

    cargo_inv = get_inv(session, INV_CARGOHOLD)
    inv_remove(cargo_inv, obj_id, 1)
    inv_send(session, cargo_inv, other=True)

    _close_sub(session, 161, 74, "cargo_side")
    _close_sub(session, 161, 16, "cargo_main")

    def _withdraw_tick2(session):
        session.varps.set_varbit(VB_CARRYING_CARGO, 1)
        _flush_varps(session)

    queue_action(session, 1, _withdraw_tick2)


# ═══════════════════════════════════════════════════════════════════
# CARGO DELIVERY + REWARD
#
# Capture-confirmed:
# Tick N:  VB_LAST_CARGO_TAKEN=0, DELIVERED=1, VB_BUSY=1,
#          seq 832, synth 2739
# Tick N+1: clear CARRYING, increment counters, clear slot,
#           coins + XP + messages + objectbox
# Tick N+2: NPC dialog "Thanks, sailor."
# ═══════════════════════════════════════════════════════════════════

def _do_cargo_delivery(session, server, task_id, task, slot_idx, dock):
    """Execute the full cargo delivery + reward sequence."""
    from api.player_output.output import _flush_varps, _synth_sound
    from api.player_output.ui_api import mes
    from engine.game.inv import get_inv, inv_add, inv_send
    from engine.game.player_queue import queue_action
    from api.stats.stats import STAT_SAILING
    from api.skills.skill_xp import stat_advance

    slot_vbs = TASK_SLOTS[slot_idx]
    cargo_obj_id = task[5]
    task_name = task[7]
    task_level = task[2]
    dbrow = task[0]

    # ── Tick N: face + varbits + anim ─────────────────────────────
    session.varps.set_varbit(VB_LAST_CARGO_TAKEN, 0)
    session.varps.set_varbit(slot_vbs["delivered"], 1)
    _flush_varps(session)
    session.varps.set_varbit(VB_BUSY, 1)
    _flush_varps(session)

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)
    _synth_sound(session, SYNTH_CARGO_PICKUP,
                 delay=SYNTH_CARGO_PICKUP_DELAY)

    # ── Tick N+1: reward ──────────────────────────────────────────
    def _delivery_tick2(session):
        # Clear carrying state
        session.varps.set_varbit(VB_CARRYING_CARGO, 0)

        # Increment completion counters
        vp = session.varps
        vp.set_varp(VP_TASKS_COMPLETED,
                    vp.get_varp(VP_TASKS_COMPLETED) + 1)
        vp.set_varbit(VB_TASKS_COMPLETED_TODAY,
                      vp.get_varbit(VB_TASKS_COMPLETED_TODAY) + 1)

        # Clear slot
        vp.set_varbit(slot_vbs["id"], 0)
        vp.set_varbit(slot_vbs["taken"], 0)
        vp.set_varbit(slot_vbs["delivered"], 0)
        _flush_varps(session)

        # Coin reward — task_level * 100 is a placeholder;
        # TODO: capture actual coin amounts from live and replace.
        coins = _task_coin_reward(task_level)
        mes(session, MSG_TASK_REWARD.format(name=task_name, coins=coins))

        # Add coins to backpack
        backpack = get_inv(session, 93)
        inv_add(backpack, server, OBJ_COINS, coins)
        inv_send(session, backpack)

        # XP reward
        xp = task_reward_xp(dbrow)
        if xp > 0:
            stat_advance(session, STAT_SAILING, xp)

        # Clear worn slot + appearance
        worn = get_inv(session, INV_WORN)
        worn[CARGO_WORN_SLOT] = None
        inv_send(session, worn)
        _refresh_appearance(session, server)
        session.player_info_state.set_bas_override(None)

        # Completion synth
        _synth_sound(session, SYNTH_TASK_COMPLETE)

        # Objectbox dialog — VB_BUSY cleared on continue
        cargo_name = _obj_display_name(server, cargo_obj_id)

        def _delivery_continue():
            # VB_BUSY stays 1 — cleared when NPC dialog is dismissed
            _post_delivery_dialog(session, server, dock)

        _show_objectbox(
            session, cargo_obj_id,
            MSG_CARGO_DELIVER.format(cargo=cargo_name),
            callback=_delivery_continue,
        )

        logger.info(f"[{session.username}] Delivered '{task_name}': "
                    f"{coins} coins + {xp} XP")

    queue_action(session, 1, _delivery_tick2)


def _post_delivery_dialog(session, server, dock):
    """Tick N+2 continuation: NPC task master dialog."""
    from api.player_output.output import _flush_varps

    npc_id = TASK_MASTER_NPC.get(dock.dbrow)
    if npc_id is None:
        # No known task master NPC for this dock — clear busy + bail
        session.varps.set_varbit(VB_BUSY, 0)
        _flush_varps(session)
        return

    def _npc_dialog_done():
        session.varps.set_varbit(VB_BUSY, 0)
        _flush_varps(session)

    npc_name = _npc_display_name(server, npc_id)
    _show_npc_dialog(session, npc_id, npc_name, MSG_TASK_MASTER_THANKS,
                     callback=_npc_dialog_done)


def _task_coin_reward(level: int) -> int:
    """Compute coin reward from task level.

    Placeholder formula — needs capture verification per task.
    Gives modest rewards that scale with level:
      level  1 → 150 coins
      level 20 → 2000 coins
      level 50 → 5000 coins
      level 70 → 7000 coins
    """
    return max(100, level * 100)


# ═══════════════════════════════════════════════════════════════════
# LEDGER CLICK HANDLER
# ═══════════════════════════════════════════════════════════════════

def _on_ledger_click(session, dispatcher, info, server, **_):
    """oploc1 handler for resolved ledger variants (60320/60321).

    All dock ledgers are multilocs resolving to these two variants.
    info["base_id"] holds the dock-specific base loc (60322, 60324, ...)
    which maps to the dock in _DOCK_BY_LEDGER.
    """
    from api.player_output.ui_api import mes

    base_id = info.get("base_id", info["id"])
    dock = _DOCK_BY_LEDGER.get(base_id)
    if dock is None:
        return

    carrying = session.varps.get_varbit(VB_CARRYING_CARGO) == 1

    if carrying:
        result = _active_task_for_dock(session, dock.dbrow, "delivery")
        if result is not None:
            task_id, task, slot_idx = result
            _do_cargo_delivery(session, server, task_id, task,
                               slot_idx, dock)
            return
        mes(session, "You don't have a delivery for this port.")
        return

    result = _active_task_for_dock(session, dock.dbrow, "cargo")
    if result is None:
        mes(session, "You don't have a task to pick up cargo here.")
        return
    task_id, task, slot_idx = result
    _do_cargo_pickup(session, server, task_id, task, slot_idx)


# ═══════════════════════════════════════════════════════════════════
# NOTICEBOARD LOC HANDLER
# ═══════════════════════════════════════════════════════════════════

def _on_noticeboard_click(session, dispatcher, info, **_):
    loc_id = info["id"] if isinstance(info, dict) else getattr(info, "id", 0)
    dock = _DOCK_BY_NOTICEBOARD.get(loc_id)
    if dock is None:
        return
    open_task_board(session, dock)


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def _obj_display_name(server, obj_id: int) -> str:
    defn = server.entity_defs.objs.get(obj_id)
    if defn and defn.name:
        return defn.name
    return f"cargo-{obj_id}"


def _npc_display_name(server, npc_id: int) -> str:
    defn = server.entity_defs.npcs.get(npc_id)
    if defn and defn.name:
        return defn.name
    return f"NPC-{npc_id}"


# ═══════════════════════════════════════════════════════════════════
# REGISTRATION
# ═══════════════════════════════════════════════════════════════════

def register_tasks(bus, server):
    """Wire all task handlers onto the event bus."""
    from api.script.script_dsl import on_if_button_id
    from api.player_output.dialogs import register_pausebutton_handler

    # Noticeboard loc clicks
    for loc_id in _DOCK_BY_NOTICEBOARD:
        bus.subscribe("loc_op1", loc_id, _on_noticeboard_click)

    # Task list clicks: if_button 941:3
    on_if_button_id(bus, IF_NOTICEBOARD, COMP_NOTICEBOARD_LIST[1],
                    _on_task_board_click)

    # Ledger loc clicks — all dock ledgers are multilocs that resolve
    # to 60320 (withdraw) or 60321 (deposit).  Register for the two
    # resolved variants; the handler reads info["base_id"] for the dock.
    _ledger_handler = (
        lambda session, dispatcher, info, _s=server, **kw:
            _on_ledger_click(session, dispatcher, info, _s, **kw)
    )
    bus.subscribe("loc_op1", LOC_LEDGER_WITHDRAW, _ledger_handler)
    bus.subscribe("loc_op1", LOC_LEDGER_DEPOSIT, _ledger_handler)

    # Pausebutton handlers
    register_pausebutton_handler(IF_OBJECTBOX, _on_objectbox_continue)
    register_pausebutton_handler(IF_CHAT_LEFT, _on_chat_left_continue)

    logger.info(f"Sailing tasks: {len(_DOCK_BY_NOTICEBOARD)} noticeboards "
                f"+ {len(_DOCK_BY_LEDGER)} ledgers + board click + "
                f"objectbox + chat_left registered (sittings 1-3)")
