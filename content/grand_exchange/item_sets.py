"""
content/grand_exchange/item_sets.py — Item Sets plugin.

GE clerk op5 ("Sets") opens the item sets interface (451+430).
Players can pack component items into a set box, or unpack a set box
into its components. Independent of GE trading — operates on inventory
only.

TRIGGER
    GE clerks 2148–2151: op5=Sets opens 451+430 main/side pair.

CS2 CONTRACT
    All rendering is client-side. The onload scripts (itemsets_init on
    451:2, itemsets_side_init on 430:0) read enum_1033/1034 from cache,
    build the set grid and inventory grid, and set op1 text ("Pack" /
    "Contents" / "Unpack") based on inventory state. The server only
    needs to open the interfaces, grant IF_SETEVENTS, send the backpack,
    and handle button clicks.

HANDLERS
    451:2 op1 (sub = enum_1033 index):
        Resolve sub → set_id via INDEX_TO_SET.
        If inventory has all components → pack (remove components, add
        set item).
        If inventory lacks components → send contents message listing
        what the set contains.
    451:2 op10: Examine set item.
    430:0 op1 (sub = inventory slot index):
        Read item from backpack at slot sub.
        Resolve noted→unnoted via certlink if needed.
        If the unnoted form is a set → unpack (remove 1× set, add all
        components).
    430:0 op10: Examine item.

REF  Zenyte ItemSets.java, ItemSetsInterface.java,
     ItemSetsInventoryInterface.java
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (Inv, get_inv, inv_send, inv_add, inv_remove,
                              inv_count, inv_has, _get_inv)
from api.player_output.output import _send, _flush_varps
from api.player_output.ui_api import (if_open_main_side_pair, if_set_events,
                                      mes)
from api.player_output.interfaces import IfEvent
from api.script.script_dsl import on_op_npc, on_if_button_id

from content.grand_exchange.ge_defs import GE_CLERKS, OP_SETS
from content.grand_exchange.item_sets_defs import (
    IFACE_ITEM_SETS, IFACE_ITEM_SETS_SIDE, ENUM_1033_SIZE,
    INDEX_TO_SET, ITEM_SETS,
)

logger = logging.getLogger("rsprox.item_sets")


# ── helpers ───────────────────────────────────────────────────────

def _resolve_unnoted(obj_id, obj_types):
    """If obj_id is a noted item, return its unnoted certlink. Else obj_id."""
    if obj_types and obj_id in obj_types:
        ot = obj_types[obj_id]
        if ot.certtemplate != -1 and ot.certlink > 0:
            return ot.certlink
    return obj_id


def _item_name(obj_id, obj_types):
    """Display name for an obj, or 'item <id>' fallback."""
    if obj_types and obj_id in obj_types:
        return obj_types[obj_id].name
    return f"item {obj_id}"


def _contents_message(set_id, components, obj_types):
    """Build the red-coloured contents string matching Zenyte ItemSets.contents()."""
    names = [_item_name(c, obj_types) for c in components]
    return "<col=ff0000>" + ", ".join(names) + ".</col>"


def _has_all_components(backpack, components):
    """Check whether the backpack contains all component items (1× each)."""
    # Some sets have duplicate components (e.g. if two slots use the same
    # item). Count required per-item, then check inventory has enough.
    needed = {}
    for c in components:
        needed[c] = needed.get(c, 0) + 1
    for obj_id, qty in needed.items():
        if inv_count(backpack, obj_id) < qty:
            return False
    return True


# ── interface open ────────────────────────────────────────────────

def _on_item_sets_open(session, server, **_):
    """Op5 Sets on a GE clerk — open the item sets interface."""
    # Open 451 (main) + 430 (side) pair.
    # Same transparency=-2 as the GE offers interface.
    if_open_main_side_pair(session, IFACE_ITEM_SETS, IFACE_ITEM_SETS_SIDE)

    # IF_SETEVENTS on 451:2 (itemlist) — op1 ("Pack"/"Contents") + op10
    # ("Examine").  Range 0–130 covers all enum_1033 entries.
    if_set_events(session, (IFACE_ITEM_SETS, 2),
                  0, ENUM_1033_SIZE - 1,
                  IfEvent.Op1 | IfEvent.Op10)

    # IF_SETEVENTS on 430:0 (items) — op1 ("Unpack") + op10 ("Examine").
    # Range 0–27 covers all 28 inventory slots.
    if_set_events(session, (IFACE_ITEM_SETS_SIDE, 0),
                  0, 27, IfEvent.Op1 | IfEvent.Op10)

    # Send the backpack — the side panel onload reads inv 93.
    inv_send(session, _get_inv(session))

    logger.info(f"[{session.username}] Item Sets interface opened")


# ── main list handler (451:2) — pack or contents ─────────────────

def _on_itemlist_click(session, server, **kw):
    """Handle clicks on the item sets list (451:2).

    op1: Pack (if player has all components) or Contents message.
    op10: Examine the set item.
    """
    sub = kw.get("sub", -1)
    op = kw.get("op", 1)

    # Resolve sub → set_id via the enum_1033 index map
    set_id = INDEX_TO_SET.get(sub)
    if set_id is None:
        return
    components = ITEM_SETS.get(set_id)
    if components is None:
        return

    obj_types = getattr(server, "obj_types", None)

    if op == 10:
        # Examine — send the item examine text
        if obj_types and set_id in obj_types:
            mes(session, obj_types[set_id].examine
                if hasattr(obj_types[set_id], "examine")
                and obj_types[set_id].examine
                else obj_types[set_id].name)
        return

    # op1 — pack or contents
    backpack = _get_inv(session)

    if _has_all_components(backpack, components):
        # Pack: remove all components, add the set item
        # Count needed per-component (handles duplicates)
        needed = {}
        for c in components:
            needed[c] = needed.get(c, 0) + 1
        for obj_id, qty in needed.items():
            inv_remove(backpack, obj_id, qty)
        inv_add(backpack, server, set_id, 1)
        inv_send(session, backpack)
    else:
        # Contents: tell the player what's in the set
        mes(session, _contents_message(set_id, components, obj_types))


# ── side panel handler (430:0) — unpack ──────────────────────────

def _on_side_click(session, server, **kw):
    """Handle clicks on the inventory side panel (430:0).

    op1: Unpack a set item into its components.
    op10: Examine the item.
    """
    sub = kw.get("sub", -1)
    op = kw.get("op", 1)

    backpack = _get_inv(session)
    if sub < 0 or sub >= backpack.size:
        return

    entry = backpack[sub]
    if entry is None:
        return
    item_id, item_count = entry

    obj_types = getattr(server, "obj_types", None)

    if op == 10:
        # Examine
        if obj_types and item_id in obj_types:
            mes(session, obj_types[item_id].examine
                if hasattr(obj_types[item_id], "examine")
                and obj_types[item_id].examine
                else obj_types[item_id].name)
        return

    # op1 — unpack
    # Resolve noted → unnoted if necessary (CS2 does oc_uncert)
    unnoted_id = _resolve_unnoted(item_id, obj_types)

    components = ITEM_SETS.get(unnoted_id)
    if components is None:
        return

    # Check free space: we remove 1 item and add N components, so we
    # need (N - 1) free slots.  If N == 1 the slot freed by removal
    # is enough.
    free = backpack.free_space()
    # The set item itself occupies 1 slot which will be freed by removal,
    # so we need free >= len(components) - 1.
    if free < len(components) - 1:
        mes(session, "Not enough space in your inventory.")
        return

    # Remove 1× the set item (noted or unnoted — whichever is in inv)
    inv_remove(backpack, item_id, 1)

    # Add each component (always unnoted)
    for comp_id in components:
        inv_add(backpack, server, comp_id, 1)

    inv_send(session, backpack)


# ── plugin registration ──────────────────────────────────────────

class ItemSetsPlugin(PluginScript):
    """Item set pack/unpack — GE clerk op5."""

    def startup(self, context, server):
        # Register op5 ("Sets") on all 4 GE clerks
        bus = context.event_bus
        for npc_id in GE_CLERKS:
            on_op_npc(bus, OP_SETS, npc_id,
                      lambda session, _s=server, **kw:
                          _on_item_sets_open(session, _s, **kw))

        # 451:2 — main set list clicks (pack / contents / examine)
        on_if_button_id(bus, IFACE_ITEM_SETS, 2,
                        lambda session, _s=server, **kw:
                            _on_itemlist_click(session, _s, **kw))

        # 430:0 — side panel inventory clicks (unpack / examine)
        on_if_button_id(bus, IFACE_ITEM_SETS_SIDE, 0,
                        lambda session, _s=server, **kw:
                            _on_side_click(session, _s, **kw))

        logger.info("ItemSetsPlugin registered "
                    f"({len(ITEM_SETS)} sets, {len(INDEX_TO_SET)} index entries)")
