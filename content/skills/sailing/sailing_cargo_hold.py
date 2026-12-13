"""
content/skills/sailing/sailing_cargo_hold.py — Cargo hold interface.

Opens the two-panel cargo hold UI when the player clicks the cargo hold
loc on the boat deck.  The cargo hold is a 240-slot container (inv 963,
``sailing_boat_1_cargohold``) whose usable capacity is gated by the
boat type (raft = 20 displayed).  The side panel (interface 944) mirrors
the player's backpack so items can be clicked across.

Wire protocol from packet capture (``Open_cargo_hold_and_buttons.txt``):

  OPEN
    update_inv_full  inv=963 (via com 65534:60108)
    synth_sound      10907
    runclientscript  917 (toplevel_mainmodal_background) [-1, -1]
    if_opensub       943 → 161:16 (mainmodal)
    if_opensub       944 → 161:74 (sidemodal)
    if_setevents     943:10 (items)      0-239 [OP1-6, OP10]
    if_setevents     944:1  (side items) 0-27  [OP1-6, OP10, DEPTH1, DRAGTARGET]
    if_setevents     943:18 (tools)      0-4   [OP1]
    if_settext       943:5  (capacity)   "20"
    runclientscript  227 (steelborder) [943:1, "Cargo Hold: <boatname>"]

  QUANTITY BUTTONS (943:20-24 → varbit 4430 depositbox_mode)
    child 20 "1"   → mode 0
    child 21 "5"   → mode 1
    child 22 "10"  → mode 4
    child 23 "x"   → mode 3
    child 24 "all" → mode 2

  DEPOSIT-ALL (943:13 cargo, 943:14 salvage, 943:15 inventory)
    each → game message "You have no(thing suitable|salvage|cargo) to deposit."
    varbit 19236 (sailing_sidepanel_ammo_needs_update) 0→1→0

  TOGGLE STACKS (943:3)
    varbit 19592 (cargo_hold_draw_stacked) flip

  TOOLS COMPARTMENT (943:18, op1)
    sub 0: sailing_log (31986)     → "captain's log"     synth 2582
    sub 1: spyglass (31803)        → "a spyglass"        synth 2582
    sub 4: diving_helmet (7534)    → "some diving gear"   synth 2582
           + diving_backpack (7535)

  SIDE DEPOSIT (944:1, op1) — inventory slot → cargo hold
  MAIN WITHDRAW (943:10, op1) — cargo hold slot → inventory

Symbols verified against ``osrs-dumps rev-239``:
  interface.sym   943 sailing_boat_cargohold
                  944 sailing_boat_cargohold_side
  component.sym   943:10 items, 943:18 tools, 943:5 capacity,
                  943:3 toggle_stacks, 943:13..15 depositall_*,
                  943:20..24 quantity buttons, 944:1 items
  varbit.sym      4430 depositbox_mode, 19592 cargo_hold_draw_stacked,
                  19236 sailing_sidepanel_ammo_needs_update
  varp.sym        5205 sailing_boat_cargohold_side_whitelist
  inv.sym         963 sailing_boat_1_cargohold (size=240)
  loc.sym         60245 sailing_boat_cargo_hold_regular_raft
  obj.sym         31986 sailing_log, 31803 sailing_charting_spyglass,
                  7534 hundred_pirate_diving_helmet,
                  7535 hundred_pirate_diving_backpack

Install: content/skills/sailing/sailing_cargo_hold.py
"""

import logging

from api.config import refs
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _synth_sound
from api.player_output.ui_api import (
    if_open_main_side_pair, if_set_events, if_set_text,
    mes, run_client_script, count_dialog,
)
from engine.game.inv import (
    INV_INVENTORY, get_inv, _get_inv, inv_add, inv_remove,
    inv_send,
)
from engine.game.item import item_meta

logger = logging.getLogger("rsprox.sailing.cargo_hold")


# ═══════════════════════════════════════════════════════════════════
# Interface and inventory constants
# ═══════════════════════════════════════════════════════════════════

# ── Interfaces ────────────────────────────────────────────────────
IF_CARGOHOLD      = refs.interfaces.sailing_boat_cargohold          # sailing_boat_cargohold (main)
IF_CARGOHOLD_SIDE = refs.interfaces.sailing_boat_cargohold_side          # sailing_boat_cargohold_side

