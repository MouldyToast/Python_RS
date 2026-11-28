"""
content/item_picker.py — searchable item spawner (::itemui).

Hosted in the shop interface so it reads as native: steelborder with a
title bar, 8-column item grid, working scrollbar, correct stack numbers
and "<col=ff9040>name</col>" menu headers.

HOST: interface 300 (shopmain)
    300:0  universe   488x300 abs        <- fixed, like every real shop
    300:1  frame      minus/minus        <- steelborder + title draw here
    300:2  quantityx  height=43          <- quantity button row
    300:16 items      width=123 minus    -> 365 wide, height 212
    300:18 scrollbar  16x212

    Chosen over bankmain and over a blank modal because it is the only
    stock interface that supplies ALL THREE of frame, title and a
    working scrollbar for an inv-backed grid, with no cache edit.

    On the fixed 488x300: that is what a shop looks like in game. A
    growable host was available (bankmain) but its scrollbar cannot be
    driven — ~scrollbar_vertical and if_setscrollsize are CS2-only, and
    the one clientscript that reaches them hardcodes shopmain's
    scrollbar in the same breath:

        [proc,shop_main_update]:56
            if_setscrollsize(0, $int6, $component);
            ~scrollbar_resize(shopmain:scrollbar, $component, ...);
            if_sethide(false, shopmain:scrollbar);

    $component is a parameter, but the two scrollbar calls are not, so
    scrolling only works when the grid IS shopmain:items.  Fixed size
    with a scrollbar beats growable without one.

    Interface 300 has no `onload` and nothing in this server subscribes
    to its keys, so no hide list beyond two cosmetic components, no CS2
    hooks to audit, no repaint triggers, and a normal on_if_button_id.

TWO WIDGETS, IN ORDER
    1. [clientscript,shop_main_init] (cs2 1074)
           (inv, string title, obj highlight, int highlight_qty, boolean)
       Draws ~steelborder(shopmain:frame, $string, 0), creates one child
       per inv slot, calls ~scrollbar_vertical to build the dragger, and
       ~shop_main_update to set the scroll size from the last occupied
       slot.  This is what makes it look and scroll like a real shop.

       $obj is a highlight target that gains an extra op and a size
       bump; NULL_OBJ disables it.

    2. [clientscript,interface_inv_init] (cs2 149)
           (component, inv, cols, rows, drag, dragscroll, op1..op5)
       Rebuilds the same children with SERVER-SUPPLIED OP LABELS, via
       [proc,interface_inv_draw_slot_big]'s cc_setop(1, $string0) ..
       cc_setop(9, $string8).  The server has no op-text prot, and this
       is the way around that.  Op 10 is always "Examine".

       Running it second keeps step 1's scroll size — that is a property
       of the component, not of its children — while replacing "Buy 1"
       with "Spawn".  It also reads if_getscrollheight() when set, so
       rows lay out across the scrollable area rather than being
       squeezed into the visible 212px.

    Set RELABEL_OPS = False to stop after step 1: ops revert to the
    shop's own "Buy 1 / Buy 5 / Buy 10", and SUB_OFFSET must become 1
    because shop_main_update uses cc_find($component, slot + 1) while
    interface_inv_update_big uses cc_create(..., slot).

SCRATCH INV
    inv 620 (collection_transmit, size 500) — a transmit buffer nothing
    else here writes.  The client caches inv contents by id and both
    widgets read whatever we last sent, so constructing an Inv and
    sending it is the whole registration.

    ROWS is computed from the result count rather than fixed:
    interface_inv_update_big spaces rows with
    (height - 32 * rows) / (rows - 1), which goes negative when rows
    exceed the area, so the row count has to match the content.
"""

import logging
import math

from engine.events.event_bus import PluginScript
from engine.game.inv import Inv, _get_inv, inv_add, inv_send
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import _send_now
from api.player_output.ui_api import (count_dialog, if_open_main_modal,
                                      if_set_events, mes, run_client_script)
from api.script.script_dsl import on_if_button_id

logger = logging.getLogger("rsprox.content.itempicker")

IFACE = 300                  # shopmain
CANVAS = (300, 16)           # shopmain:items
QUANTITY_ROW = (300, 2)      # shopmain:quantityx
NOTE_BUTTON = (300, 17)      # shopmain:note_button

PICKER_INV = 620             # collection_transmit — scratch
CS2_SHOP_INIT = 1074
CS2_INV_INIT = 149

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
    from api.player_output.interfaces import build_if_set_hide
    from net.protocol_defs_r239 import ServerProt
    _send_now(session, ServerProt.IF_SETHIDE,
              build_if_set_hide(comp[0], comp[1], hidden),
              f"IF_SETHIDE({comp[0]}:{comp[1]})")


# ── search ─────────────────────────────────────────────────────────

def _search(server, query):
    """Objs whose name contains `query`: exact, then prefix, then
    substring, with id breaking ties.  Placeholders and unnamed entries
    are left out so every slot is something spawnable."""
    q = query.lower().strip()
    hits = []
    for obj_id, defn in server.entity_defs.objs.items():
        name = defn.raw.get("name")
        if not name:
            # noted (cert) items inherit name from their base item
            link = defn.raw.get("certlink")
            if link:
                base = server.entity_defs.objs_by_sym.get(link)
                if base:
                    name = base.raw.get("name")
        if not name or name.lower() == "null":
            continue
        if (defn.sym_name or "").strip("[]").startswith("placeholder_"):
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
    def startup(self, bus, server):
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
try:
    from api.cheat.commands import CommandError, command

    @command("item", usage="<name>",
             aliases=("give", "spawn", "itemui", "pick"),
             help="Open a searchable item spawner")
    def cmd_item(session, server, args):
        if not args:
            raise CommandError("Usage: ::item <name>")
        open_picker(session, server, " ".join(args))
except ImportError:      # pragma: no cover
    logger.warning("item picker: command registry unavailable")
