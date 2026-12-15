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

import logging
import random
from functools import partial
from typing import Dict, Optional

logger = logging.getLogger("rsprox.sailing.tasks")

# ── Data imports ──────────────────────────────────────────────────

from api.config import refs
from api.player_output.dialogs import npc_dialogue as _show_npc_dialog
from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND, WEARPOS_RIGHTHAND as CARGO_WORN_SLOT
from engine.game.inv import INV_INVENTORY, INV_WORN
from api.mechanics.task_slots import TaskSlot
from api.sailing.cargo import INV_CARGO_HOLD, active_cargo_capacity, cargo_inventory_id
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
)
from api.sailing.dock_definitions import DOCK_LIST, DockDef
from content.skills.sailing.sailing_defs import VB_BUSY

# ── Constants ─────────────────────────────────────────────────────

TASK_BOARD_WIDGET_STRIDE = 6

MSG_TASK_CANCELLED = ("You have cancelled the <col=0090bc>{name}</col> "
                      "port task.")


COMP_COMBAT_TITLE       = refs.components.combat_interface_title
COMP_COMBAT_CATEGORY    = refs.components.combat_interface_category
CS2_PVP_ICONS           = refs.client_scripts.pvp_icons_comlevelrange

OBJ_COINS     = 995

# Chat left (NPC dialog) components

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


def _tasks_for_dock(session, dock_dbrow: int, field: str, *, tables: PortTaskTables, cargo_obj_id=None):
    """Yield held courier tasks with cargo available at the clicked port."""
    for slot_idx, vbs in TASK_SLOTS.items():
        state = TaskSlot.read(session.varps, vbs)
        task = tables.by_id.get(state.task_id)
        if task is None or state.task_id == 0 or not task.cargo_amount:
            continue
        if field == "cargo":
            if task.cargo_port == dock_dbrow and state.can_collect(task.cargo_amount):
                yield state.task_id, task, slot_idx
        elif (task.ending_port == dock_dbrow and task.cargo_item_id == cargo_obj_id
              and state.can_deliver(task.cargo_amount)):
            yield state.task_id, task, slot_idx


def _cargo_task_slots(session, tables, cargo_obj_id):
    for index, fields in TASK_SLOTS.items():
        state = TaskSlot.read(session.varps, fields)
        task = tables.by_id.get(state.task_id)
        if state.task_id and task and task.cargo_item_id == cargo_obj_id and state.can_deliver(task.cargo_amount):
            yield index


_CRATE_NUMBERS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def _more_crates(left, verb):
    if left == 0:
        return ""
    if left == 1:
        return f" There is one more crate of this type to {verb}."
    count = _CRATE_NUMBERS[left] if left < len(_CRATE_NUMBERS) else left
    return f" There are {count} more crates of this type to {verb}."


def _courier_position(session):
    return tuple(getattr(session, field, None)
                 for field in ("cur_x", "cur_z", "cur_level", "worldentity_ride"))


def cancel_courier_action(session):
    """Discard courier feedback or an uncommitted delivery before closing or saving."""
    if getattr(session, "_courier_action", None) is None:
        return False
    session._courier_action = None
    session.varps.set_varbit(VB_BUSY, 0)
    return True


def _close_courier_action(session, **_):
    if cancel_courier_action(session):
        from api.player_output.output import _flush_varps

        _flush_varps(session)


def _set_carried_cargo(session, carrying, *, slot_idx=None):
    session.varps.set_varbit(VB_LAST_CARGO_TAKEN, slot_idx + 1 if carrying and slot_idx is not None else 0)
    session.varps.set_varbit(VB_CARRYING_CARGO, int(carrying))


def _restore_courier_cargo(session, tables, **_):
    """Restore carried appearance and retry the old one-tick delivery marker."""
    from api.player_output.output import _flush_varps
    from engine.game.inv import get_inv

    if session.varps.get_varbit(VB_CARRYING_CARGO) != 1:
        return
    entry = get_inv(session, INV_WORN)[CARGO_WORN_SLOT]
    if entry is None or entry[1] != 1 or entry[0] not in tables.cargo_item_ids:
        return
    session.player_info_state.set_bas_override(_CARGO_BAS_OVERRIDE)
    if session.varps.get_varbit(VB_LAST_CARGO_TAKEN) or not session.varps.get_varbit(VB_BUSY):
        return
    # The old delivery wrote delivered=1 and last-cargo=0 before removing the
    # only crate. New deliveries commit both together and save no courier busy bit.
    legacy = []
    for index, fields in TASK_SLOTS.items():
        state = TaskSlot.read(session.varps, fields)
        task = tables.by_id.get(state.task_id)
        if state.task_id and task and task.cargo_item_id == entry[0]:
            if state.taken == state.delivered == 1:
                legacy.append((index, fields))
    if len(legacy) == 1 and not any(_cargo_task_slots(session, tables, entry[0])):
        index, fields = legacy[0]
        session.varps.set_varbit(fields["delivered"], 0)
        _set_carried_cargo(session, True, slot_idx=index)
        session.varps.set_varbit(VB_BUSY, 0)
        _flush_varps(session)


