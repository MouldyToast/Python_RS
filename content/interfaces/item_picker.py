"""
content/interfaces/item_picker.py — searchable item spawner (::item).

Hosted in the shop interface so it reads as native: steelborder with a
title bar, 8-column item grid, working scrollbar, correct stack numbers
and "<col=ff9040>name</col>" menu headers.
"""

from net import interface_output
import logging
import math

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import Inv, _get_inv, inv_add, inv_send
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import _send_now
from api.player_output.ui_api import (count_dialog, if_open_main_modal,
                                      if_set_events, mes, run_client_script)
from api.script.script_dsl import on_if_button_id

logger = logging.getLogger("rsprox.content.itempicker")

IFACE = refs.interfaces.shopmain                  # shopmain
CANVAS = refs.components.shopmain_items           # shopmain:items
QUANTITY_ROW = refs.components.shopmain_quantityx      # shopmain:quantityx
NOTE_BUTTON = refs.components.shopmain_note_button      # shopmain:note_button

PICKER_INV = 620             # collection_transmit — scratch
CS2_SHOP_INIT = refs.client_scripts.shop_main_init
CS2_INV_INIT = refs.client_scripts.interface_inv_init

COLS = 8                     # shop_main_init's own column count
MAX_RESULTS = 500            # inv 620's cache size
TITLE = "Item Spawner"

NULL_OBJ = -1
NULL_COMPONENT = -1
DRAG_NONE = 0                # $int4: 0 none, 1 swap, 2 shuffle

RELABEL_OPS = True
SUB_OFFSET = 0 if RELABEL_OPS else 1

# cc_setop(1..5, $string0..$string4); op 10 is "Examine" always.
# Nine labels are available if you want more quantities.
OP_LABELS = ("Spawn", "Spawn-5", "Spawn-10", "Spawn-X", "Spawn-100")
_FIXED = {1: 1, 2: 5, 3: 10, 5: 100}
OP_SPAWN_X = 4
OP_EXAMINE = 10

DEFER_TICKS = 1


def _ops(*nums):
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


# Ops 1-6 and 9 cover both label sets, so the grant survives the
# RELABEL_OPS flag either way.
_MASK = _ops(1, 2, 3, 4, 5, 6, 9, 10)


def _hide(session, comp, hidden=True):
    _send_now(session, *interface_output.set_hide(comp[0], comp[1], hidden),
              f"IF_SETHIDE({comp[0]}:{comp[1]})")


# ── search ─────────────────────────────────────────────────────────

def _search(server, query):
    """Objs whose name contains `query`: exact, then prefix, then
    substring, with id breaking ties.  Placeholders and unnamed entries
    are left out so every slot is something spawnable."""
    q = query.lower().strip()
    hits = []
    defs = server.entity_defs.objs
    obj_types = getattr(server, "obj_types", {})
    for obj_id in defs.keys() | obj_types.keys():
        defn = defs.get(obj_id)
        raw = defn.raw if defn is not None else {}
        obj_type = obj_types.get(obj_id)
        if ((defn and (defn.sym_name or "").strip("[]").startswith("placeholder_"))
                or (obj_type and obj_type.placeholdertemplate >= 0)):
            continue

        name = raw.get("name")
        if not name:
            # Cache-backed notes inherit their display name from the base item.
            if obj_type and obj_type.certlink >= 0:
                base_type = obj_types.get(obj_type.certlink)
                if base_type:
                    name = base_type.name
            if not name and raw.get("certlink"):
                base = server.entity_defs.objs_by_sym.get(raw["certlink"])
                if base:
                    name = base.raw.get("name")
            if not name and obj_type:
                name = obj_type.name
        if not name or name.lower() == "null":
            continue
        low = name.lower()
        if q in low:
            rank = 0 if low == q else (1 if low.startswith(q) else 2)
            hits.append((rank, obj_id, name))
    hits.sort()
    return hits[:MAX_RESULTS], len(hits)


# ── open (two phase) ───────────────────────────────────────────────

