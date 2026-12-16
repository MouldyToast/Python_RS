"""
content/interfaces/tournament_supplies/tournament_supplies.py — the Tournament Supplies catalogue,
using interface 100 (the native panel whose onload IS cs2 962).
"""

import logging

from api.config import refs
from engine.game.obj_type_decoder import decode_enum

from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (Inv, _get_inv, get_inv, inv_add, inv_send,
                              inv_remove, INV_INVENTORY, INV_WORN,
                              INV_SIZES)
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import (count_dialog, if_open_main_modal,
                                      if_set_events, if_set_text, mes,
                                      run_client_script)
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.script.script_dsl import on_if_button_id
from content.interfaces.tournament_supplies.tournament_loadout_defs import (
    LOADOUTS, WORN_SIZE, INV_SIZE, INV_PREVIEW, CS2_LOADOUT_CATALOGUE)

logger = logging.getLogger("rsprox.content.supplies")

ENUM_ITEMS = 1124
ENUM_BETA_EXTRA = 1906
INCLUDE_BETA_EXTRA = False

# Register inv 207 size so get_inv creates it correctly.
INV_SIZES.setdefault(INV_PREVIEW, 42)

# Ticks between the open and the configure pass.  1 is enough for the
# onload (cs2 962) to have run and created the children.
DEFER_TICKS = 1


def _ops(*nums):
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


# Ops 1/2/3/4/10 off tournament_supplies_init.  2 and 3 only exist on
# non-stackable objs; granting them for every sub costs nothing and
# keeps this a single range rather than 619 stackability probes.
# Value: 2263447764992 (0x20F00000000) — handy for ::events.
_MASK_LIST = _ops(1, 2, 3, 4, 10)

_TAKE_FIXED = {1: 1, 2: 5, 3: 10}
OP_TAKE_X = 4
OP_EXAMINE = 10
_DIALOG_TITLE = "Enter amount:"

# Loadout components on interface 100
COMP_LOADOUT_NAME = refs.components.tournament_supplies_loadout_name       # loadout_name text
COMP_CATALOGUE_LIST = refs.components.tournament_supplies_catalogue_list    # catalogue_list (dynamic children)
COMP_CATALOGUE_SCROLL = refs.components.tournament_supplies_catalogue_scrollbar  # catalogue_scrollbar
COMP_LOADOUT_APPLY = refs.components.tournament_supplies_loadout_apply     # loadout_apply button

# Worn preview slot components (100:18–28), keyed by equip slot index.
# Matches enum_678 in the cache: slot -> tournament_supplies:slotN.
WORN_SLOT_COMPS = {
    0: refs.components.tournament_supplies_slot0,
    1: refs.components.tournament_supplies_slot1,
    2: refs.components.tournament_supplies_slot2,
    3: refs.components.tournament_supplies_slot3,
    4: refs.components.tournament_supplies_slot4,
    5: refs.components.tournament_supplies_slot5,
    7: refs.components.tournament_supplies_slot7,
    9: refs.components.tournament_supplies_slot9,
    10: refs.components.tournament_supplies_slot10,
    12: refs.components.tournament_supplies_slot12,
    13: refs.components.tournament_supplies_slot13,
}

_MASK_CATALOGUE = _ops(1)   # Op1 only for loadout catalogue entries


# ── interface constants ───────────────────────────────────────────

IFACE = refs.interfaces.tournament_supplies              # tournament_supplies.if3
TRANSPARENCY = -1
LIST_COMP = refs.components.tournament_supplies_list     # the component cs2 962 creates children into


# ── sub -> obj table ───────────────────────────────────────────────

def _walk(server, enum_id, out):
    """Append the same contiguous entries the client creates."""
    entries = decode_enum(server.cache, enum_id)
    key = 0
    while (obj_id := entries.get(key, -1)) >= 0:
        out.append(obj_id)
        key += 1


def _table(server):
    table = getattr(server, "_tournament_supplies_items", None)
    if table is None:
        table = []
        _walk(server, ENUM_ITEMS, table)
        if INCLUDE_BETA_EXTRA:
            _walk(server, ENUM_BETA_EXTRA, table)
        server._tournament_supplies_items = table
        logger.info("tournament supplies: %s entries from cache", len(table))
    return table


# ── open (two phase) ───────────────────────────────────────────────