# ── Components (943:child) ────────────────────────────────────────
COMP_ITEMS          = refs.components.sailing_boat_cargohold_items  # cargohold:items — the cargo grid
COMP_TOOLS          = refs.components.sailing_boat_cargohold_tools  # cargohold:tools — fixed tool row
COMP_CAPACITY       = refs.components.sailing_boat_cargohold_capacity  # cargohold:capacity — text "20"
COMP_TOGGLE_STACKS  = refs.components.sailing_boat_cargohold_toggle_stacks  # cargohold:toggle_stacks
COMP_FRAME          = refs.components.sailing_boat_cargohold_frame  # cargohold:frame — steelborder target

# Side panel dismiss button (first-time warning)
COMP_SIDE_DISMISS   = refs.components.sailing_boat_cargohold_side_dismiss  # cargohold_side:dismiss

# Deposit-all buttons
COMP_DEPOSITALL_CARGO     = refs.components.sailing_boat_cargohold_depositall_cargo
COMP_DEPOSITALL_SALVAGE   = refs.components.sailing_boat_cargohold_depositall_salvage
COMP_DEPOSITALL_INVENTORY = refs.components.sailing_boat_cargohold_depositall_inventory

# Quantity buttons — child → depositbox_mode value
#   capture: child 20 "1"→0, 21 "5"→1, 22 "10"→4, 23 "x"→3, 24 "all"→2
QUANTITY_BUTTONS = {
    20: 0,    # "1"
    21: 1,    # "5"
    22: 4,    # "10"
    23: 3,    # "x"
    24: 2,    # "all"
}

# ── Side panel (944:child) ────────────────────────────────────────
COMP_SIDE_ITEMS = refs.components.sailing_boat_cargohold_side_items       # cargohold_side:items — backpack

# ── Inventory ─────────────────────────────────────────────────────
INV_CARGOHOLD = 963              # sailing_boat_1_cargohold (size=240)

# ── Varbits ───────────────────────────────────────────────────────
VARBIT_DEPOSITBOX_MODE    = refs.varbits.depositbox_mode   # depositbox_mode (shared with bank)
VARBIT_DRAW_STACKED       = refs.varbits.cargo_hold_draw_stacked  # cargo_hold_draw_stacked
VARBIT_AMMO_UPDATE        = refs.varbits.sailing_sidepanel_ammo_needs_update  # sailing_sidepanel_ammo_needs_update
VARBIT_WARNING_DISMISSED  = refs.varbits.sailing_boat_cargohold_warning_dismissed  # sailing_boat_cargohold_warning_dismissed
                                   # basevar=sailing_perm_transmit_no_protect_1
                                   # (varp 5059), bit 20 — single-bit flag

# ── Varps ─────────────────────────────────────────────────────────
VARP_CARGOHOLD_INV = refs.varps.sailing_boat_cargohold_inv          # sailing_boat_cargohold_inv — client
                                   # reads this to bind inv 963 to the
                                   # cargo hold interface (943:10).

# ── Sounds ────────────────────────────────────────────────────────
SYNTH_OPEN         = 10907         # cargo hold open
SYNTH_DEPOSIT_FAIL = 2277          # "You have nothing to deposit"
SYNTH_TOOL_COLLECT = 2582          # tool compartment pickup

# ── CS2 ───────────────────────────────────────────────────────────
CS2_MAINMODAL_BG = refs.client_scripts.toplevel_mainmodal_background             # toplevel_mainmodal_background
CS2_STEELBORDER  = refs.client_scripts.steelborder             # steelborder(component, title)

# ── Quantity mode → count mapping ─────────────────────────────────
#   Mirrors bank.py's _BOX_FIXED + BOX_OP_ALL pattern.
#   Mode 3 ("X") prompts; mode 2 ("All") takes/gives everything.
_MODE_COUNTS = {0: 1, 1: 5, 4: 10}
MODE_X   = 3
MODE_ALL = 2

# ── Cargo capacity per boat type ──────────────────────────────────
#   Raft capture shows capacity "20".  Keyed by boat_type.key.
CARGO_CAPACITIES = {
    "raft": 20,
}
_DEFAULT_CAPACITY = 20

