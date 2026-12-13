"""
content/grand_exchange/grand_exchange.py — Grand Exchange plugin (GE-1).

Sitting GE-1: interface open, state transmit, collection box open.

Mirrors what rsmod would do in content/interfaces/grandexchange/ if it
existed (it does not — OpenRune has no GE implementation). Built from
the rev-239 CS2 scripts and rsprot wire format instead.

TRIGGER
    GE clerks 2148–2151: op3=Exchange opens 465+467, op4=History opens 383.
    Bank NPC "Collect" op opens 402 (collection box).

WIRE
    UPDATE_STOCKMARKET_SLOT_V1 (opcode 56, size 20, @Consistent):
    p1(slot) p1(status) p2(obj) p4(price) p4(count)
    p4(completedCount) p4(completedGold)

INTERFACE ONLOAD CHAIN
    465:0 universe carries onload → ge_offers_init (cs2 803):
      - draws ~steelborder on ge_offers:frame
      - iterates enum_245 to init 8 index slot boxes
      - inits setup panel, details panel
      - binds setonvartransmit on varps magic_carpet_var + armourhitsound
      - binds setonstocktransmit → switchpanel

    467:0 items carries onload → ge_offer_side_init (cs2 781):
      - creates inventory slot children
      - binds setoninvtransmit{inv} + setonvartransmit{bankpin_2, armourhitsound}

    402:0 universe carries onload → ge_collect_init (cs2 788):
      - iterates enum_1011 to init 8 collect slot boxes
      - inits "Collect to inventory" + "Collect to bank" buttons

    All interface drawing is CS2-driven from the onload hooks — the
    server's only job is:
      1. Open the interface pair
      2. Transmit 8× UPDATE_STOCKMARKET_SLOT_V1 (offer state)
      3. Transmit 8× collection inv (items waiting for pickup)
      4. Transmit the backpack (side panel reads it)
"""

import json
import logging
import os

from api.config import refs
from engine.events.event_bus import PluginScript
from engine.game.inv import (Inv, INV_BANK, get_inv, inv_send, inv_add,
                              inv_remove, inv_count, inv_has, _get_inv)
from api.player_output.output import _send, _flush_varps, _synth_sound
from api.player_output.ui_api import (if_open_main_side_pair,
                                      if_open_main_modal, if_set_events,
                                      run_client_script, mes, count_dialog)
from api.player_output.interfaces import IfEvent
from api.script.script_dsl import (on_op_npc, on_op_loc, on_player_login,
                                   on_if_button_id)
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt, ServerProt

from content.grand_exchange.ge_defs import (
    GE_CLERKS, OP_EXCHANGE, OP_HISTORY,
    IFACE_GE_OFFERS, IFACE_GE_SIDE, IFACE_GE_COLLECT, IFACE_GE_HISTORY,
    COLLECTION_INVS, COLLECTION_INV_SIZE, GE_SLOTS, OBJ_COINS,
    STATUS_EMPTY, STATUS_BUY_ACTIVE, STATUS_SELL_ACTIVE,
    TYPE_BUY, TYPE_SELL,
    COLLECT_SLOT_ITEMS, COLLECT_SLOT_COINS,
    VARBIT_NEWOFFER_QUANTITY, VARBIT_NEWOFFER_TYPE,
    VARBIT_NEWOFFER_PRICE, VARBIT_SELECTED_SLOT,
    VARP_TRADINGPOST_SEARCH, VARP_GE_LAST_SEARCHED,
    VARP_GE_LAST_OFFER_ITEM, VARP_GE_LAST_OFFER_QUANTITY,
    VARP_GE_LAST_OFFER_PRICE,
    SOUND_GE_OFFER_PLACED, SOUND_GE_COIN_POUCH,
    CS2_GE_ITEM_SEARCH,
    CMP_CONFIRM,
    GEOffer, LOC_GE_BOOTH,
)

logger = logging.getLogger("rsprox.content.ge")

# ── persistence path ──────────────────────────────────────────────
GE_DATA_DIR  = "data"
GE_DATA_FILE = os.path.join(GE_DATA_DIR, "grand_exchange.json")


# ── packet builder ────────────────────────────────────────────────

def _build_stockmarket_slot_v1(slot, status, obj, price, count,
                              completed_count, completed_gold):
    buf = JagBuf(capacity=20)
    buf.p1(slot)
    buf.p1(status)
    buf.p2(obj)
    buf.p4(price)
    buf.p4(count)
    buf.p4(completed_count)
    buf.p4(completed_gold)
    return buf.to_bytes()


def _send_stockmarket_slot(session, slot, status=STATUS_EMPTY,
                           obj=0, price=0, count=0,
                           completed_count=0, completed_gold=0):
    """Send UPDATE_STOCKMARKET_SLOT_V1 for one slot.

    Wire (RSProx 243, @Consistent — no alt encodings):
    p1(slot) p1(status) p2(obj) p4(price) p4(count)
    p4(completedCount) p4(completedGold)

    When status==0 the client treats the slot as empty/reset.
    """
    payload = _build_stockmarket_slot_v1(slot, status, obj, price, count,
                                       completed_count, completed_gold)
    _send(session, ServerProt.UPDATE_STOCKMARKET_SLOT_V1,
          payload,
          f"UPDATE_STOCKMARKET_SLOT_V1(slot={slot}, status={status})")


def _send_offer(session, offer):
    """Send UPDATE_STOCKMARKET_SLOT_V1 from a GEOffer dataclass."""
    _send_stockmarket_slot(
        session, offer.slot, offer.status,
        offer.obj_id, offer.price, offer.quantity,
        offer.completed_count, offer.completed_gold)


# ── collection inv helpers ────────────────────────────────────────

def _get_collection_inv(session, slot):
    """Get or create the 2-slot collection inv for a GE slot."""
    inv_id = COLLECTION_INVS[slot]
    inv = session.invs.get(inv_id)
    if inv is None:
        inv = Inv(inv_id, COLLECTION_INV_SIZE, stack="always", scope="temp")
        session.invs[inv_id] = inv
    return inv


def _send_all_collection_invs(session):
    """Transmit all 8 collection inventories."""
    for slot in range(GE_SLOTS):
        inv = _get_collection_inv(session, slot)
        inv_send(session, inv, force_full=True)


# ── GE state reset (matches Zenyte GrandExchange.reset + resetGEVars) ─

def _reset_ge_state(session):
    """Reset the GE setup-panel state before opening the interface.

    Matches Zenyte GrandExchange.reset() + resetGEVars() + sendBit(SLOT, 0).
    Without this, the client reads stale varps from VARP_RESET (all zeros),
    causing varp 1151 = 0 → obj 0 = Dwarf remains, and ge_newoffer_type
    may hold a stale value from a previous offer.
    """
    pv = session.varps

    # reset() — Zenyte GrandExchange.java line 421-428
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)   # quantity = 1 (not 0!)
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, 0)      # price = 0
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)     # item = none (NOT 0!)

    # sendBit(SLOT_VARPBIT, 0) — Zenyte line 398
    pv.set_varbit(VARBIT_SELECTED_SLOT, 0)

    # resetGEVars() — Zenyte line 404-413; varps 3204-3218 = -1
    for varp_id in range(3204, 3220, 2):
        pv.set_varp(varp_id, -1)

    _flush_varps(session)


# ── RESUME_P_OBJDIALOG handler ────────────────────────────────────