def open_picker(session, server, query):
    hits, total = _search(server, query)
    if not hits:
        mes(session, f"No items match '{query}'.")
        return

    inv = Inv(PICKER_INV, MAX_RESULTS, stack="always", scope="temp")
    for slot, (_rank, obj_id, _name) in enumerate(hits):
        inv[slot] = (obj_id, 1)

    session.picker_objs = [h[1] for h in hits]
    session.picker_inv = inv
    session.picker_rows = max(2, math.ceil(len(hits) / COLS))
    session.picker_pending = DEFER_TICKS

    if_open_main_modal(session, IFACE, colour=-1, transparency=-1)

    shown = len(hits)
    mes(session, f"'{query}': {shown} result{'s' if shown != 1 else ''}"
                 + (f" (of {total}, showing first {MAX_RESULTS})"
                    if total > shown else "") + ".")
    logger.info(f"[{session.username}] picker '{query}': {shown}/{total}")


def _configure(session, server):
    """Runs a tick after the open. Interface 300 has no onload, but the
    deferred path is uniform and costs one tick."""
    if getattr(session, "open_modal_ifaces", None) != [IFACE]:
        return
    inv = getattr(session, "picker_inv", None)
    if inv is None:
        return
    rows = getattr(session, "picker_rows", 1)

    # Contents first so both widgets' initial draws have data.
    inv_send(session, inv, force_full=True)

    # Frame, title, scrollbar, scroll size.
    run_client_script(session, CS2_SHOP_INIT,
                      PICKER_INV, TITLE, NULL_OBJ, 0, 0)

    if RELABEL_OPS:
        # Same children rebuilt with our op text. Scroll size set above
        # is a component property and survives the rebuild.
        run_client_script(session, CS2_INV_INIT,
                          pack_combined(*CANVAS), PICKER_INV,
                          COLS, rows, DRAG_NONE, NULL_COMPONENT,
                          *OP_LABELS)

    # %shop_quantity drives the shop's own quantity buttons and the
    # dynamic op1 label; neither applies once relabelled.
    _hide(session, QUANTITY_ROW)
    _hide(session, NOTE_BUTTON)

    if_set_events(session, CANVAS, 0, COLS * rows + 1, _MASK)
    logger.info(f"[{session.username}] picker configured: {COLS}x{rows} "
                f"on {CANVAS[0]}:{CANVAS[1]}, relabel={RELABEL_OPS}")


def _on_tick(session, server):
    left = getattr(session, "picker_pending", None)
    if left is None:
        return
    if left > 0:
        session.picker_pending = left - 1
        return
    session.picker_pending = None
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


def _examine(session, server, obj_id):
    defn = server.entity_defs.objs.get(obj_id)
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


def _on_slot_op(session, server, op, sub):
    if getattr(session, "open_modal_ifaces", None) != [IFACE]:
        return
    objs = getattr(session, "picker_objs", None) or []
    slot = sub - SUB_OFFSET
    obj_id = objs[slot] if 0 <= slot < len(objs) else None
    if obj_id is None:
        return                       # empty slot: cc_clearops, no ops

    if op == OP_EXAMINE:
        _examine(session, server, obj_id)
        return
    if op == OP_SPAWN_X:
        count_dialog(session, "Enter amount:",
                     lambda n, _s=session, _sv=server, _o=obj_id:
                         _give(_s, _sv, _o, n))
        return
    count = _FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] picker: UNHANDLED op {op} "
                    f"sub={sub} slot={slot} obj={obj_id}")
        return
    _give(session, server, obj_id, count)


class ItemPickerScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from api.script.script_event_extensions import register_commands
        register_commands(context, server, globals())
        on_if_button_id(bus, CANVAS[0], CANVAS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_slot_op(session, _s, op, sub))
        bus.subscribe_unbound(
            "player_tick",
            lambda session, _s=server, **_: _on_tick(session, _s))
        logger.info(f"ItemPicker: {CANVAS[0]}:{CANVAS[1]} {COLS} cols, "
                    f"inv {PICKER_INV}, relabel={RELABEL_OPS}")


# ::item / ::give / ::spawn / ::itemui / ::pick — all route here.
# The old cmd_item in commands.py has been removed.
from api.cheat.cheat_handler_builder import CommandError, command

@command("item", usage="<name>",
         aliases=("give", "spawn", "itemui", "pick"),
         help="Open a searchable item spawner")
def cmd_item(session, server, args):
    if not args:
        raise CommandError("Usage: ::item <name>")
    open_picker(session, server, " ".join(args))