# ── Cargo hold loc IDs (resolved multiloc variants) ───────────────
#   The base locs (60245, 60247, ...) use multivar=sailing_carrying_cargo
#   which resolves to _no_cargo (op1="Open") or _cargo (op1="Deposit-held").
#   The dispatcher checks loc_op{N} keyed on loc ID BEFORE falling back
#   to loc_op{N}_text keyed on op text hash, so registering by ID
#   ensures we fire instead of door_mechanics (which owns "Open").
#
#   All verified from loc.sym; all share category=category_2343.
CARGO_HOLD_LOC_IDS = [
    # raft (1x3)
    60577,  # sailing_boat_cargo_hold_regular_raft_no_cargo
    60581,  # sailing_boat_cargo_hold_regular_raft_cargo
    60582,  # sailing_boat_cargo_hold_oak_raft_no_cargo
    60583,  # sailing_boat_cargo_hold_oak_raft_cargo
    60584,  # sailing_boat_cargo_hold_teak_raft_no_cargo
    60586,  # sailing_boat_cargo_hold_teak_raft_cargo
    60588,  # sailing_boat_cargo_hold_mahogany_raft_no_cargo
    60590,  # sailing_boat_cargo_hold_mahogany_raft_cargo
    60592,  # sailing_boat_cargo_hold_camphor_raft_no_cargo
    60594,  # sailing_boat_cargo_hold_camphor_raft_cargo
    60596,  # sailing_boat_cargo_hold_ironwood_raft_no_cargo
    60598,  # sailing_boat_cargo_hold_ironwood_raft_cargo
    60601,  # sailing_boat_cargo_hold_rosewood_raft_no_cargo
    60602,  # sailing_boat_cargo_hold_rosewood_raft_cargo
    # 2x5
    60603,  # sailing_boat_cargo_hold_regular_2x5_no_cargo
    60604,  # sailing_boat_cargo_hold_regular_2x5_cargo
    60605,  # sailing_boat_cargo_hold_oak_2x5_no_cargo
    60606,  # sailing_boat_cargo_hold_oak_2x5_cargo
    60607,  # sailing_boat_cargo_hold_teak_2x5_no_cargo
    60620,  # sailing_boat_cargo_hold_teak_2x5_cargo
    60621,  # sailing_boat_cargo_hold_mahogany_2x5_no_cargo
    60622,  # sailing_boat_cargo_hold_mahogany_2x5_cargo
    60623,  # sailing_boat_cargo_hold_camphor_2x5_no_cargo
    60624,  # sailing_boat_cargo_hold_camphor_2x5_cargo
    60625,  # sailing_boat_cargo_hold_ironwood_2x5_no_cargo
    60626,  # sailing_boat_cargo_hold_ironwood_2x5_cargo
    60627,  # sailing_boat_cargo_hold_rosewood_2x5_no_cargo
    60628,  # sailing_boat_cargo_hold_rosewood_2x5_cargo
    # large
    60629,  # sailing_boat_cargo_hold_regular_large_no_cargo
    60630,  # sailing_boat_cargo_hold_regular_large_cargo
    60631,  # sailing_boat_cargo_hold_oak_large_no_cargo
    60632,  # sailing_boat_cargo_hold_oak_large_cargo
    60633,  # sailing_boat_cargo_hold_teak_large_no_cargo
    60634,  # sailing_boat_cargo_hold_teak_large_cargo
    60635,  # sailing_boat_cargo_hold_mahogany_large_no_cargo
    60636,  # sailing_boat_cargo_hold_mahogany_large_cargo
    60637,  # sailing_boat_cargo_hold_camphor_large_no_cargo
    60638,  # sailing_boat_cargo_hold_camphor_large_cargo
    60639,  # sailing_boat_cargo_hold_ironwood_large_no_cargo
    60640,  # sailing_boat_cargo_hold_ironwood_large_cargo
    60641,  # sailing_boat_cargo_hold_rosewood_large_no_cargo
    60642,  # sailing_boat_cargo_hold_rosewood_large_cargo
]