def _handle_resume_obj_dialog(session, payload, players):
    """Client selected an item from the GE search bar.

    Wire (rsprot @Consistent): g2(obj).  2 bytes, unsigned.
    Real game (probe tick 98) sets four values:
      varp 2674 (ge_last_searched) = obj
      varbit 4398 (ge_newoffer_price) = guide price
      varbit 4396 (ge_newoffer_quantity) = 1
      varp 1151 (tradingpost_search) = obj
    """
    obj_id = int.from_bytes(payload[:2], "big")
    if obj_id <= 0:
        return
    logger.info("[%s] RESUME_P_OBJDIALOG: GE item search selected obj %s", session.username, obj_id)

    pv = session.varps

    # Look up guide price from obj cost field (fallback to 1)
    server = getattr(session, '_ge_server_ref', None)
    from content.grand_exchange.ge_price_manager import get_guide_price
    obj_types = getattr(server, "obj_types", None) if server else None
    guide_price = get_guide_price(obj_id, obj_types)

    # Matches real game probe tick 98
    pv.set_varp(VARP_GE_LAST_SEARCHED, obj_id)         # varp 2674
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, guide_price)  # varbit 4398
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)         # varbit 4396
    pv.set_varp(VARP_TRADINGPOST_SEARCH, obj_id)       # varp 1151
    _flush_varps(session)


# ── index slot click handler ──────────────────────────────────────

def _on_index_slot_click(session, slot, op=1, sub=-1, **_):
    """IF_BUTTON on an index slot (465:7–14).

    The client sends IF_BUTTONX with sub indicating what was clicked:
      sub 2 — transparent overlay on an existing offer (view/abort)
      sub 3 — "Create Buy offer" button
      sub 4 — "Create Sell offer" button

    Script 805 handles this CLIENT-SIDE (setting ge_selectedslot and
    ge_newoffer_type), but has an early-return path when the collection
    inv has uncollected items. The SERVER must also set the varps to
    match Zenyte's GrandExchange.buy()/sell() methods.
    """
    username = session.username.lower()
    key = (username, slot)
    offer = _offer_book.get(key)
    pv = session.varps

    if offer is None or offer.status == STATUS_EMPTY:
        # ── Empty slot — buy or sell setup ────────────────────────
        # Determine buy vs sell from the sub-component clicked.
        # Sub 3 = Buy, Sub 4 = Sell. Fallback: op 1 = buy, op 2 = sell
        # (for IF_BUTTON which has no sub).
        if sub == 3 or (sub == -1 and op == 1):
            _setup_buy(session, slot)
        elif sub == 4 or (sub == -1 and op == 2):
            _setup_sell(session, slot)
        else:
            # Sub 2 on empty slot with no collectables — do nothing
            pass
    else:
        # ── Active/completed/cancelled slot ───────────────────────
        if sub == 2 and op == 1:
            # View offer details
            pv.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)
            _flush_varps(session)
            logger.info(f"[{session.username}] GE view offer: slot {slot}")
        elif sub == 2 and op == 2:
            # Abort
            _on_abort(session, getattr(session, '_ge_server_ref', None), slot)
        elif op == 2:
            # Legacy fallback abort (no sub)
            _on_abort(session, getattr(session, '_ge_server_ref', None), slot)


def _setup_buy(session, slot):
    """Server-side buy setup — matches Zenyte GrandExchange.buy(slot, true).

    Sets varps/varbits so the CS2 setup panel renders correctly even if
    script 805's client-side handler hits its early-return path (which
    happens when the collection inv has uncollected items).
    """
    pv = session.varps

    # reset() — clear previous setup state
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, 0)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)

    # viewOffer(slot) — select this slot
    pv.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)

    # ge_newoffer_type = 0 (buy)
    pv.set_varbit(VARBIT_NEWOFFER_TYPE, 0)

    _flush_varps(session)

    # Open item search bar (RUNCLIENTSCRIPT 750)
    run_client_script(session, CS2_GE_ITEM_SEARCH,
                      "What would you like to buy?", 1, -1, 1)
    logger.info(f"[{session.username}] GE buy setup: slot {slot}")


def _setup_sell(session, slot):
    """Server-side sell setup — matches Zenyte GrandExchange.sell(slot, true).

    Sets varps/varbits so the CS2 setup panel renders in sell mode.
    The player then clicks an item in the side panel (467:0) to select it.
    """
    pv = session.varps

    # reset()
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, 0)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)

    # viewOffer(slot)
    pv.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)

    # ge_newoffer_type = 1 (sell)
    pv.set_varbit(VARBIT_NEWOFFER_TYPE, 1)

    _flush_varps(session)

    logger.info(f"[{session.username}] GE sell setup: slot {slot}")


def _on_side_panel_click(session, server, sub=-1, obj=-1, op=1, **_):
    """IF_BUTTONX on 467:0 — player clicked an item in the side panel.

    Matches Zenyte GrandExchangeOffersInterface line 155-175 +
    GrandExchange.sell(Item). Validates the item is GE-tradeable,
    resolves noted→unnoted, sets the setup varps to populate the
    sell offer panel.
    """
    if op == 10:
        # Examine — not implemented, skip
        return

    backpack = _get_inv(session)
    if sub < 0 or sub >= backpack.size:
        return
    entry = backpack[sub]
    if entry is None:
        return

    item_id, item_count = entry

    # Resolve noted→unnoted
    obj_types = getattr(server, "obj_types", None)
    sell_id = item_id
    if obj_types and item_id in obj_types:
        ot = obj_types[item_id]
        # If this is a noted item (certtemplate != -1), use the unnoted link
        if ot.certtemplate != -1 and ot.certlink > 0:
            sell_id = ot.certlink

    # Validate tradeable on GE
    if obj_types and sell_id in obj_types:
        ot = obj_types[sell_id]
        if not ot.stockmarket:
            mes(session, "This item can't be traded on the Grand Exchange.")
            return
        if not ot.tradeable:
            mes(session, "This item is untradeable.")
            return
    if sell_id == OBJ_COINS:
        mes(session, "This item can't be traded on the Grand Exchange.")
        return

    # Count total of this item in backpack (noted + unnoted).
    # The cache sets certlink on BOTH forms: unnoted→noted and noted→unnoted.
    # So ot.certlink on the unnoted sell_id directly gives the noted obj.
    total_count = inv_count(backpack, sell_id)
    if obj_types and sell_id in obj_types:
        ot = obj_types[sell_id]
        if ot.certlink > 0 and ot.certlink != sell_id:
            total_count += inv_count(backpack, ot.certlink)

    # Guide price
    from content.grand_exchange.ge_price_manager import get_guide_price
    guide_price = get_guide_price(sell_id, obj_types)

    pv = session.varps

    # Set setup state — matches Zenyte sell(Item) lines 183-195
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, total_count)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, sell_id)
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, guide_price)
    pv.set_varbit(VARBIT_NEWOFFER_TYPE, 1)  # sell

    # If no slot is selected yet, auto-select a free one
    current_slot = pv.get_varbit(VARBIT_SELECTED_SLOT)
    if current_slot < 1:
        free = _find_free_slot(session)
        if free is not None:
            pv.set_varbit(VARBIT_SELECTED_SLOT, free + 1)
        else:
            mes(session, "All GE slots are in use.")
            _flush_varps(session)
            return

    _flush_varps(session)

    item_name = ""
    if obj_types and sell_id in obj_types:
        item_name = obj_types[sell_id].name
    logger.info(f"[{session.username}] GE sell item selected: "
                f"obj={sell_id} ({item_name}) qty={total_count} "
                f"price={guide_price}")


def _find_free_slot(session):
    """Find the first empty GE slot for this player, or None."""
    username = session.username.lower()
    for i in range(GE_SLOTS):
        if (username, i) not in _offer_book:
            return i
    return None


# ── collection pickup ─────────────────────────────────────────────