def open_supplies(session, server):
    """Phase 1: open the panel and queue the configure pass.

    Nothing else is sent this tick — see the ORDERING note.  The
    onload (cs2 962) has not run yet; granting events before the
    children exist would be silently discarded.
    """
    _table(server)          # warm the table off the click path
    if_open_main_modal(session, IFACE, colour=-1,
                       transparency=TRANSPARENCY)
    session.supplies_pending = DEFER_TICKS
    logger.info(f"[{session.username}] supplies: opened, "
                f"configure in {DEFER_TICKS} tick(s)")


def _configure(session, server):
    """Phase 2: grant ops after the onload has created the children."""
    table = _table(server)
    if table:
        if_set_events(session, LIST_COMP, 0, len(table) - 1,
                      _MASK_LIST)

    # Loadout catalogue — send names and grant ops on catalogue_list.
    if LOADOUTS:
        names = "|".join(lo["name"] for lo in LOADOUTS)
        run_client_script(session, CS2_LOADOUT_CATALOGUE, names)
        if_set_events(session, COMP_CATALOGUE_LIST,
                      0, len(LOADOUTS) - 1, _MASK_CATALOGUE)

    # Clear any stale preview selection.
    session.supplies_selected_loadout = None

    logger.info(f"[{session.username}] supplies configured "
                f"({len(table)} items, {len(LOADOUTS)} loadouts)")


def _on_tick(session, server):
    left = getattr(session, "supplies_pending", None)
    if left is None:
        return
    if left > 0:
        session.supplies_pending = left - 1
        return
    session.supplies_pending = None
    _configure(session, server)


# ── ops ────────────────────────────────────────────────────────────

def _give(session, server, obj_id, count):
    count = min(int(count), 0x7FFFFFFF)
    if count < 1:
        return
    backpack = _get_inv(session)
    moved = inv_add(backpack, server, obj_id, count)
    if moved < 1:
        mes(session, "You don't have enough inventory space.")
        return
    inv_send(session, backpack)
    if moved < count:
        mes(session, "You don't have enough inventory space to "
                     "take that many.")


def _examine(session, server, obj_id):
    """dump.obj `desc=`, keyed by obj rather than by inv slot — nothing
    here is in a container."""
    defn = server.entity_defs.objs.get(obj_id)
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


def _on_list_op(session, server, op, sub):
    table = _table(server)
    obj_id = table[sub] if 0 <= sub < len(table) else None
    if obj_id is None:
        logger.info(f"[{session.username}] supplies: op {op} on sub "
                    f"{sub} — no obj mapped")
        return

    if op == OP_EXAMINE:
        _examine(session, server, obj_id)
        return
    if op == OP_TAKE_X:
        # RESUME_P_COUNTDIALOG is already abs()ed by game_server.
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _o=obj_id:
                         _give(_s, _sv, _o, n))
        return
    count = _TAKE_FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] supplies: UNHANDLED op {op} "
                    f"sub={sub} obj={obj_id}")
        return
    _give(session, server, obj_id, count)


# ── loadout ops ───────────────────────────────────────────────────

def _preview_loadout(session, server, sub):
    """Player clicked a loadout name in the catalogue.  Populate inv 207
    with the loadout's worn+inventory items and send it so the client's
    invtransmit hook re-renders the preview area."""
    if sub < 0 or sub >= len(LOADOUTS):
        logger.info(f"[{session.username}] loadout preview: sub {sub} "
                    f"out of range")
        return

    loadout = LOADOUTS[sub]
    session.supplies_selected_loadout = sub

    preview = get_inv(session, INV_PREVIEW)
    # Clear all slots.
    for i in range(preview.size):
        preview.slots[i] = None
        preview.modified.add(i)

    # Worn slots (0–13).
    for i, entry in enumerate(loadout["worn"]):
        if entry is not None:
            preview.slots[i] = entry
            preview.modified.add(i)

    # Inventory slots (14–41).
    inv_items = loadout.get("inv", [])
    for i, entry in enumerate(inv_items):
        slot = WORN_SIZE + i
        if slot >= preview.size:
            break
        if entry is not None:
            preview.slots[slot] = entry
            preview.modified.add(slot)

    inv_send(session, preview, force_full=True)
    if_set_text(session, COMP_LOADOUT_NAME, loadout["name"])
    logger.info(f"[{session.username}] loadout preview: "
                f"'{loadout['name']}' (sub {sub})")