# ── Tools compartment definitions ─────────────────────────────────
#   sub → (obj_id, message, extra_objs)
#   extra_objs: additional items given alongside the primary.
#   Capture:
#     sub 0: sailing_log (31986) — "captain's log"
#     sub 1: sailing_charting_spyglass (31803) — "a spyglass"
#     sub 4: hundred_pirate_diving_helmet (7534) — "some diving gear"
#            + hundred_pirate_diving_backpack (7535)
TOOL_DEFS = {
    0: (31986, "You collect your captain's log from the tools compartment.",
        []),
    1: (31803, "You collect a spyglass from the tools compartment.",
        []),
    4: (7534,  "You collect some diving gear from the tools compartment.",
        [7535]),
}


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def _ops(*nums):
    """OR together IfEvent.OpN for each N."""
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


def _cargo_capacity(session):
    """Usable capacity for this session's boat type."""
    bt = getattr(session, "sailing_boat_type", None)
    key = bt.key if bt is not None else "raft"
    return CARGO_CAPACITIES.get(key, _DEFAULT_CAPACITY)


def _cargo_occupied(cargo):
    """Count occupied slots in the cargo hold."""
    return sum(1 for slot in cargo if slot is not None)


def _resolve_count(session, op, available):
    """Resolve the deposit/withdraw count for the given mode.
    Returns (count, needs_prompt). If needs_prompt is True, the caller
    must open a count_dialog."""
    mode = (session.varps.get_varbit(VARBIT_DEPOSITBOX_MODE) if op == 1 else
            {2: 0, 3: 1, 4: 4, 5: MODE_X, 6: MODE_ALL}.get(op))
    if mode is None:
        return 0, False
    if mode == MODE_ALL:
        return available, False
    if mode == MODE_X:
        return 0, True
    return min(_MODE_COUNTS.get(mode, 1), available), False


# ═══════════════════════════════════════════════════════════════════
# OPEN
# ═══════════════════════════════════════════════════════════════════

def open_cargo_hold(session, server):
    """Open the cargo hold main+side pair.

    Wire order from capture (tick 867):
      1. update_inv_full for inv 963
      2. synth_sound 10907
      3. runclientscript 917 [-1, -1]  (via if_open_main_side_pair)
      4. if_opensub 943 → mainmodal
      5. if_opensub 944 → sidemodal
      6. if_setevents on 943:10 (items) 0-239
      7. if_setevents on 944:1  (side)  0-27
      8. if_setevents on 943:18 (tools) 0-4
      9. if_settext   943:5 → capacity
     10. runclientscript 227 (steelborder) [943:1, title]
    """
    cargo = get_inv(session, INV_CARGOHOLD)
    backpack = _get_inv(session)

    # 0. bind the cargo hold inv to the interface — CS2 scripts for
    #    943 read varp 5204 to know which container to display.
    #    Capture: varp_large sailing_boat_cargohold_inv 5204 → 963
    #    arrives BEFORE the update_inv_full.
    from api.player_output.output import _flush_varps
    session.varps.set_varp(VARP_CARGOHOLD_INV, INV_CARGOHOLD)
    _flush_varps(session)

    # 1. transmit cargo hold contents (other=True routes to invother
    #    cache — the cargo hold CS2 reads via invother_getobj)
    inv_send(session, cargo, force_full=True, other=True)

    # 2. open sound
    _synth_sound(session, SYNTH_OPEN)

    # 3-5. open main + side pair (sends CS2 917 + two if_opensub)
    if_open_main_side_pair(session, IF_CARGOHOLD, IF_CARGOHOLD_SIDE)

    # 6. cargo hold grid — OP1-6, OP10 (withdraw ops + examine)
    if_set_events(session, COMP_ITEMS,
                  0, cargo.size - 1,
                  _ops(1, 2, 3, 4, 5, 6, 10))

    # 7. side panel (backpack) — OP1-6, OP10, DEPTH1, DRAGTARGET
    if_set_events(session, COMP_SIDE_ITEMS,
                  0, backpack.size - 1,
                  _ops(1, 2, 3, 4, 5, 6, 10)
                  | IfEvent.Depth1 | IfEvent.DragTarget)

    # 8. tools compartment — OP1 on subs 0-4
    if_set_events(session, COMP_TOOLS, 0, 4, _ops(1))

    # 8b. side panel dismiss button — no static events in .if3;
    #     client scripts (8892/8891) handle the visual dismiss,
    #     server just needs to accept the IF_BUTTON.
    if_set_events(session, COMP_SIDE_DISMISS, 0, 0, _ops(1))

    # 9. capacity text
    cap = _cargo_capacity(session)
    if_set_text(session, COMP_CAPACITY, str(cap))

    # 10. steelborder title — CS2 227(component, string)
    #     capture: "Cargo Hold: Illustrious Bane"
    boat_name = getattr(session, "sailing_boat_name", "Cargo Hold")
    title = f"Cargo Hold: {boat_name}"
    run_client_script(session, CS2_STEELBORDER,
                      pack_combined(*COMP_FRAME), title)

    logger.info(f"[{session.username}] cargo hold opened "
                f"({_cargo_occupied(cargo)}/{cap})")