def _on_collect_all(session, op=1, **_):
    """465:6 — Collect all items from all slots.

    op=1 → collect to inventory, op=2 → collect to bank.
    Matches Zenyte GrandExchange.collectAll().
    """
    to_bank = (op == 2)
    username = session.username.lower()
    any_collected = False

    if to_bank:
        target = get_inv(session, INV_BANK)
    else:
        target = _get_inv(session)

    for slot in range(GE_SLOTS):
        key = (username, slot)
        offer = _offer_book.get(key)
        if offer is None:
            continue

        collection = _get_collection_inv(session, slot)
        for i in range(collection.size):
            entry = collection[i]
            if entry is None:
                continue
            obj_id, count = entry
            if count <= 0:
                continue

            added = inv_add(target, _server_ref, obj_id, count)

            if added > 0:
                if added >= count:
                    collection[i] = None
                else:
                    collection[i] = (obj_id, count - added)
                any_collected = True

        inv_send(session, collection, force_full=True)

        # If both collection slots are empty and offer is done, clear it
        if _collection_empty(collection) and _offer_finished(offer):
            _clear_finished_offer(session, username, slot, offer)

    if any_collected:
        if not to_bank:
            inv_send(session, target)
        _save_collection_state(session)
        _save_ge_data()


def _on_collect_slot(session, op=1, sub=-1, **_):
    """465:23 (details_status) — handles abort, modify, and collect.

    Script819 cc_creates children on details_status:
      sub 0 = Abort offer
      sub 1 = Modify offer (not yet implemented)
      sub 2 = Collect item slot 0
      sub 3 = Collect coins slot 1
    """
    # Sub 0 → abort the viewed offer
    if sub == 0:
        server = getattr(session, '_ge_server_ref', None)
        _on_abort_button(session, server)
        return

    pv = session.varps
    ge_slot = pv.get_varbit(VARBIT_SELECTED_SLOT) - 1
    if ge_slot < 0 or ge_slot >= GE_SLOTS:
        return

    collect_idx = sub - 2  # sub 2 → idx 0, sub 3 → idx 1
    if collect_idx < 0 or collect_idx >= COLLECTION_INV_SIZE:
        return

    username = session.username.lower()
    key = (username, ge_slot)
    offer = _offer_book.get(key)
    if offer is None:
        return

    collection = _get_collection_inv(session, ge_slot)
    entry = collection[collect_idx]
    if entry is None:
        return
    obj_id, count = entry
    if count <= 0:
        return

    to_bank = (op == 3)
    if to_bank:
        target = get_inv(session, INV_BANK)
        full_msg = "Not enough space in your bank."
    else:
        target = _get_inv(session)
        full_msg = "Not enough space in your inventory."

    # Noted/unnoted swap: script818 swaps op1/op2 when count > 1,
    # so the server must apply the same swap then note when effective == 2.
    # Zenyte: collectFromBox option swap + toNote().
    add_id = obj_id
    if not to_bank and op in (1, 2):
        effective = (2 if op == 1 else 1) if count > 1 else op
        if effective == 2:
            obj_types = getattr(_server_ref, 'obj_types', None)
            noted = _get_noted_id(obj_id, obj_types)
            if noted > 0:
                add_id = noted

    added = inv_add(target, _server_ref, add_id, count)
    if added <= 0:
        mes(session, full_msg)
        return

    if added >= count:
        collection[collect_idx] = None
    else:
        collection[collect_idx] = (obj_id, count - added)
        mes(session, full_msg)

    inv_send(session, collection, force_full=True)
    if not to_bank:
        inv_send(session, target)

    # If both slots empty and offer done, clear it
    if _collection_empty(collection) and _offer_finished(offer):
        _clear_finished_offer(session, username, ge_slot, offer)

    _save_collection_state(session)
    _save_ge_data()


def _collection_empty(collection):
    """True if both slots of a collection inv are empty."""
    for i in range(collection.size):
        entry = collection[i]
        if entry is not None and entry[1] > 0:
            return False
    return True


def _offer_finished(offer):
    """True if the offer is completed, cancelled, or aborted."""
    return offer.status not in (STATUS_BUY_ACTIVE, STATUS_SELL_ACTIVE)


def _clear_finished_offer(session, username, slot, offer):
    """Remove a fully-collected finished offer from the book.

    Records the offer in history, sends an empty stockmarket slot
    so the client re-draws the index as an available slot.
    """
    key = (username, slot)
    del _offer_book[key]
    _send_stockmarket_slot(session, slot)

    # Return to index view — setting ge_selectedslot to 0 triggers
    # ge_offers_switchpanel via setonvartransmit{armourhitsound}.
    session.varps.set_varbit(VARBIT_SELECTED_SLOT, 0)
    _flush_varps(session)

    # Record in history (matches Zenyte — only if amount != 0)
    if offer.completed_count > 0:
        _add_history(username, {
            "obj_id": offer.obj_id,
            "quantity": offer.completed_count,
            "price": offer.completed_gold,
            "type": offer.offer_type,
        })

    logger.info(f"[{session.username}] GE slot {slot} cleared after collection")


def _add_history(username, entry):
    """Add a history entry, capping at MAX_HISTORY."""
    if username not in _history_data:
        _history_data[username] = []
    _history_data[username].append(entry)
    while len(_history_data[username]) > MAX_HISTORY:
        _history_data[username].pop(0)


# ── noted item helper ─────────────────────────────────────────────

def _get_noted_id(unnoted_id, obj_types):
    """Find the noted form of an unnoted item, or -1.

    The cache encodes this as: noted item has certlink = unnoted_id
    and certtemplate != -1.
    """
    if obj_types is None:
        return -1
    for oid, ot in obj_types.items():
        if ot.certlink == unnoted_id and ot.certtemplate != -1:
            return oid
    return -1


# ── matching engine ───────────────────────────────────────────────
# Port of Zenyte GrandExchangeOfferExecutor.java.
# Runs synchronously when an offer is created. Scans _offer_book for
# compatible counter-offers from other players, fills both sides, and
# deposits results into collection inventories.