# ═══════════════════════════════════════════════════════════════════
# OBJECTBOX DIALOG
# ═══════════════════════════════════════════════════════════════════

def _show_objectbox(session, obj_id, text, callback=None):
    from api.player_output.dialogs import item_statement

    item_statement(session, obj_id, text, callback, announce=False)


# ═══════════════════════════════════════════════════════════════════
# NOTICE BOARD — OPEN
# ═══════════════════════════════════════════════════════════════════

def open_task_board(session, dock: DockDef, tables: PortTaskTables):
    """Open the task notice board for a dock."""
    from api.player_output.ui_api import (
        _open_sub, SUB_MODAL, run_client_script, if_set_events, _note_open_modal,
    )
    from api.player_output.interfaces import IfEvent

    pool = tables.rows_by_starting_port.get(dock.dbrow)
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


def _on_task_board_click(session, op=1, sub=-1, *, server, **_):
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
        _on_task_accept_decline(session, count, dbrow, server)

    session._task_board_callback = resume
    session.pending_count_input = resume


# ═══════════════════════════════════════════════════════════════════
# ACCEPT / DECLINE
# ═══════════════════════════════════════════════════════════════════

def _on_task_accept_decline(session, count: int, dbrow: int, server):
    from api.player_output.ui_api import _close_sub, mes
    from api.player_output.output import _flush_varps

    board = getattr(session, "_task_board_dbrows", None)
    if not _task_board_open(session) or board is None or dbrow not in board:
        return
    _close_sub(session, IF_NOTICEBOARD, COMP_TASK_BOARD_POPUP[1],
               "task_info")

    tables = server.sailing_content.port_tasks
    if count == 1:
        task = tables.by_row.get(dbrow)
        if task is None:
            return
        task_id = task.task_id

        # ── Already holding this task? → cancel confirmation ──────
        existing_slot = _slot_holding_task(session, task_id)
        if existing_slot is not None:
            _show_cancel_confirm(session, task_id, task, existing_slot, server)
            return

        slot_idx = _find_empty_slot(session)
        if slot_idx is None:
            mes(session, "You already have the maximum number of "
                "active port tasks.")
            dock = getattr(session, "_task_board_dock", None)
            if dock is not None:
                open_task_board(session, dock, tables)
            return

        slot_vbs = TASK_SLOTS[slot_idx]
        TaskSlot.reset(session.varps, slot_vbs, task_id)
        _flush_varps(session)
        mes(session, MSG_TASK_ACCEPTED.format(name=task.name))
        logger.info(f"[{session.username}] Accepted '{task.name}' "
                    f"(id={task_id}) → slot {slot_idx}")

    dock = getattr(session, "_task_board_dock", None)
    if dock is not None:
        open_task_board(session, dock, tables)


def _show_cancel_confirm(session, task_id, task, slot_idx, server):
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
        _handle_cancel_choice(session, pick, task, slot_idx, dock, expected, server)

    choice_dialog(session, title, options, _on_cancel_choice)


def _handle_cancel_choice(session, pick, task, slot_idx, dock, expected, server):
    """Handle the cancel confirmation choice.

    pick=1: "Yes." — cancel and reopen board
    pick=2: "Yes, and don't ask again." — cancel + skip future confirms
    pick=3: "No." — reopen board without cancelling
    """
    from api.player_output.ui_api import mes
    from api.player_output.output import _flush_varps

    if pick not in (1, 2, 3):
        return
    tables = server.sailing_content.port_tasks
    if pick in (1, 2):
        task_id, task_name = task.task_id, task.name
        slot_vbs = TASK_SLOTS[slot_idx]
        if TaskSlot.read(session.varps, slot_vbs) != expected or expected.task_id != task_id:
            return
        if expected.can_deliver(task.cargo_amount) and not _return_cancelled_cargo(session, server, task, slot_idx, expected):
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
        open_task_board(session, dock, tables)