# ═══════════════════════════════════════════════════════════════════
# QUANTITY BUTTONS
# ═══════════════════════════════════════════════════════════════════

def _on_quantity_button(session, child, **_):
    """IF_BUTTON on 943:20-24 (quantity selectors).

    The client owns %depositbox_mode — [clientscript,
    sailing_boat_cargohold_init] or equivalent reads it to decide
    which op maps to the left-click.  The server mirrors so the
    value is correct on the next server-side deposit/withdraw.
    """
    mode = QUANTITY_BUTTONS.get(child)
    if mode is None:
        return
    session.varps.set_varbit(VARBIT_DEPOSITBOX_MODE, mode)


# ═══════════════════════════════════════════════════════════════════
# DEPOSIT-ALL BUTTONS
# ═══════════════════════════════════════════════════════════════════

def _on_deposit_all_inventory(session, server, **_):
    """943:15 depositall_inventory — deposit everything from the
    backpack into the cargo hold."""
    backpack = _get_inv(session)
    cargo = get_inv(session, INV_CARGOHOLD)
    cap = _cargo_capacity(session)

    deposited = 0
    for slot_idx in range(backpack.size):
        entry = backpack[slot_idx]
        if entry is None:
            continue
        obj_id, count = entry
        if _cargo_occupied(cargo) >= cap:
            break
        added = inv_add(cargo, server, obj_id, count)
        if added > 0:
            inv_remove(backpack, obj_id, added)
            deposited += added

    if deposited == 0:
        mes(session, "You have nothing suitable to deposit.")
        _synth_sound(session, SYNTH_DEPOSIT_FAIL)
    else:
        inv_send(session, backpack)
        inv_send(session, cargo, other=True)
        _ping_ammo_update(session)

    logger.debug(f"[{session.username}] deposit-all inventory: "
                 f"{deposited} items")


def _on_deposit_all_salvage(session, **_):
    """943:14 depositall_salvage — stub (no salvage system yet)."""
    mes(session, "You have no salvage to deposit.")
    _synth_sound(session, SYNTH_DEPOSIT_FAIL)
    _ping_ammo_update(session)


def _on_deposit_all_cargo(session, **_):
    """943:13 depositall_cargo — stub (no cargo categories yet)."""
    mes(session, "You have no cargo to deposit.")
    _synth_sound(session, SYNTH_DEPOSIT_FAIL)
    _ping_ammo_update(session)


def _ping_ammo_update(session):
    """Toggle varbit 19236 0→1→0 (capture: every deposit-all press)."""
    session.varps.set_varbit(VARBIT_AMMO_UPDATE, 1)
    session.varps.set_varbit(VARBIT_AMMO_UPDATE, 0)


# ═══════════════════════════════════════════════════════════════════
# TOGGLE STACKS
# ═══════════════════════════════════════════════════════════════════

def _on_toggle_stacks(session, **_):
    """943:3 toggle_stacks — flip varbit 19592 (cargo_hold_draw_stacked).

    Capture: ticks 875-877, varbit 19592 toggles 0→1 then 1→0 on
    successive clicks.  The client redraws the grid (stacked vs flat).
    """
    cur = session.varps.get_varbit(VARBIT_DRAW_STACKED)
    session.varps.set_varbit(VARBIT_DRAW_STACKED, 1 - cur)