def _match_offer(session, new_offer):
    """Try to match a newly-created offer against existing counter-offers.

    Buy offers match against sells at ≤ buy price.
    Sell offers match against buys at ≥ sell price.
    Exchange price = the existing (resting) offer's price.
    Surplus coins refunded to buyer immediately.
    """
    matches = _find_matching_offers(new_offer)
    if not matches:
        return

    is_buy = new_offer.offer_type == TYPE_BUY
    _sort_matches(matches, is_buy)

    remaining = new_offer.remaining
    any_filled = False

    # Iterate from the end (best match last after sort)
    for counter in reversed(matches):
        if remaining <= 0:
            break
        fill_qty = min(remaining, counter.remaining)
        if fill_qty <= 0:
            continue

        # Exchange price = the resting (existing) offer's price
        if is_buy:
            exchange_price = counter.price
        else:
            exchange_price = counter.price

        exchange_gold = fill_qty * exchange_price

        # ── Update the counter-offer (resting side) ───────────
        counter.completed_count += fill_qty
        counter.completed_gold += exchange_gold

        # Deposit into counter's collection inv
        if counter.offer_type == TYPE_SELL:
            # Seller gets coins
            _deposit_to_collection(counter.owner, counter.slot,
                                   COLLECT_SLOT_COINS, OBJ_COINS,
                                   exchange_gold)
        else:
            # Buyer gets items
            _deposit_to_collection(counter.owner, counter.slot,
                                   COLLECT_SLOT_ITEMS, new_offer.obj_id,
                                   fill_qty)
            # Buyer gets surplus refund if their price > exchange price
            surplus = fill_qty * (counter.price - exchange_price)
            if surplus > 0:
                _deposit_to_collection(counter.owner, counter.slot,
                                       COLLECT_SLOT_COINS, OBJ_COINS,
                                       surplus)

        # Update counter status
        if counter.completed_count >= counter.quantity:
            counter.status = counter.complete_status()

        # Notify the counter-offer owner if online
        _notify_owner(counter)

        # ── Update the new offer (aggressor side) ─────────────
        new_offer.completed_count += fill_qty
        new_offer.completed_gold += exchange_gold

        if is_buy:
            # Buyer gets items
            _deposit_to_collection(new_offer.owner, new_offer.slot,
                                   COLLECT_SLOT_ITEMS, new_offer.obj_id,
                                   fill_qty)
            # Buyer gets surplus refund
            surplus = fill_qty * (new_offer.price - exchange_price)
            if surplus > 0:
                _deposit_to_collection(new_offer.owner, new_offer.slot,
                                       COLLECT_SLOT_COINS, OBJ_COINS,
                                       surplus)
        else:
            # Seller gets coins
            _deposit_to_collection(new_offer.owner, new_offer.slot,
                                   COLLECT_SLOT_COINS, OBJ_COINS,
                                   exchange_gold)

        remaining = new_offer.remaining
        any_filled = True

        logger.info(
            f"GE MATCH: {fill_qty}x obj {new_offer.obj_id} @ "
            f"{exchange_gold // fill_qty}/ea — "
            f"{new_offer.owner} {'bought from' if is_buy else 'sold to'} "
            f"{counter.owner}")

        # Feed the rolling price tracker
        from content.grand_exchange.ge_price_manager import post_trade
        post_trade(new_offer.obj_id, fill_qty, exchange_price)

    # Update new offer status
    if new_offer.completed_count >= new_offer.quantity:
        new_offer.status = new_offer.complete_status()

    if any_filled:
        # Refresh the aggressor's collection inv + stockmarket slot
        collection = _get_collection_inv(session, new_offer.slot)
        inv_send(session, collection, force_full=True)
        _send_offer(session, new_offer)
        _save_collection_state(session)


def _find_matching_offers(offer):
    """Find all counter-offers that can fill this offer.

    Filters: same item, opposite type, price compatible, active, not
    own offers. Matches Zenyte GrandExchangeOfferExecutor.getMatchingOffers().
    """
    matches = []
    is_buy = offer.offer_type == TYPE_BUY

    for (owner, slot), o in _offer_book.items():
        # Skip own offers
        if owner == offer.owner:
            continue
        # Must be opposite type
        if o.offer_type == offer.offer_type:
            continue
        # Must be same item
        if o.obj_id != offer.obj_id:
            continue
        # Must be active
        if not o.is_active:
            continue
        # Must have remaining quantity
        if o.remaining <= 0:
            continue
        # Price compatibility
        if is_buy:
            # Buy: my price must be >= seller's asking price
            if offer.price < o.price:
                continue
        else:
            # Sell: my price must be <= buyer's bid price
            if offer.price > o.price:
                continue

        matches.append(o)

    return matches


def _sort_matches(matches, is_buy):
    """Sort matches so the best deal is LAST (iterated with reversed()).

    Buy: sellers sorted descending by price (worst first), then oldest.
    Sell: buyers sorted ascending by price (worst first), then oldest.
    This way reversed() iteration hits cheapest seller / highest buyer first.
    """
    if is_buy:
        # Worst sellers first → best (cheapest) sellers last
        matches.sort(key=lambda o: (-o.price, -o.created_at))
    else:
        # Worst buyers first → best (highest) buyers last
        matches.sort(key=lambda o: (o.price, -o.created_at))


def _deposit_to_collection(owner, slot, collect_slot, obj_id, count):
    """Add items/coins to a player's collection inv.

    ALWAYS updates _collection_data (for JSON persistence).
    ALSO updates the live session inv if the player is online.
    """
    # Always update _collection_data so _save_ge_data() persists it
    if owner not in _collection_data:
        _collection_data[owner] = {}
    slot_key = str(slot)
    if slot_key not in _collection_data[owner]:
        _collection_data[owner][slot_key] = [None, None]
    slot_data = _collection_data[owner][slot_key]
    while len(slot_data) <= collect_slot:
        slot_data.append(None)
    existing = slot_data[collect_slot]
    old_count = existing[1] if existing and len(existing) >= 2 else 0
    slot_data[collect_slot] = [obj_id, old_count + count]

    # Also update the live session inv if the player is online
    for _idx, s in _get_all_sessions().items():
        if getattr(s, 'username', '').lower() == owner:
            inv = _get_collection_inv(s, slot)
            existing_inv = inv[collect_slot]
            old_inv = existing_inv[1] if existing_inv else 0
            inv[collect_slot] = (obj_id, old_inv + count)
            return


def _notify_owner(offer):
    """If the offer owner is online, send updated stockmarket slot +
    collection inv so their client shows the fill immediately."""
    for _idx, s in _get_all_sessions().items():
        if getattr(s, 'username', '').lower() == offer.owner:
            _send_offer(s, offer)
            inv = _get_collection_inv(s, offer.slot)
            inv_send(s, inv, force_full=True)
            _synth_sound(s, SOUND_GE_COIN_POUCH, delay=0)
            logger.info(f"ge: notified {offer.owner} — slot {offer.slot} "
                        f"status {offer.status}")
            return
    logger.info(f"ge: {offer.owner} offline — skipped live notification")


_sessions_ref = None  # set during startup
_server_ref = None    # set during startup — needed for inv_add stackability


def _get_all_sessions():
    """Return the global players dict {index: session}."""
    if _sessions_ref is not None:
        return _sessions_ref
    return {}


# ── offer creation ────────────────────────────────────────────────