def _apply_loadout(session, server):
    """Player clicked the Apply button.  Copy the selected loadout into
    their worn + backpack inventories."""
    sel = getattr(session, "supplies_selected_loadout", None)
    if sel is None or sel < 0 or sel >= len(LOADOUTS):
        mes(session, "Select a load-out first.")
        return

    loadout = LOADOUTS[sel]
    worn = get_inv(session, INV_WORN)
    backpack = _get_inv(session)

    # Clear both containers.
    for i in range(worn.size):
        if worn.slots[i] is not None:
            worn.slots[i] = None
            worn.modified.add(i)
    for i in range(backpack.size):
        if backpack.slots[i] is not None:
            backpack.slots[i] = None
            backpack.modified.add(i)

    # Apply worn.
    for i, entry in enumerate(loadout["worn"]):
        if i < worn.size and entry is not None:
            worn.slots[i] = entry
            worn.modified.add(i)

    # Apply inventory.
    inv_items = loadout.get("inv", [])
    for i, entry in enumerate(inv_items):
        if i < backpack.size and entry is not None:
            backpack.slots[i] = entry
            backpack.modified.add(i)

    # Rebuild appearance, combat tab, autocast, and send both invs.
    equip_ctx = getattr(server.combat_system, "equip_ctx", None)
    if equip_ctx is not None:
        after_equipment_change(equip_ctx, session)
    else:
        # Fallback: at minimum send the inventories.
        inv_send(session, worn, force_full=True)
        inv_send(session, backpack, force_full=True)

    mes(session, f"Applied load-out: {loadout['name']}.")
    logger.info(f"[{session.username}] loadout applied: "
                f"'{loadout['name']}'")


def _on_catalogue_op(session, server, op, sub):
    """Click on a loadout name in catalogue_list (100:31)."""
    if op == 1:
        _preview_loadout(session, server, sub)


def _on_apply_op(session, server, op, sub):
    """Click on the Apply button (100:33)."""
    if op == 1:
        _apply_loadout(session, server)


def _on_worn_preview_op(session, server, op, sub, slot):
    """Examine on a worn preview slot (100:18–28)."""
    if op != 10:
        return
    preview = get_inv(session, INV_PREVIEW)
    entry = preview.slots[slot] if 0 <= slot < preview.size else None
    if entry is None:
        return
    obj_id = entry[0] if isinstance(entry, tuple) else entry
    defn = server.entity_defs.objs.get(obj_id)
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


class TournamentSuppliesScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from api.script.script_event_extensions import register_commands
        register_commands(context, server, globals())
        # Item grid (100:4).
        on_if_button_id(bus, LIST_COMP[0], LIST_COMP[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_list_op(session, _s, op, sub))

        # Loadout catalogue (100:31).
        on_if_button_id(bus, COMP_CATALOGUE_LIST[0], COMP_CATALOGUE_LIST[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_catalogue_op(session, _s, op, sub))

        # Apply button (100:33).
        on_if_button_id(bus, COMP_LOADOUT_APPLY[0], COMP_LOADOUT_APPLY[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_apply_op(session, _s, op, sub))

        # Worn preview examine (100:18–28, op10 static in .if3).
        for slot, comp in WORN_SLOT_COMPS.items():
            on_if_button_id(
                bus, comp[0], comp[1],
                lambda session, op=1, sub=-1, _s=server, _sl=slot, **_:
                    _on_worn_preview_op(session, _s, op, sub, _sl))

        bus.subscribe_unbound(
            "player_tick",
            lambda session, _s=server, **_: _on_tick(session, _s))

        logger.info(f"TournamentSupplies: items {LIST_COMP[0]}:{LIST_COMP[1]}"
                    f", catalogue {COMP_CATALOGUE_LIST[0]}:{COMP_CATALOGUE_LIST[1]}"
                    f", {len(LOADOUTS)} loadouts"
                    f", deferred {DEFER_TICKS} tick(s)")


# Dev trigger.  Point a loc/npc op at open_supplies() to retire this.
from api.cheat.cheat_handler_builder import command
from api.player_output.output import _msg

@command("supplies", aliases=("tournament",),
         help="Open the Tournament Supplies catalogue")
def cmd_supplies(session, server, args):
    open_supplies(session, server)
    _msg(session, "Opened Tournament Supplies.")