# ═══════════════════════════════════════════════════════════════════
# DISMISS WARNING
# ═══════════════════════════════════════════════════════════════════

def _on_dismiss_warning(session):
    """IF_BUTTON on 944:8 (cargohold_side:dismiss).

    [proc,sailing_boat_cargohold_side_setup] (8890) gates on
    %sailing_boat_cargohold_warning_dismissed (varbit 19123).
    Setting it to 1 and flushing triggers the vartransmit on
    varp 5059 (sailing_perm_transmit_no_protect_1), causing the
    client to re-run setup and if_sethide(true) the warning panel.

    Persisted — the warning never shows again for this player.
    """
    session.varps.set_varbit(VARBIT_WARNING_DISMISSED, 1)
    from api.player_output.output import _flush_varps
    _flush_varps(session)


# ═══════════════════════════════════════════════════════════════════
# TOOLS COMPARTMENT
# ═══════════════════════════════════════════════════════════════════

def _on_tool_op(session, server, sub=-1, **_):
    """IF_BUTTON op1 on 943:18 (tools) — give a preset tool item
    to the player's inventory.

    Capture:
      sub 0 → sailing_log (31986)
      sub 1 → spyglass (31803)
      sub 4 → diving helmet (7534) + diving backpack (7535)
    """
    defn = TOOL_DEFS.get(sub)
    if defn is None:
        return
    obj_id, message, extra_objs = defn
    backpack = _get_inv(session)

    # Check space for primary + extras
    needed = 1 + len(extra_objs)
    if backpack.free_space() < needed:
        mes(session, "You don't have enough inventory space.")
        return

    inv_add(backpack, server, obj_id, 1)
    for extra in extra_objs:
        inv_add(backpack, server, extra, 1)

    mes(session, message)
    inv_send(session, backpack)
    _synth_sound(session, SYNTH_TOOL_COLLECT)

    logger.debug(f"[{session.username}] tool collected: sub={sub} "
                 f"obj={obj_id}")


# ═══════════════════════════════════════════════════════════════════
# SIDE PANEL — deposit from inventory to cargo hold
# ═══════════════════════════════════════════════════════════════════

def _on_side_deposit(session, server, op=1, sub=-1, **_):
    """IF_BUTTON on 944:1 (cargohold_side:items) — deposit the item
    at backpack slot ``sub`` into the cargo hold.

    Op determines quantity via the same depositbox_mode varbit the
    quantity buttons control:
      op 1: use current mode
      op 2-6, 10: fixed quantities (same layout as deposit box)
    """
    backpack = _get_inv(session)
    cargo = get_inv(session, INV_CARGOHOLD)
    cap = _cargo_capacity(session)

    if sub < 0 or sub >= backpack.size:
        return
    entry = backpack[sub]
    if entry is None:
        inv_send(session, backpack)    # resync
        return

    obj_id, held = entry
    if op == 10:
        item = server.entity_defs.objs.get(obj_id)
        mes(session, (item.raw.get("desc") if item else None) or "It's an item.")
        return

    # Task system: cargo crate items go to worn slot 3, not backpack.
    # This mirrors the live behavior where clicking a cargo crate in
    # the hold equips it and closes the UI immediately.
    from content.skills.sailing.sailing_tasks import (
        ALL_CARGO_OBJ_IDS, withdraw_cargo_to_worn,
    )
    if obj_id in ALL_CARGO_OBJ_IDS:
        withdraw_cargo_to_worn(session, server, sub, obj_id)
        return

    count, needs_prompt = _resolve_count(session, op, held)

    if needs_prompt:
        def _x_callback(amount, _s=session, _sv=server, _sl=sub,
                        _o=obj_id):
            if amount > 0:
                _do_deposit(_s, _sv, _sl, _o, amount)
        count_dialog(session, "How many would you like to deposit?",
                     _x_callback)
        return

    if count > 0:
        _do_deposit(session, server, sub, obj_id, count)