def _return_cancelled_cargo(session, server, task, slot_idx, state):
    from api.player_output.ui_api import mes
    from engine.game.inv import get_inv, inv_count, inv_remove, inv_send

    item_id = task.cargo_item_id
    worn = get_inv(session, INV_WORN)
    carried = worn[CARGO_WORN_SLOT] == (item_id, 1)
    holds = [inv for inv_id in INV_CARGO_HOLD.values()
             if (inv := session.invs.get(inv_id)) is not None and inv_count(inv, item_id)]
    if (carried or holds) and any(index != slot_idx for index in
                                 _cargo_task_slots(session, server.sailing_content.port_tasks, item_id)):
        mes(session, "Deliver your shared cargo before cancelling this task.")
        return False

    remaining = state.taken - state.delivered
    if carried:
        worn[CARGO_WORN_SLOT] = None
        _set_carried_cargo(session, False)
        inv_send(session, worn)
        _refresh_appearance(session, server)
        session.player_info_state.set_bas_override(None)
        remaining -= 1
    for hold in holds:
        if remaining == 0:
            break
        remaining -= inv_remove(hold, item_id, remaining)
        if hold.inv_id == cargo_inventory_id(session):
            inv_send(session, hold, other=True)
    return True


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
    if (state.task_id != task_id or not state.can_collect(task.cargo_amount)
            or getattr(session, "_courier_action", None) is not None):
        return
    if (session.varps.get_varbit(VB_CARRYING_CARGO) or worn[CARGO_WORN_SLOT] is not None
            or worn[WEARPOS_LEFTHAND] is not None):
        mes(session, "You cannot pick up any cargo as your hands are full.")
        return

    # Tick N+1
    token = session._courier_action = object()
    session.varps.set_varbit(slot_vbs["taken"], state.taken + 1)
    _set_carried_cargo(session, True, slot_idx=slot_idx)
    # TSPS Ledger.PortTasks.js LAST_SLOT_ATTRIBUTE is session-only pickup
    # history, independent of the carried marker cleared by putting cargo down.
    session._last_cargo_slot = slot_idx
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
        if getattr(session, "_courier_action", None) is not token:
            return
        if (TaskSlot.read(session.varps, slot_vbs).task_id != task_id
                or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)):
            _close_courier_action(session)
            return
        cargo_name = _obj_display_name(server, cargo_obj_id)
        text = (MSG_CARGO_PICKUP.format(cargo=cargo_name.lower())
                + _more_crates(task.cargo_amount - state.taken - 1, "collect"))
        mes(session, text)

        def _pickup_continue():
            if getattr(session, "_courier_action", None) is token:
                _close_courier_action(session)

        _show_objectbox(session, cargo_obj_id, text, callback=_pickup_continue)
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
    if entry is None or entry[1] != 1 or entry[0] not in server.sailing_content.port_tasks.cargo_item_ids:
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
    _set_carried_cargo(session, False)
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
    if (session.varps.get_varbit(VB_CARRYING_CARGO) or worn[CARGO_WORN_SLOT] is not None
            or worn[WEARPOS_LEFTHAND] is not None):
        mes(session, "You cannot pick up any cargo as your hands are full.")
        return

    cargo_inv = get_inv(session, cargo_inventory_id(session))
    if not 0 <= slot < min(cargo_inv.size, active_cargo_capacity(session, server)):
        return
    entry = cargo_inv[slot]
    if entry is None or entry[0] != obj_id or entry[1] <= 0 or obj_id not in server.sailing_content.port_tasks.cargo_item_ids:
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
    from content.skills.sailing.sailing_cargo_hold import IF_CARGOHOLD, IF_CARGOHOLD_SIDE
    session.open_modal_ifaces = [iface for iface in getattr(session, "open_modal_ifaces", ())
                                 if iface not in (IF_CARGOHOLD, IF_CARGOHOLD_SIDE)]

    tables = server.sailing_content.port_tasks
    slot_idx = next(_cargo_task_slots(session, tables, obj_id), None)
    _set_carried_cargo(session, True, slot_idx=slot_idx)
    _flush_varps(session)


# ═══════════════════════════════════════════════════════════════════
# CARGO DELIVERY + REWARD
#
# Each hand-in consumes one crate. The final one clears the slot and pays the task reward.
# ═══════════════════════════════════════════════════════════════════


