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

Task metadata and dock pools are read from the configured packed cache.

Install: content/skills/sailing/sailing_tasks.py
"""

from __future__ import annotations

from net import interface_output
import logging
import random
from typing import TYPE_CHECKING, Dict, Optional

if TYPE_CHECKING:
    pass

logger = logging.getLogger("rsprox.sailing.tasks")

# ── Data imports ──────────────────────────────────────────────────

from api.config import refs
from api.mechanics.task_slots import TaskSlot
from api.sailing.cargo import active_cargo_capacity, cargo_inventory_id
from api.sailing.port_task_tables import PortTaskTables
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

EV_PAUSEBUTTON          = 1 << 0
CHAT_MODAL              = (162, 568)

COMP_COMBAT_TITLE       = refs.components.combat_interface_title
COMP_COMBAT_CATEGORY    = refs.components.combat_interface_category
CS2_PVP_ICONS           = refs.client_scripts.pvp_icons_comlevelrange

OBJ_COINS     = 995

# Multiloc-resolved ledger variants (all 23 dock ledgers resolve to these)
LOC_LEDGER_WITHDRAW = 60320   # dock_loading_bay_ledger_table_withdraw
LOC_LEDGER_DEPOSIT  = 60321   # dock_loading_bay_ledger_table_deposit

# Chat left (NPC dialog) components
IF_CHAT_LEFT            = refs.interfaces.chat_left
COMP_CHAT_LEFT_HEAD     = refs.components.chat_left_head
COMP_CHAT_LEFT_NAME     = refs.components.chat_left_name
COMP_CHAT_LEFT_TEXT     = refs.components.chat_left_text
COMP_CHAT_LEFT_CONTINUE = refs.components.chat_left_continue
CHATHEAD_ANIM_HAPPY     = 567         # chathap1 (happy) — capture-confirmed
VB_CHATMODAL_UNCLAMP    = refs.varbits.chatmodal_unclamp       # varbit.sym: chatmodal_unclamp
CS2_CHATBOX_RESETBACKGROUND = refs.client_scripts.toplevel_chatbox_resetbackground    # toplevel_chatbox_resetbackground
CS2_IF_SETTEXTALIGN     = refs.client_scripts.if_settextalign         # if_settextalign(xalign, yalign, flags, com)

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

# Shared immutable catalog bound by register_tasks. Rewards and task-state
# transitions remain owned by the existing handlers.
_task_tables: PortTaskTables | None = None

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


def _active_task_for_dock(session, dock_dbrow: int, field: str, *, cargo_obj_id=None):
    """Find an active task matching a dock for pickup or delivery.

    field="cargo":    cargo_port match + TAKEN==0
    field="delivery": delivery_port match + TAKEN==1

    Returns (task_id, descriptor, slot_index) or None.
    """
    cargo_mode = (field == "cargo")
    if _task_tables is None:
        return None

    for slot_idx, vbs in TASK_SLOTS.items():
        task_id = session.varps.get_varbit(vbs["id"])
        if task_id == 0:
            continue
        task = _task_tables.by_id.get(task_id)
        if task is None or task.cargo_item_id is None:
            continue
        port = task.cargo_port if cargo_mode else task.ending_port
        if port != dock_dbrow or (cargo_obj_id is not None and task.cargo_item_id != cargo_obj_id):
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

def _show_objectbox(session, obj_id, text, callback=None):
    from api.player_output.dialogs import item_statement

    item_statement(session, obj_id, text, callback, announce=False)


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

    # Unclamp the chatmodal slot so the NPC dialog renders at full size
    session.varps.set_varbit(VB_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)

    # Reset chatbox background before opening
    run_client_script(session, CS2_CHATBOX_RESETBACKGROUND)

    _open_sub(session, IF_CHAT_LEFT,
              CHAT_MODAL[0], CHAT_MODAL[1], SUB_MODAL, "chat_left")

    # NPC chathead model
    _send(session, *interface_output.set_npc_head(COMP_CHAT_LEFT_HEAD[0],
                                COMP_CHAT_LEFT_HEAD[1], npc_id),
          f"npc_head_{npc_id}")

    # Chathead animation (happy expression for thank-you)
    _send(session, *interface_output.set_anim(COMP_CHAT_LEFT_HEAD[0],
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
        _open_sub, SUB_MODAL, run_client_script, if_set_events, _note_open_modal,
    )
    from api.player_output.interfaces import IfEvent

    pool = _task_tables.rows_by_starting_port.get(dock.dbrow) if _task_tables is not None else None
    if not pool:
        from api.player_output.ui_api import mes
        mes(session, "This notice board has no tasks available.")
        return

    board_dbrows = random.sample(pool, min(TASK_BOARD_SLOTS, len(pool)))
    while len(board_dbrows) < TASK_BOARD_SLOTS:
        board_dbrows.append(0)

    _forget_task_board(session)
    session._task_cancel_token = None
    session._task_board_dbrows = board_dbrows
    session._task_board_dock = dock

    run_client_script(session, CS2_MAINMODAL_OPEN, -1, -3)
    _open_sub(session, IF_NOTICEBOARD, 161, 16, SUB_MODAL, "task_board")
    _note_open_modal(session, IF_NOTICEBOARD)
    run_client_script(session, CS2_TASK_BOARD_INIT, *board_dbrows)
    if_set_events(session, COMP_NOTICEBOARD_LIST,
                  0, TASK_BOARD_EVENTS_END, IfEvent.Op1)

    logger.info(f"[{session.username}] Task board at {dock.name} "
                f"({len([d for d in board_dbrows if d])} tasks)")


# ═══════════════════════════════════════════════════════════════════
# TASK LIST CLICK → INFO POPUP
# ═══════════════════════════════════════════════════════════════════

def _forget_task_board(session, **_):
    callback = getattr(session, "_task_board_callback", None)
    if callback is not None and getattr(session, "pending_count_input", None) is callback:
        session.pending_count_input = None
    session._task_board_callback = None
    session._task_board_dbrows = None
    session._task_board_dock = None


def _task_board_open(session):
    return IF_NOTICEBOARD in (getattr(session, "open_modal_ifaces", ()) or ())


def _on_task_board_click(session, op=1, sub=-1, **_):
    from api.player_output.ui_api import (
        _open_sub, SUB_OVERLAY, run_client_script,
    )
    board = getattr(session, "_task_board_dbrows", None)
    if board is None or op != 1 or not _task_board_open(session):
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

    def resume(count):
        if (getattr(session, "_task_board_callback", None) is not resume
                or getattr(session, "_task_board_dbrows", None) is not board
                or not _task_board_open(session)):
            return
        session._task_board_callback = None
        _on_task_accept_decline(session, count, dbrow)

    session._task_board_callback = resume
    session.pending_count_input = resume


# ═══════════════════════════════════════════════════════════════════
# ACCEPT / DECLINE
# ═══════════════════════════════════════════════════════════════════

def _on_task_accept_decline(session, count: int, dbrow: int):
    from api.player_output.ui_api import _close_sub, mes
    from api.player_output.output import _flush_varps

    board = getattr(session, "_task_board_dbrows", None)
    if not _task_board_open(session) or board is None or dbrow not in board:
        return
    _close_sub(session, IF_NOTICEBOARD, COMP_TASK_BOARD_POPUP[1],
               "task_info")

    if count == 1:
        task = _task_tables.by_row.get(dbrow) if _task_tables is not None else None
        if task is None:
            return
        task_id = task.task_id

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
        TaskSlot.reset(session.varps, slot_vbs, task_id)
        _flush_varps(session)
        mes(session, MSG_TASK_ACCEPTED.format(name=task.name))
        logger.info(f"[{session.username}] Accepted '{task.name}' "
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
    run_client_script(session, refs.client_scripts.toplevel_chatbox_resetbackground)  # toplevel_chatbox_resetbackground
    _close_sub(session, 161, 16, "task_board")
    dock = getattr(session, "_task_board_dock", None)
    _forget_task_board(session)
    session.open_modal_ifaces = [iface for iface in session.open_modal_ifaces
                                 if iface != IF_NOTICEBOARD]
    token = session._task_cancel_token = object()
    expected = TaskSlot.read(session.varps, TASK_SLOTS[slot_idx])

    task_name = task.name
    title = f"Cancel port task: {task_name}?"
    options = ["Yes.", "Yes, and don't ask again.", "No."]

    def _on_cancel_choice(pick):
        if getattr(session, "_task_cancel_token", None) is not token:
            return
        session._task_cancel_token = None
        if getattr(session, "open_modal_ifaces", ()):
            return
        _handle_cancel_choice(session, pick, task_id, task_name, slot_idx, dock, expected)

    choice_dialog(session, title, options, _on_cancel_choice)


def _handle_cancel_choice(session, pick, task_id, task_name, slot_idx, dock, expected):
    """Handle the cancel confirmation choice.

    pick=1: "Yes." — cancel and reopen board
    pick=2: "Yes, and don't ask again." — cancel + skip future confirms
    pick=3: "No." — reopen board without cancelling
    """
    from api.player_output.ui_api import mes
    from api.player_output.output import _flush_varps

    if pick not in (1, 2, 3):
        return
    if pick in (1, 2):
        slot_vbs = TASK_SLOTS[slot_idx]
        if TaskSlot.read(session.varps, slot_vbs) != expected or expected.task_id != task_id:
            return
        TaskSlot.reset(session.varps, slot_vbs)
        _flush_varps(session)

        mes(session, MSG_TASK_CANCELLED.format(name=task_name))
        logger.info(f"[{session.username}] Cancelled '{task_name}' "
                    f"(id={task_id}) from slot {slot_idx}")

        # pick=2: "don't ask again" — TODO: needs a varbit to
        # suppress future cancel confirms. For now, same as pick=1.

    # Reopen the original board (all three choices)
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
    cargo_obj_id = task.cargo_item_id
    if cargo_obj_id is None:
        return
    state = TaskSlot.read(session.varps, slot_vbs)
    worn = get_inv(session, INV_WORN)
    if state.task_id != task_id or state.taken or state.delivered:
        return
    if session.varps.get_varbit(VB_CARRYING_CARGO) or worn[CARGO_WORN_SLOT] is not None:
        mes(session, "You cannot pick up any cargo as your hands are full.")
        return

    # Tick N+1
    session.varps.set_varbit(slot_vbs["taken"], 1)
    session.varps.set_varbit(VB_LAST_CARGO_TAKEN, 1)
    session.varps.set_varbit(VB_CARRYING_CARGO, 1)
    _flush_varps(session)
    session.varps.set_varbit(VB_BUSY, 1)
    _flush_varps(session)

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)

    worn[CARGO_WORN_SLOT] = (cargo_obj_id, 1)
    inv_send(session, worn)
    _refresh_appearance(session, server)
    pis.set_bas_override(_CARGO_BAS_OVERRIDE)

    _synth_sound(session, SYNTH_CARGO_PICKUP,
                 delay=SYNTH_CARGO_PICKUP_DELAY)

    # Tick N+1: objectbox — VB_BUSY cleared on continue (tick N+2)
    def _pickup_tick2(session):
        if (TaskSlot.read(session.varps, slot_vbs).task_id != task_id
                or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)):
            session.varps.set_varbit(VB_BUSY, 0)
            _flush_varps(session)
            return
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
    if entry is None or entry[0] not in server.sailing_port_task_tables.cargo_item_ids:
        return
    cargo_obj_id = entry[0]
    cargo_inv = get_inv(session, cargo_inventory_id(session))
    capacity = active_cargo_capacity(session, server)
    if inv_add(cargo_inv, server, cargo_obj_id, 1, slot_limit=capacity) != 1:
        mes(session, "Your cargo hold is too full to hold any more cargo.")
        return

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)
    worn[CARGO_WORN_SLOT] = None
    inv_send(session, worn)
    inv_send(session, cargo_inv, other=True)
    _refresh_appearance(session, server)
    pis.set_bas_override(None)
    session.varps.set_varbit(VB_CARRYING_CARGO, 0)
    _flush_varps(session)

    def _deposit_tick2(session):
        mes(session, MSG_CARGO_DEPOSIT)
        _synth_sound(session, SYNTH_CARGO_DEPOSIT)
        logger.info(f"[{session.username}] Deposited cargo "
                    f"obj {cargo_obj_id}")

    queue_action(session, 1, _deposit_tick2)


# ═══════════════════════════════════════════════════════════════════
# CARGO WITHDRAW FROM HOLD TO WORN
# ═══════════════════════════════════════════════════════════════════

def withdraw_cargo_to_worn(session, server, slot: int, obj_id: int):
    """Withdraw cargo crate from hold to worn weapon slot."""
    from api.player_output.output import _flush_varps, _synth_sound
    from api.player_output.ui_api import _close_sub, mes
    from content.skills.sailing.sailing_task_defs import (
        SYNTH_CARGO_WITHDRAW, SYNTH_HOLD_CLOSE_WITHDRAW,
    )
    from engine.game.inv import get_inv, inv_send

    worn = get_inv(session, INV_WORN)
    if session.varps.get_varbit(VB_CARRYING_CARGO) == 1 or worn[CARGO_WORN_SLOT] is not None:
        mes(session, "You cannot pick up any cargo as your hands are full.")
        return

    cargo_inv = get_inv(session, cargo_inventory_id(session))
    entry = cargo_inv[slot]
    if entry is None or entry[0] != obj_id:
        return

    pis = session.player_info_state
    pis.set_sequence(SEQ_PICKUP_TABLE)

    cargo_inv[slot] = (obj_id, entry[1] - 1) if entry[1] > 1 else None
    worn[CARGO_WORN_SLOT] = (obj_id, 1)
    inv_send(session, worn)
    _refresh_appearance(session, server)
    pis.set_bas_override(_CARGO_BAS_OVERRIDE)

    _synth_sound(session, SYNTH_CARGO_WITHDRAW)
    _synth_sound(session, SYNTH_HOLD_CLOSE_WITHDRAW)

    inv_send(session, cargo_inv, other=True)

    _close_sub(session, 161, 74, "cargo_side")
    _close_sub(session, 161, 16, "cargo_main")

    session.varps.set_varbit(VB_CARRYING_CARGO, 1)
    _flush_varps(session)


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
    from engine.game.inv import get_inv, inv_add, inv_has_space, inv_send
    from engine.game.player_queue import queue_action
    from api.stats.stats import STAT_SAILING
    from api.skills.skill_xp import stat_advance

    slot_vbs = TASK_SLOTS[slot_idx]
    cargo_obj_id = task.cargo_item_id
    if cargo_obj_id is None:
        return
    task_name = task.name
    task_level = task.level_required
    dbrow = task.row_id
    state = TaskSlot.read(session.varps, slot_vbs)
    worn = get_inv(session, INV_WORN)
    if (state.task_id != task_id or state.taken != 1
            or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)
            or session.varps.get_varbit(VB_CARRYING_CARGO) != 1
            or getattr(session, "_pending_task_delivery", None) is not None):
        return
    # Do not consume the task or cargo if the existing reward cannot fit.
    coins = _task_coin_reward(task_level)
    backpack = get_inv(session, 93)
    if not inv_has_space(backpack, server, OBJ_COINS, coins):
        mes(session, "You need space in your inventory for the reward.")
        return
    token = session._pending_task_delivery = object()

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
    expected = TaskSlot.read(session.varps, slot_vbs)

    def _delivery_tick2(session):
        if getattr(session, "_pending_task_delivery", None) is not token:
            return
        session._pending_task_delivery = None
        current = TaskSlot.read(session.varps, slot_vbs)
        worn = get_inv(session, INV_WORN)
        backpack = get_inv(session, 93)
        if (current != expected or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)
                or session.varps.get_varbit(VB_CARRYING_CARGO) != 1
                or not inv_has_space(backpack, server, OBJ_COINS, coins)):
            if current == expected:
                session.varps.set_varbit(slot_vbs["delivered"], 0)
            session.varps.set_varbit(VB_BUSY, 0)
            _flush_varps(session)
            return
        # Clear carrying state
        session.varps.set_varbit(VB_CARRYING_CARGO, 0)

        # Increment completion counters
        vp = session.varps
        vp.set_varp(VP_TASKS_COMPLETED,
                    vp.get_varp(VP_TASKS_COMPLETED) + 1)
        vp.set_varbit(VB_TASKS_COMPLETED_TODAY,
                      vp.get_varbit(VB_TASKS_COMPLETED_TODAY) + 1)

        # Clear slot
        TaskSlot.reset(vp, slot_vbs)
        _flush_varps(session)

        # Coin reward remains the existing placeholder formula.
        mes(session, MSG_TASK_REWARD.format(name=task_name, coins=coins))

        # Add coins to backpack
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
    from engine.game.inv import get_inv

    base_id = info.get("base_id", info["id"])
    dock = _DOCK_BY_LEDGER.get(base_id)
    if dock is None:
        return

    carrying = session.varps.get_varbit(VB_CARRYING_CARGO) == 1

    if carrying:
        entry = get_inv(session, INV_WORN)[CARGO_WORN_SLOT]
        if entry is None or entry[1] != 1:
            return
        result = _active_task_for_dock(session, dock.dbrow, "delivery", cargo_obj_id=entry[0])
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
    from api.script.script_dsl import on_if_button_id, on_if_close_id
    from api.player_output.dialogs import register_pausebutton_handler

    global _task_tables
    _task_tables = server.sailing_port_task_tables

    # Noticeboard loc clicks
    for loc_id in _DOCK_BY_NOTICEBOARD:
        bus.subscribe("loc_op1", loc_id, _on_noticeboard_click)

    # Task list clicks: if_button 941:3
    on_if_button_id(bus, IF_NOTICEBOARD, COMP_NOTICEBOARD_LIST[1],
                    _on_task_board_click)
    on_if_close_id(bus, IF_NOTICEBOARD, _forget_task_board)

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
    register_pausebutton_handler(IF_CHAT_LEFT, _on_chat_left_continue)

    logger.info(f"Sailing tasks: {len(_DOCK_BY_NOTICEBOARD)} noticeboards "
                f"+ {len(_DOCK_BY_LEDGER)} ledgers + board click + "
                f"objectbox + chat_left registered (sittings 1-3)")