def _do_deposit(session, server, slot, obj_id, count):
    """Transfer ``count`` of ``obj_id`` from backpack ``slot`` into
    the cargo hold, respecting capacity."""
    backpack = _get_inv(session)
    cargo = get_inv(session, INV_CARGOHOLD)
    cap = _cargo_capacity(session)

    entry = backpack[slot]
    if entry is None or entry[0] != obj_id:
        inv_send(session, backpack)
        return
    available = entry[1]
    to_move = min(count, available)

    # Capacity check — count occupied + how many we want to add
    space = cap - _cargo_occupied(cargo)
    if space <= 0:
        mes(session, "Your cargo hold is full.")
        return
    to_move = min(to_move, space)

    added = inv_add(cargo, server, obj_id, to_move, meta=item_meta(entry))
    if added > 0:
        backpack[slot] = (obj_id, available - added) if added < available else None
        inv_send(session, backpack)
        inv_send(session, cargo, other=True)

    logger.debug(f"[{session.username}] deposit {added}x obj {obj_id} "
                 f"slot {slot}")


# ═══════════════════════════════════════════════════════════════════
# MAIN GRID — withdraw from cargo hold to inventory
# ═══════════════════════════════════════════════════════════════════

def _on_main_withdraw(session, server, op=1, sub=-1, **_):
    """IF_BUTTON on 943:10 (cargohold:items) — withdraw from cargo
    hold into the backpack."""
    cargo = get_inv(session, INV_CARGOHOLD)
    backpack = _get_inv(session)

    if sub < 0 or sub >= cargo.size:
        return
    entry = cargo[sub]
    if entry is None:
        inv_send(session, cargo, other=True)       # resync
        return

    obj_id, held = entry
    if op == 10:
        item = server.entity_defs.objs.get(obj_id)
        mes(session, (item.raw.get("desc") if item else None) or "It's an item.")
        return

    # Task system: cargo crate items go to worn slot 3, not backpack.
    # This mirrors the live behavior where clicking a cargo crate in
    # the hold equips it and closes the UI immediately.
    from content.skills.sailing.sailing_tasks import (
        ALL_CARGO_OBJ_IDS, withdraw_cargo_to_worn,
    )
    if obj_id in ALL_CARGO_OBJ_IDS:
        withdraw_cargo_to_worn(session, server, sub, obj_id)
        return

    count, needs_prompt = _resolve_count(session, op, held)

    if needs_prompt:
        def _x_callback(amount, _s=session, _sv=server, _sl=sub,
                        _o=obj_id):
            if amount > 0:
                _do_withdraw(_s, _sv, _sl, _o, amount)
        count_dialog(session, "How many would you like to withdraw?",
                     _x_callback)
        return

    if count > 0:
        _do_withdraw(session, server, sub, obj_id, count)


def _do_withdraw(session, server, slot, obj_id, count):
    """Transfer ``count`` of ``obj_id`` from cargo hold ``slot`` into
    the backpack."""
    cargo = get_inv(session, INV_CARGOHOLD)
    backpack = _get_inv(session)

    entry = cargo[slot]
    if entry is None or entry[0] != obj_id:
        inv_send(session, cargo, other=True)
        return
    available = entry[1]
    to_move = min(count, available)

    added = inv_add(backpack, server, obj_id, to_move, meta=item_meta(entry))
    if added > 0:
        cargo[slot] = (obj_id, available - added) if added < available else None
        inv_send(session, cargo, other=True)
        inv_send(session, backpack)
    else:
        mes(session, "You don't have enough inventory space.")

    logger.debug(f"[{session.username}] withdraw {added}x obj {obj_id} "
                 f"slot {slot}")


# ═══════════════════════════════════════════════════════════════════
# LOC HANDLER — oploc1 "Open" on the cargo hold deck loc
# ═══════════════════════════════════════════════════════════════════

def handle_cargo_hold_open(session, dispatcher, info, server, **_):
    """oploc1 on any cargo hold loc (category_2343).

    Registered by loc ID (not op text) to avoid collision with
    door_mechanics' "Open" handler.  The _no_cargo variant has
    op1="Open", the _cargo variant has op1="Deposit-held" — both
    route here and open the same interface.

    Gate: player must be aboard (sailing_boat present). The loc is
    inside the entity world, so the click only arrives while riding.
    """
    boat = getattr(session, "sailing_boat", None)
    if boat is None:
        return

    # Task system: if carrying cargo, deposit directly instead of
    # opening the hold UI (capture-confirmed: cargo hold click while
    # VB_CARRYING_CARGO == 1 triggers direct deposit, not UI open).
    from content.skills.sailing.sailing_task_defs import VB_CARRYING_CARGO
    if session.varps.get_varbit(VB_CARRYING_CARGO) == 1:
        from content.skills.sailing.sailing_tasks import deposit_carried_cargo
        deposit_carried_cargo(session, server)
        return

    open_cargo_hold(session, server)