def _do_cargo_delivery(session, server, task_id, task, slot_idx, dock):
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
    state = TaskSlot.read(session.varps, slot_vbs)
    worn = get_inv(session, INV_WORN)
    if (state.task_id != task_id or not state.can_deliver(task.cargo_amount)
            or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)
            or session.varps.get_varbit(VB_CARRYING_CARGO) != 1
            or getattr(session, "_courier_action", None) is not None):
        return

    delivered = state.delivered + 1
    complete = delivered == task.cargo_amount
    coins = _task_coin_reward(task.level_required) if complete else 0
    if complete and not inv_has_space(get_inv(session, INV_INVENTORY), server, OBJ_COINS, coins):
        mes(session, "You need space in your inventory for the reward.")
        return

    token = session._courier_action = object()
    position = _courier_position(session)
    carried_slot = session.varps.get_varbit(VB_LAST_CARGO_TAKEN)
    session.varps.set_varbit(VB_BUSY, 1)
    _flush_varps(session)
    session.player_info_state.set_sequence(SEQ_PICKUP_TABLE)
    _synth_sound(session, SYNTH_CARGO_PICKUP, delay=SYNTH_CARGO_PICKUP_DELAY)

    def commit(s):
        if getattr(s, "_courier_action", None) is not token:
            return
        worn = get_inv(s, INV_WORN)
        vp = s.varps
        if (getattr(s, "logged_in", True) is False
                or _courier_position(s) != position
                or TaskSlot.read(vp, slot_vbs) != state
                or worn[CARGO_WORN_SLOT] != (cargo_obj_id, 1)
                or vp.get_varbit(VB_CARRYING_CARGO) != 1
                or vp.get_varbit(VB_LAST_CARGO_TAKEN) != carried_slot):
            _close_courier_action(s)
            return
        if complete:
            backpack = get_inv(s, INV_INVENTORY)
            if not inv_has_space(backpack, server, OBJ_COINS, coins):
                mes(s, "You need space in your inventory for the reward.")
                _close_courier_action(s)
                return

        worn[CARGO_WORN_SLOT] = None
        _set_carried_cargo(s, False)
        cargo_name = _obj_display_name(server, cargo_obj_id).lower()
        if complete:
            vp.set_varp(VP_TASKS_COMPLETED, vp.get_varp(VP_TASKS_COMPLETED) + 1)
            vp.set_varbit(VB_TASKS_COMPLETED_TODAY, vp.get_varbit(VB_TASKS_COMPLETED_TODAY) + 1)
            TaskSlot.reset(vp, slot_vbs)
            inv_add(backpack, server, OBJ_COINS, coins)
            inv_send(s, backpack)
            mes(s, MSG_TASK_REWARD.format(name=task.name, coins=coins))
            if task.reward_xp is not None and task.reward_xp > 0:
                stat_advance(s, STAT_SAILING, task.reward_xp)
            _synth_sound(s, SYNTH_TASK_COMPLETE)
            text = MSG_CARGO_DELIVER.format(cargo=cargo_name)
        else:
            vp.set_varbit(slot_vbs["delivered"], delivered)
            text = f"You deliver the {cargo_name}." + _more_crates(task.cargo_amount - delivered, "deliver")

        inv_send(s, worn)
        _refresh_appearance(s, server)
        s.player_info_state.set_bas_override(None)
        _flush_varps(s)

        def resume():
            if getattr(s, "_courier_action", None) is not token:
                return
            if complete:
                _post_delivery_dialog(s, server, dock, token)
            else:
                _close_courier_action(s)

        _show_objectbox(s, cargo_obj_id, text, callback=resume)

    queue_action(session, 1, commit)


def _post_delivery_dialog(session, server, dock, token):
    """The completion objectbox continues to the existing task-master dialogue."""
    npc_id = TASK_MASTER_NPC.get(dock.dbrow)
    if npc_id is None:
        _close_courier_action(session)
        return

    def _npc_dialog_done():
        if getattr(session, "_courier_action", None) is token:
            _close_courier_action(session)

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