def _on_confirm(session, server, op=1, sub=-1, **_):
    """Confirm button (465:30) — create a buy or sell offer.

    Reads varbits written by the CS2 setup panel:
      ge_selectedslot  (4439) — 1-indexed, 0=none
      ge_newoffer_type (4397) — 0=buy, 1=sell
      ge_newoffer_quantity (4396) — item count
      ge_newoffer_price    (4398) — price per item
      tradingpost_search (varp 1151) — selected item
    """
    pv = session.varps

    slot_1indexed = pv.get_varbit(VARBIT_SELECTED_SLOT)
    if slot_1indexed < 1 or slot_1indexed > GE_SLOTS:
        mes(session, "Invalid slot.")
        return
    slot = slot_1indexed - 1

    offer_type = pv.get_varbit(VARBIT_NEWOFFER_TYPE)   # 0=buy, 1=sell
    quantity   = pv.get_varbit(VARBIT_NEWOFFER_QUANTITY)
    price      = pv.get_varbit(VARBIT_NEWOFFER_PRICE)
    obj_id     = pv.varps.get(VARP_TRADINGPOST_SEARCH, 0)

    # ── validation ────────────────────────────────────────────────
    if obj_id <= 0:
        mes(session, "You haven't selected an item.")
        return
    if quantity <= 0:
        mes(session, "You must choose a quantity.")
        return
    if price <= 0:
        mes(session, "You must set a price.")
        return

    username = session.username.lower()
    key = (username, slot)
    if key in _offer_book:
        mes(session, "That slot already has an offer.")
        return

    # Check item is tradeable on the GE
    obj_types = getattr(server, "obj_types", None)
    if obj_types and obj_id in obj_types:
        if not obj_types[obj_id].stockmarket:
            mes(session, "This item can't be traded on the Grand Exchange.")
            return

    backpack = _get_inv(session)

    if offer_type == TYPE_BUY:
        # Buy: deduct coins
        total_cost = quantity * price
        if total_cost <= 0 or total_cost > 2_147_483_647:
            mes(session, "Total cost exceeds the maximum.")
            return
        if not inv_has(backpack, OBJ_COINS, total_cost):
            mes(session, "You don't have enough coins.")
            return
        inv_remove(backpack, OBJ_COINS, total_cost)
        status = STATUS_BUY_ACTIVE
    elif offer_type == TYPE_SELL:
        # Sell: deduct items (handle noted + unnoted forms)
        # Count both forms in the backpack
        total_available = inv_count(backpack, obj_id)
        noted_id = _get_noted_id(obj_id, obj_types)
        if noted_id > 0 and noted_id != obj_id:
            total_available += inv_count(backpack, noted_id)

        if total_available < quantity:
            mes(session, "You don't have enough of that item.")
            return

        # Remove from noted form first (matches Zenyte), then unnoted
        remaining = quantity
        if noted_id > 0 and noted_id != obj_id:
            noted_count = inv_count(backpack, noted_id)
            remove_noted = min(remaining, noted_count)
            if remove_noted > 0:
                inv_remove(backpack, noted_id, remove_noted)
                remaining -= remove_noted
        if remaining > 0:
            inv_remove(backpack, obj_id, remaining)
        status = STATUS_SELL_ACTIVE
    else:
        mes(session, "Invalid offer type.")
        return

    # ── create offer ──────────────────────────────────────────────
    import time
    offer = GEOffer(
        owner=username,
        slot=slot,
        offer_type=offer_type,
        obj_id=obj_id,
        quantity=quantity,
        price=price,
        completed_count=0,
        completed_gold=0,
        status=status,
        created_at=time.time(),
    )
    _offer_book[key] = offer

    # ── Run the matching engine ───────────────────────────────────
    _match_offer(session, offer)

    # Post-confirm: set "last offer" varps (probe tick 103)
    pv.set_varp(VARP_GE_LAST_OFFER_ITEM, obj_id)
    pv.set_varp(VARP_GE_LAST_OFFER_QUANTITY, quantity)
    pv.set_varp(VARP_GE_LAST_OFFER_PRICE, price)

    # Reset setup state (probe tick 103)
    pv.set_varbit(VARBIT_NEWOFFER_PRICE, 0)
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 0)
    pv.set_varbit(VARBIT_SELECTED_SLOT, 0)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)
    _flush_varps(session)

    # Send the updated slot — triggers setonstocktransmit CS2 redraw
    _send_offer(session, offer)

    # Play sounds (probe tick 103: 3925 delay=5, 3928 delay=0)
    _synth_sound(session, SOUND_GE_OFFER_PLACED, delay=5)
    _synth_sound(session, SOUND_GE_COIN_POUCH, delay=0)

    # Update the backpack
    inv_send(session, backpack)

    _save_ge_data()

    type_str = "Buy" if offer_type == TYPE_BUY else "Sell"
    logger.info(f"[{session.username}] GE {type_str}: slot={slot} "
                f"obj={obj_id} qty={quantity} price={price}")


def _on_abort_button(session, server, **_):
    """465:22 — Abort the currently viewed offer.

    Reads ge_selectedslot to find which slot, then delegates to _on_abort.
    Matches Zenyte GrandExchange.abortOffer() (no-arg version).
    """
    pv = session.varps
    slot = pv.get_varbit(VARBIT_SELECTED_SLOT) - 1
    if slot < 0 or slot >= GE_SLOTS:
        return
    _on_abort(session, server, slot)


def _on_back_button(session, **_):
    """465:4 — Back button, return to index view.

    Resets ge_selectedslot to 0, which triggers the CS2
    ge_offers_switchpanel via setonvartransmit{armourhitsound}
    to show the index panel and hide details/setup.
    """
    pv = session.varps
    pv.set_varbit(VARBIT_SELECTED_SLOT, 0)
    _flush_varps(session)