# ═══════════════════════════════════════════════════════════════════
# REGISTRATION — called from SailingGangplankScript.startup
# ═══════════════════════════════════════════════════════════════════

def register_cargo_hold(bus, server):
    """Wire all cargo hold handlers onto the event bus.

    Called once from SailingGangplankScript.startup; keeps the
    gangplank's startup method short.
    """
    from api.script.script_dsl import on_if_button_id

    # Loc op1 on every resolved cargo hold variant.
    #
    # Cannot use on_op_loc_generic(bus, 1, "Open", ...) — "Open" is
    # already keyed by door_mechanics and the event bus is single-handler
    # per (type, key). The dispatcher checks loc_op{N} keyed on loc ID
    # BEFORE the text-based fallback (interaction_dispatcher.py ~L546),
    # so registering by ID takes priority over doors.
    _loc_handler = (lambda session, dispatcher, info, _s=server, **kw:
                    handle_cargo_hold_open(session, dispatcher, info, _s))
    for loc_id in CARGO_HOLD_LOC_IDS:
        bus.subscribe("loc_op1", loc_id, _loc_handler)

    # Quantity buttons (943:20-24)
    for child in QUANTITY_BUTTONS:
        on_if_button_id(bus, IF_CARGOHOLD, child,
            lambda session, _c=child, **kw:
                _on_quantity_button(session, _c))

    # Deposit-all buttons
    on_if_button_id(bus, IF_CARGOHOLD, COMP_DEPOSITALL_INVENTORY[1],
        lambda session, _s=server, **kw:
            _on_deposit_all_inventory(session, _s))
    on_if_button_id(bus, IF_CARGOHOLD, COMP_DEPOSITALL_SALVAGE[1],
        lambda session, **kw:
            _on_deposit_all_salvage(session))
    on_if_button_id(bus, IF_CARGOHOLD, COMP_DEPOSITALL_CARGO[1],
        lambda session, **kw:
            _on_deposit_all_cargo(session))

    # Toggle stacks
    on_if_button_id(bus, IF_CARGOHOLD, COMP_TOGGLE_STACKS[1],
        lambda session, **kw:
            _on_toggle_stacks(session))

    # Tools compartment
    on_if_button_id(bus, IF_CARGOHOLD, COMP_TOOLS[1],
        lambda session, sub=-1, _s=server, **kw:
            _on_tool_op(session, _s, sub=sub))

    # Side panel: deposit from inventory to cargo hold
    on_if_button_id(bus, IF_CARGOHOLD_SIDE, COMP_SIDE_ITEMS[1],
        lambda session, op=1, sub=-1, _s=server, **kw:
            _on_side_deposit(session, _s, op=op, sub=sub))

    # Main grid: withdraw from cargo hold to inventory
    on_if_button_id(bus, IF_CARGOHOLD, COMP_ITEMS[1],
        lambda session, op=1, sub=-1, _s=server, **kw:
            _on_main_withdraw(session, _s, op=op, sub=sub))

    # Side panel dismiss (first-time warning).
    # [proc,sailing_boat_cargohold_side_setup] (8890) checks
    # %sailing_boat_cargohold_warning_dismissed — when 1 the warning
    # hides.  if_setonvartransmit on varp 5059 triggers the client
    # to re-run setup after the flush, so the hide is immediate.
    on_if_button_id(bus, IF_CARGOHOLD_SIDE, COMP_SIDE_DISMISS[1],
        lambda session, **kw: _on_dismiss_warning(session))

    logger.info(f"Sailing cargo hold: {len(CARGO_HOLD_LOC_IDS)} loc IDs / "
                f"quantity / deposit-all / toggle / tools / deposit / "
                f"withdraw registered")