def _on_ledger_click(session, dispatcher, info, server, *, operation, **_):
    """Dispatch the packed action, with the placed parent identifying the port."""
    from api.player_output.ui_api import mes
    from engine.game.inv import get_inv

    dock = _DOCK_BY_LEDGER.get(info.get("base_id", info["id"]))
    if dock is None:
        return
    if dispatcher is not None:
        present = dispatcher._loc_presence_check(session, info)
        if present is None or not present():
            return
    else:
        present = None

    tables = server.sailing_content.port_tasks
    carrying = session.varps.get_varbit(VB_CARRYING_CARGO) == 1
    worn = get_inv(session, INV_WORN)

    if operation == "Deposit-cargo":
        entry = worn[CARGO_WORN_SLOT]
        if not carrying or entry is None or entry[1] != 1:
            return
        result = next(_tasks_for_dock(session, dock.dbrow, "delivery", tables=tables,
                                     cargo_obj_id=entry[0]), None)
        if result is not None:
            _do_cargo_delivery(session, server, *result, dock)
        else:
            mes(session, "You don't have a delivery for this port.")
        return

    if carrying or worn[CARGO_WORN_SLOT] is not None or worn[WEARPOS_LEFTHAND] is not None:
        mes(session, "You cannot pick up any cargo as your hands are full.")
        return
    if getattr(session, "_courier_action", None) is not None:
        return
    options = list(_tasks_for_dock(session, dock.dbrow, "cargo", tables=tables))
    if not options:
        mes(session, "There is no cargo available for you to collect here.")
        return

    # TSPS takeCargo: last remembers the slot index, any chooses uniformly
    # from collectable slots, and an unavailable last falls back to Take-cargo.
    chosen = None
    if operation == "Take-last-cargo":
        last = getattr(session, "_last_cargo_slot", None)
        chosen = next((entry for entry in options if entry[2] == last), None)
    elif operation == "Take-any-cargo":
        chosen = random.choice(options)

    if chosen is not None or len(options) == 1:
        _do_cargo_pickup(session, server, *(chosen or options[0]))
        return
    _choose_courier_cargo(session, server, dock, options, present=present)


def _choose_courier_cargo(session, server, dock, options, *, present):
    from api.player_output.dialogs import choice_dialog

    tables = server.sailing_content.port_tasks
    labels = []
    for _, task, _ in options:
        name = _obj_display_name(server, task.cargo_item_id)
        port = server.sailing_content.docks[task.ending_port]
        labels.append(f"{name[:1].upper()}{name[1:]} ({port.name}).")
    position = _courier_position(session)

    def choose(pick):
        if (not 1 <= pick <= len(options) or _courier_position(session) != position
                or (present is not None and not present())):
            return
        selected = options[pick - 1]
        if selected in _tasks_for_dock(session, dock.dbrow, "cargo", tables=tables):
            _do_cargo_pickup(session, server, *selected)

    choice_dialog(session, "Which cargo would you like to take?", labels, choose)


# ═══════════════════════════════════════════════════════════════════
# NOTICEBOARD LOC HANDLER
# ═══════════════════════════════════════════════════════════════════

def _on_noticeboard_click(session, dispatcher, info, *, tables: PortTaskTables, **_):
    loc_id = info["id"] if isinstance(info, dict) else getattr(info, "id", 0)
    dock = _DOCK_BY_NOTICEBOARD.get(loc_id)
    if dock is None:
        return
    open_task_board(session, dock, tables)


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

    tables = server.sailing_content.port_tasks

    # Noticeboard loc clicks
    noticeboard_handler = partial(_on_noticeboard_click, tables=tables)
    for loc_id in _DOCK_BY_NOTICEBOARD:
        bus.subscribe("loc_op1", loc_id, noticeboard_handler)

    # Task list clicks: if_button 941:3
    on_if_button_id(bus, IF_NOTICEBOARD, COMP_NOTICEBOARD_LIST[1],
                    partial(_on_task_board_click, server=server))
    on_if_close_id(bus, IF_NOTICEBOARD, _forget_task_board)

    # Register only the operations exposed by each packed visible variant.
    for loc_id in sorted(server.sailing_content.ledger_loc_ids):
        for op, operation in server.loc_world.loc_types[loc_id]["ops"].items():
            if operation in ("Take-cargo", "Take-last-cargo", "Take-any-cargo", "Deposit-cargo"):
                bus.subscribe(f"loc_op{op}", loc_id,
                              partial(_on_ledger_click, server=server, operation=operation))

    bus.subscribe_unbound("dialog_close", _close_courier_action)
    bus.subscribe_unbound("session_engine_login", partial(_restore_courier_cargo, tables=tables))

    logger.info(f"Sailing tasks: {len(_DOCK_BY_NOTICEBOARD)} noticeboards "
                f"+ {len(_DOCK_BY_LEDGER)} ledgers + board click + "
                f"objectbox + chat_left registered (sittings 1-3)")