def _on_setup_button(session, server, sub=-1, op=1, **_):
    """465:24 — Quantity and price buttons in the setup panel.

    Sub mapping (from Zenyte GrandExchangeOffersInterface + CS2 decompile):
      0:  Search icon (re-open item search)
      1:  -1 quantity
      2:  +1 quantity
      3:  +1 quantity (visual duplicate)
      4:  +10 quantity
      5:  +100 quantity
      6:  +1000 / All quantity
      7:  Custom quantity (opens input dialog)
      8:  Price -1
      9:  Price +1
      10: Price -5%
      11: Guide price
      12: Custom price (opens input dialog)
      13: Price +5%

    The CS2 handles the client-side visual, but the server must also
    update its varp copy so _on_confirm reads the right values.
    """
    pv = session.varps
    obj_id = pv.varps.get(VARP_TRADINGPOST_SEARCH, 0)
    if obj_id <= 0 and sub != 0:
        return  # no item selected, ignore non-search buttons

    is_sell = pv.get_varbit(VARBIT_NEWOFFER_TYPE) == 1
    obj_types = getattr(server, "obj_types", None)

    # ── Search icon ───────────────────────────────────────────
    if sub == 0:
        if is_sell:
            # Re-open sell: no search needed, do nothing
            pass
        else:
            run_client_script(session, CS2_GE_ITEM_SEARCH,
                              "What would you like to buy?", 1, -1, 1)
        return

    # ── Quantity buttons (subs 1–7) ───────────────────────────
    if 1 <= sub <= 7:
        current_qty = pv.get_varbit(VARBIT_NEWOFFER_QUANTITY)

        if sub == 7:
            # Custom quantity input
            prompt = "How many do you wish to " + ("sell?" if is_sell else "buy?")
            def _qty_callback(value, _s=session, _sv=server):
                q = max(1, value)
                if pv.get_varbit(VARBIT_NEWOFFER_TYPE) == 1:
                    q = min(q, _count_sellable(_s, _sv))
                pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, q)
                _flush_varps(_s)
            count_dialog(session, prompt, _qty_callback)
            return

        # Determine amount delta
        if sub == 1:
            delta = -1
        elif sub in (2, 3):
            delta = 1
        elif sub == 4:
            delta = 10
        elif sub == 5:
            delta = 100
        elif sub == 6:
            if is_sell:
                # "All" — set to total sellable count
                delta = _count_sellable(session, server) - current_qty
            else:
                delta = 1000
        else:
            return

        # Apply delta with the same logic as Zenyte:
        # If qty is 1 and pressing a positive button > 1, SET to delta
        # instead of ADD. Except +1 buttons (sub 2/3) always add.
        if delta > 0:
            if delta > 1 and current_qty == 1:
                new_qty = delta
            else:
                new_qty = current_qty + delta
        elif delta < 0:
            new_qty = max(1, current_qty + delta)
        else:
            new_qty = current_qty

        # Cap sell quantity at available items
        if is_sell:
            max_sell = _count_sellable(session, server)
            if new_qty > max_sell:
                new_qty = max_sell
                mes(session, "You haven't got enough of that item.")

        new_qty = max(1, new_qty)
        pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, new_qty)
        _flush_varps(session)
        return

    # ── Price buttons (subs 8–13) ─────────────────────────────
    if 8 <= sub <= 13:
        price = pv.get_varbit(VARBIT_NEWOFFER_PRICE)

        if sub == 8:
            # -1
            price = max(1, price - 1)
        elif sub == 9:
            # +1
            price = price + 1
        elif sub == 10:
            # -5%  (decrease by at least 1, floor at 1)
            decrease = max(1, price // 20)
            price = max(1, price - decrease)
        elif sub == 11:
            # Guide price
            from content.grand_exchange.ge_price_manager import get_guide_price
            price = get_guide_price(obj_id, obj_types)
        elif sub == 12:
            # Custom price input
            def _price_callback(value, _s=session):
                p = max(1, value)
                pv.set_varbit(VARBIT_NEWOFFER_PRICE, p)
                _flush_varps(_s)
            count_dialog(session, "Set a price for each item:", _price_callback)
            return
        elif sub == 13:
            # +5%  (increase by at least 1)
            increase = max(1, price // 20)
            price = price + increase

        # Clamp to valid range
        price = max(1, min(price, 2_147_483_647))
        pv.set_varbit(VARBIT_NEWOFFER_PRICE, price)
        _flush_varps(session)
        return


def _count_sellable(session, server):
    """Count how many of the currently selected item the player can sell.
    Checks both noted and unnoted forms in the backpack."""
    pv = session.varps
    obj_id = pv.varps.get(VARP_TRADINGPOST_SEARCH, 0)
    if obj_id <= 0:
        return 0
    backpack = _get_inv(session)
    total = inv_count(backpack, obj_id)
    obj_types = getattr(server, "obj_types", None)
    noted_id = _get_noted_id(obj_id, obj_types)
    if noted_id > 0 and noted_id != obj_id:
        total += inv_count(backpack, noted_id)
    return total


def _on_abort(session, server, slot, **_):
    """Abort an active offer on the given slot.

    Cancels the offer, refunds remaining items/coins to the collection
    inv, and sends the updated slot status.
    """
    username = session.username.lower()
    key = (username, slot)
    offer = _offer_book.get(key)
    if offer is None or not offer.is_active:
        mes(session, "No active offer in that slot.")
        return

    collection = _get_collection_inv(session, slot)

    if offer.offer_type == TYPE_BUY:
        # Refund unspent coins: (quantity - completed) × price
        refund_coins = offer.remaining * offer.price
        if refund_coins > 0:
            existing = collection[COLLECT_SLOT_COINS]
            old_count = existing[1] if existing else 0
            collection[COLLECT_SLOT_COINS] = (OBJ_COINS, old_count + refund_coins)
        offer = GEOffer(
            owner=offer.owner, slot=offer.slot,
            offer_type=offer.offer_type, obj_id=offer.obj_id,
            quantity=offer.quantity, price=offer.price,
            completed_count=offer.completed_count,
            completed_gold=offer.completed_gold,
            status=offer.cancelled_status(),
            created_at=offer.created_at,
        )
    else:
        # Return unsold items
        unsold = offer.remaining
        if unsold > 0:
            existing = collection[COLLECT_SLOT_ITEMS]
            old_count = existing[1] if existing else 0
            collection[COLLECT_SLOT_ITEMS] = (offer.obj_id, old_count + unsold)
        offer = GEOffer(
            owner=offer.owner, slot=offer.slot,
            offer_type=offer.offer_type, obj_id=offer.obj_id,
            quantity=offer.quantity, price=offer.price,
            completed_count=offer.completed_count,
            completed_gold=offer.completed_gold,
            status=offer.cancelled_status(),
            created_at=offer.created_at,
        )

    _offer_book[key] = offer
    _send_offer(session, offer)
    inv_send(session, collection, force_full=True)

    _save_collection_state(session)
    _save_ge_data()

    type_str = "Buy" if offer.offer_type == TYPE_BUY else "Sell"
    logger.info(f"[{session.username}] GE ABORT {type_str}: slot={offer.slot} "
                f"obj={offer.obj_id} filled={offer.completed_count}/{offer.quantity}")


def _save_collection_state(session):
    """Snapshot this player's collection inv contents into the global
    _collection_data dict so _save_ge_data() persists it."""
    username = session.username.lower()
    coll = {}
    for slot in range(GE_SLOTS):
        inv = _get_collection_inv(session, slot)
        slot_data = []
        for i in range(inv.size):
            entry = inv[i]
            slot_data.append(list(entry) if entry else None)
        if any(e is not None for e in slot_data):
            coll[str(slot)] = slot_data
    if coll:
        _collection_data[username] = coll
    elif username in _collection_data:
        del _collection_data[username]


# ── offer book (global, cross-session) ────────────────────────────

_offer_book = {}   # (username_lower, slot) -> GEOffer
# collection state stored per-player as inv objects on the session,
# populated from JSON at login.

# Per-player collection data loaded from JSON at login, keyed by
# username_lower. Each entry is a dict of slot -> [(obj, count), ...].
_collection_data = {}

# Trade history, keyed by username_lower. Each entry is a list of dicts.
# Max 20 entries per player (matches Zenyte). Newest at end.
_history_data = {}
MAX_HISTORY = 20


def _load_ge_data():
    """Load the global GE state from JSON at server boot."""
    global _offer_book, _collection_data, _history_data
    if not os.path.exists(GE_DATA_FILE):
        logger.info("ge: no save file, starting fresh")
        return

    try:
        with open(GE_DATA_FILE, "r") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"ge: failed to load {GE_DATA_FILE}: {e}")
        return

    # Restore offers
    for raw in data.get("offers", []):
        offer = GEOffer(
            owner=raw["owner"],
            slot=raw["slot"],
            offer_type=raw["offer_type"],
            obj_id=raw["obj_id"],
            quantity=raw["quantity"],
            price=raw["price"],
            completed_count=raw.get("completed_count", 0),
            completed_gold=raw.get("completed_gold", 0),
            status=raw.get("status", STATUS_EMPTY),
            created_at=raw.get("created_at", 0.0),
        )
        _offer_book[(offer.owner, offer.slot)] = offer

    # Restore collection data
    _collection_data = data.get("collections", {})
    _history_data = data.get("history", {})

    logger.info(f"ge: loaded {len(_offer_book)} offers, "
                f"{len(_collection_data)} players with collections")


def _save_ge_data():
    """Save the global GE state to JSON."""
    os.makedirs(GE_DATA_DIR, exist_ok=True)

    offers = []
    for offer in _offer_book.values():
        offers.append({
            "owner": offer.owner,
            "slot": offer.slot,
            "offer_type": offer.offer_type,
            "obj_id": offer.obj_id,
            "quantity": offer.quantity,
            "price": offer.price,
            "completed_count": offer.completed_count,
            "completed_gold": offer.completed_gold,
            "status": offer.status,
            "created_at": offer.created_at,
        })

    data = {
        "offers": offers,
        "collections": _collection_data,
        "history": _history_data,
    }

    try:
        with open(GE_DATA_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except OSError as e:
        logger.error(f"ge: failed to save {GE_DATA_FILE}: {e}")


# ── login hook: restore player's GE state ─────────────────────────

def _on_player_login(session=None, send=None, **_):
    """Restore GE state and send stockmarket slots at login.

    send_login_packets() builds its output into a local bytearray
    and passes its local _send(prot, payload, ctx) as the `send`
    kwarg.  Using output._send() here would bypass that buffer and
    desync the client.  All packet writes go through `send`.

    Collection inv sends are deferred to _on_exchange / _on_collect_box
    — they're only needed when the interface is visible.
    """
    username = session.username.lower()

    # Restore collection inv contents from saved data (in-memory only)
    coll = _collection_data.get(username, {})
    for slot in range(GE_SLOTS):
        inv = _get_collection_inv(session, slot)
        saved = coll.get(str(slot))
        if saved:
            for i, entry in enumerate(saved):
                if i < inv.size and entry is not None:
                    inv[i] = tuple(entry)

    # Send stockmarket slots through the login buffer.
    # The client's engine builtins (stockmarket_isofferempty etc.)
    # need this data for offer status display and notifications.
    if send is not None:
        for slot in range(GE_SLOTS):
            key = (username, slot)
            offer = _offer_book.get(key)
            if offer:
                payload = _build_stockmarket_slot_v1(
                    offer.slot, offer.status, offer.obj_id, offer.price,
                    offer.quantity, offer.completed_count, offer.completed_gold)
                send(ServerProt.UPDATE_STOCKMARKET_SLOT_V1, payload,
                     f"UPDATE_STOCKMARKET_SLOT_V1(slot={slot})")


# ── interface open handlers ───────────────────────────────────────

def _on_exchange(session, server, **_):
    """Op3 Exchange on a GE clerk — open the GE interface."""
    username = session.username.lower()

    # Reset GE setup state BEFORE opening — matches Zenyte's
    # reset() + resetGEVars() + sendBit(SLOT, 0). Without this,
    # varp 1151 = 0 → "Dwarf remains" and ge_newoffer_type may be stale.
    _reset_ge_state(session)

    # transparency -2, NOT -1. See bank.py docstring and the masterplan
    # §10 pitfall #10: CS2 [proc,toplevel_resize] branches on -2 to size
    # the modal correctly in resizable mode.
    if_open_main_side_pair(session, IFACE_GE_OFFERS, IFACE_GE_SIDE,
                           colour=-1, transparency=-2)

    # Send all 8 stockmarket slots so the client's engine builtins
    # (stockmarket_isofferempty, stockmarket_getofferitem etc.) have data.
    for slot in range(GE_SLOTS):
        key = (username, slot)
        offer = _offer_book.get(key)
        if offer:
            _send_offer(session, offer)
        else:
            _send_stockmarket_slot(session, slot)

    # Send all 8 collection invs — the collect drawslot CS2 reads these
    # via inv_getobj on the mapped inv (enum_150).
    _send_all_collection_invs(session)

    # Send the backpack — the side panel (467) reads inv 93 for the
    # sell-item grid.
    inv_send(session, _get_inv(session))

    # Stash server ref so RESUME_P_OBJDIALOG can look up guide prices
    session._ge_server_ref = server

    # ── IF_SETEVENTS — match Zenyte GrandExchange.java lines 400-410 ──
    #
    # Per index slot (465:7–14), two grants:
    #   sub 2: transparent click overlay (view/abort existing) → Op1+Op2
    #   subs 3-4: Buy button (sub 3) + Sell button (sub 4) → Op1 only
    for child in range(7, 15):
        if_set_events(session, (IFACE_GE_OFFERS, child),
                      2, 2, IfEvent.Op1 | IfEvent.Op2)
        if_set_events(session, (IFACE_GE_OFFERS, child),
                      3, 4, IfEvent.Op1)

    # 465:23 — details_status: abort (sub 0), modify (sub 1),
    # collect item (sub 2), collect coins (sub 3).
    # Script819 cc_creates all four as children of details_status.
    if_set_events(session, (IFACE_GE_OFFERS, 23),
                  0, 3, IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op10)

    # 465:6 — collect-all row
    if_set_events(session, (IFACE_GE_OFFERS, 6),
                  0, 0, IfEvent.Op1 | IfEvent.Op2)

    # 465:24 — details_collect: collection item icons (subs 2-3).
    # Script818 sets Op1/Op2 (collect to inv), Op3 (bank), Op10 (examine).
    if_set_events(session, (IFACE_GE_OFFERS, 24),
                  0, 13, IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op10)

    # 465:26 — setup panel: qty/price buttons are cc_created children
    # of the setup component (CS2 ge_offers_setup_init creates them on
    # $component0 = $setup = 465:26). Needs a wide sub range because
    # the CS2 creates 30+ children dynamically.
    if_set_events(session, (IFACE_GE_OFFERS, 26),
                  0, 60, IfEvent.Op1 | IfEvent.Op2)

    # 467:0 — side panel inventory (sell-from-backpack clicks)
    if_set_events(session, (IFACE_GE_SIDE, 0),
                  0, 27, IfEvent.Op1 | IfEvent.Op10)

    logger.info(f"[{session.username}] Grand Exchange opened")


def _on_history(session, **_):
    """Op4 History on a GE clerk — open the history interface.

    Sends CS2 1644 (init), 1645 per entry (addline), 1646 (finish).
    Matches Zenyte GrandExchangeHistoryInterface.open().

    CS2 1645 args: (index, obj_id, type, quantity, price)
      type: 0 = bought, 1 = sold
    """
    if_open_main_modal(session, IFACE_GE_HISTORY)

    username = session.username.lower()
    history = _history_data.get(username, [])

    # CS2 1644 — init (clears the list)
    run_client_script(session, refs.client_scripts.ge_history_init)

    # CS2 1645 — add each entry (newest first, matching Zenyte's
    # descendingIterator)
    for i, entry in enumerate(reversed(history)):
        run_client_script(session, refs.client_scripts.ge_history_addline,
                          i,
                          entry["obj_id"],
                          entry.get("type", 0),  # 0=bought, 1=sold
                          entry.get("quantity", 0),
                          entry.get("price", 0))

    # CS2 1646 — finish (builds scrollbar)
    run_client_script(session, refs.client_scripts.ge_history_finish)

    # Grant events on the history list for re-offer clicks
    if history:
        if_set_events(session, (IFACE_GE_HISTORY, 3),
                      0, len(history) * 6,
                      IfEvent.Op1 | IfEvent.Op10)

    # Grant events on the "Exchange" button (383:2) — returns to GE offers
    if_set_events(session, (IFACE_GE_HISTORY, 2),
                  0, 0, IfEvent.Op1)

    logger.info(f"[{session.username}] GE history opened ({len(history)} entries)")


def _on_collect_box(session, server, **_):
    """Open the collection box (402) — standalone modal.

    Triggered from bank NPC "Collect" op. Sends all 8 collection invs
    so the CS2 onload (ge_collect_init) can draw each slot.
    """
    _flush_varps(session)
    if_open_main_modal(session, IFACE_GE_COLLECT)

    # Send all 8 stockmarket slots — the collect drawslot CS2 calls
    # stockmarket_isofferempty / stockmarket_getofferitem to decide
    # what to show.
    username = session.username.lower()
    for slot in range(GE_SLOTS):
        key = (username, slot)
        offer = _offer_book.get(key)
        if offer:
            _send_offer(session, offer)
        else:
            _send_stockmarket_slot(session, slot)

    _send_all_collection_invs(session)

    # Grant IF_SETEVENTS on collection box slots (402:5–12 → slots 0–7)
    # Sub range 0-4 with Op1+Op2+Op3+Op10 (matches Zenyte)
    for i in range(8):
        if_set_events(session, (IFACE_GE_COLLECT, 5 + i),
                      0, 4, IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op10)

    # Grant on collect-all buttons (402:3 and 402:4)
    if_set_events(session, (IFACE_GE_COLLECT, 3),
                  0, 0, IfEvent.Op1)
    if_set_events(session, (IFACE_GE_COLLECT, 4),
                  0, 0, IfEvent.Op1)

    logger.info(f"[{session.username}] GE collection box opened")


def _on_collect_box_slot(session, slot, sub=-1, op=1, **_):
    """402:5–12 — Click on a collection box slot.

    Matches Zenyte GrandExchangeCollectionBox: slotId - 3 → collect index.
    Sub 3 = items (collect index 0), sub 4 = coins (collect index 1).
    """
    collect_idx = sub - 3
    if collect_idx < 0 or collect_idx >= COLLECTION_INV_SIZE:
        return

    username = session.username.lower()
    key = (username, slot)
    offer = _offer_book.get(key)
    if offer is None:
        return

    collection = _get_collection_inv(session, slot)
    entry = collection[collect_idx]
    if entry is None:
        return
    obj_id, count = entry
    if count <= 0:
        return

    to_bank = (op == 3)
    if to_bank:
        target = get_inv(session, INV_BANK)
        full_msg = "Not enough space in your bank."
    else:
        target = _get_inv(session)
        full_msg = "Not enough space in your inventory."

    # Noted/unnoted swap (same as _on_collect_slot)
    add_id = obj_id
    if not to_bank and op in (1, 2):
        effective = (2 if op == 1 else 1) if count > 1 else op
        if effective == 2:
            obj_types = getattr(_server_ref, 'obj_types', None)
            noted = _get_noted_id(obj_id, obj_types)
            if noted > 0:
                add_id = noted

    added = inv_add(target, _server_ref, add_id, count)
    if added <= 0:
        mes(session, full_msg)
        return

    if added >= count:
        collection[collect_idx] = None
    else:
        collection[collect_idx] = (obj_id, count - added)
        mes(session, full_msg)

    inv_send(session, collection, force_full=True)
    if not to_bank:
        inv_send(session, target)

    if _collection_empty(collection) and _offer_finished(offer):
        _clear_finished_offer(session, username, slot, offer)

    _save_collection_state(session)
    _save_ge_data()


def _on_collect_box_all(session, to_bank=False, **_):
    """402:3 / 402:4 — Collect all from collection box.

    402:3 = collect to inventory, 402:4 = collect to bank.
    """
    _on_collect_all(session, op=2 if to_bank else 1)


# ── plugin registration ──────────────────────────────────────────

class GrandExchangePlugin(PluginScript):
    def startup(self, bus, server):
        # Load global GE state from JSON
        _load_ge_data()

        # Rolling price tracker
        from content.grand_exchange.ge_price_manager import load_prices
        load_prices()

        # Seed system sell offers for runes/arrows/bolts/tools
        from content.grand_exchange.ge_initial_stock import seed_initial_stock
        obj_types = getattr(server, "obj_types", None)
        seed_initial_stock(_offer_book, obj_types)
        _save_ge_data()

        # Stash reference to the global players dict for cross-player
        # matching engine notifications
        global _sessions_ref, _server_ref
        _sessions_ref = getattr(server, '_players', None)
        _server_ref = server
        if _sessions_ref is None:
            # Fallback: check if it's passed differently
            logger.warning("ge: could not find server._players for "
                           "cross-player notifications")

        # Register Exchange (op3) and History (op4) on all 4 GE clerks
        for npc_id in GE_CLERKS:
            on_op_npc(bus, OP_EXCHANGE, npc_id,
                      lambda session, _s=server, **kw:
                          _on_exchange(session, _s, **kw))
            on_op_npc(bus, OP_HISTORY, npc_id,
                      lambda session, **kw:
                          _on_history(session, **kw))

        # GE booth loc (10061 exchange_bank_wall_exchange):
        #   op1 = Exchange  → open GE
        #   op3 = Collect   → open collection box
        # The clerks stand BEHIND the booth counter — the player
        # clicks the booth, not the NPC.
        on_op_loc(bus, 1, LOC_GE_BOOTH,
                  lambda session, _s=server, **kw:
                      _on_exchange(session, _s, **kw))
        on_op_loc(bus, 3, LOC_GE_BOOTH,
                  lambda session, _s=server, **kw:
                      _on_collect_box(session, _s, **kw))

        # Index slot clicks (465:7–14 → slots 0–7)
        for child in range(7, 15):
            _slot = child - 7
            on_if_button_id(bus, IFACE_GE_OFFERS, child,
                            lambda session, _sl=_slot, **kw:
                                _on_index_slot_click(session, _sl, **kw))

        # Confirm button (465:30, events=2 baked, op1="Confirm")
        on_if_button_id(bus, CMP_CONFIRM[0], CMP_CONFIRM[1],
                        lambda session, _s=server, **kw:
                            _on_confirm(session, _s, **kw))

        # Side panel inventory clicks (467:0) — sell item from backpack
        on_if_button_id(bus, IFACE_GE_SIDE, 0,
                        lambda session, _s=server, **kw:
                            _on_side_panel_click(session, _s, **kw))

        # Collect-all (465:6) — op1 = to inventory, op2 = to bank
        on_if_button_id(bus, IFACE_GE_OFFERS, 6,
                        lambda session, _s=server, **kw:
                            _on_collect_all(session, **kw))

        # Per-slot collect (465:23) — within viewed offer
        on_if_button_id(bus, IFACE_GE_OFFERS, 23,
                        lambda session, _s=server, **kw:
                            _on_collect_slot(session, **kw))

        # Back button (465:4) — return to index view
        on_if_button_id(bus, IFACE_GE_OFFERS, 4,
                        lambda session, **kw:
                            _on_back_button(session, **kw))

        # 465:24 — details_collect: collection item icons (subs 2-3).
        # Script816 creates item icons at subs 2-3, same sub mapping
        # as 465:23 (sub - 2 = collect index).
        on_if_button_id(bus, IFACE_GE_OFFERS, 24,
                        lambda session, **kw:
                            _on_collect_slot(session, **kw))

        # 465:26 — setup panel: qty/price buttons are cc_created children
        # of the setup component (CS2 ge_offers_setup_init creates them on
        # $component0 = $setup = 465:26).
        on_if_button_id(bus, IFACE_GE_OFFERS, 26,
                        lambda session, _s=server, **kw:
                            _on_setup_button(session, _s, **kw))

        # Collection box slots (402:5–12 → GE slots 0–7)
        for child in range(5, 13):
            _box_slot = child - 5
            on_if_button_id(bus, IFACE_GE_COLLECT, child,
                            lambda session, _sl=_box_slot, **kw:
                                _on_collect_box_slot(session, _sl, **kw))

        # Collection box collect-all buttons
        on_if_button_id(bus, IFACE_GE_COLLECT, 3,
                        lambda session, **kw:
                            _on_collect_box_all(session, to_bank=False, **kw))
        on_if_button_id(bus, IFACE_GE_COLLECT, 4,
                        lambda session, **kw:
                            _on_collect_box_all(session, to_bank=True, **kw))

        # History button (465:3) — open history from within GE
        on_if_button_id(bus, IFACE_GE_OFFERS, 3,
                        lambda session, **kw:
                            _on_history(session, **kw))

        # Exchange button (383:2) — return from history to GE offers
        on_if_button_id(bus, IFACE_GE_HISTORY, 2,
                        lambda session, _s=server, **kw:
                            _on_exchange(session, _s, **kw))

        # RESUME_P_OBJDIALOG — item search result from GE search bar
        reg = server.packet_registry
        reg.register(ClientProt.RESUME_P_OBJDIALOG[0],
                     _handle_resume_obj_dialog)

        # Login hook: send GE state to returning players
        on_player_login(bus, _on_player_login)

        # ::ge_abort <slot> command for testing abort (GE-2)
        from api.script.script_dsl import on_command
        def _cmd_abort(session, args=None, _s=server, **_kw):
            if not args:
                mes(session, "Usage: ::ge_abort <slot 0-7>")
                return
            try:
                slot = int(args.strip())
            except ValueError:
                mes(session, "Usage: ::ge_abort <slot 0-7>")
                return
            if slot < 0 or slot >= GE_SLOTS:
                mes(session, "Slot must be 0-7.")
                return
            _on_abort(session, _s, slot)

        try:
            on_command(bus, "ge_abort", _cmd_abort)
        except Exception:
            pass  # on_command may not be wired yet

        logger.info(
            f"Grand Exchange: op{OP_EXCHANGE} Exchange + "
            f"op{OP_HISTORY} History on npcs {GE_CLERKS}; "
            f"{len(_offer_book)} offers loaded; "
            f"login hook registered"
        )
