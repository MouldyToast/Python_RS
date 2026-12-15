"""Grand Exchange escrow, offer cancellation and collection transactions.

No interface writes, matching, or JSON saves occur here. The content plugin
keeps their existing ordering around these synchronous inventory operations.
"""

import time

from api.grand_exchange import ge_repository as repository
from api.grand_exchange.ge_offer import (
    GEOffer, STATUS_BUY_ACTIVE, STATUS_SELL_ACTIVE, TYPE_BUY, TYPE_SELL,
    COLLECT_SLOT_ITEMS, COLLECT_SLOT_COINS, OBJ_COINS,
)
from engine.game.inv import _get_inv, inv_add, inv_count, inv_has, inv_remove


def get_noted_id(unnoted_id, obj_types):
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


def count_sellable(backpack, obj_id, server):
    """Count noted and unnoted forms of the selected item."""
    total = inv_count(backpack, obj_id)
    obj_types = getattr(server, "obj_types", None)
    noted_id = get_noted_id(obj_id, obj_types)
    if noted_id > 0 and noted_id != obj_id:
        total += inv_count(backpack, noted_id)
    return total


def create_offer(session, server, slot, offer_type, obj_id, quantity, price):
    """Reserve inputs and insert an offer; return (offer, backpack, error).

    The caller has resolved and checked the zero-based GE slot. Matching,
    interface output and persistence remain subsequent caller-owned steps.
    """
    # ── validation ────────────────────────────────────────────────
    if obj_id <= 0:
        return None, None, "You haven't selected an item."
    if quantity <= 0:
        return None, None, "You must choose a quantity."
    if price <= 0:
        return None, None, "You must set a price."

    username = session.username.lower()
    key = (username, slot)
    if key in repository.offer_book:
        return None, None, "That slot already has an offer."

    # Check item is tradeable on the GE
    obj_types = getattr(server, "obj_types", None)
    if obj_types and obj_id in obj_types:
        if not obj_types[obj_id].stockmarket:
            return None, None, "This item can't be traded on the Grand Exchange."

    backpack = _get_inv(session)

    if offer_type == TYPE_BUY:
        # Buy: deduct coins
        total_cost = quantity * price
        if total_cost <= 0 or total_cost > 2_147_483_647:
            return None, None, "Total cost exceeds the maximum."
        if not inv_has(backpack, OBJ_COINS, total_cost):
            return None, None, "You don't have enough coins."
        inv_remove(backpack, OBJ_COINS, total_cost)
        status = STATUS_BUY_ACTIVE
    elif offer_type == TYPE_SELL:
        # Sell: deduct items (handle noted + unnoted forms)
        # Count both forms in the backpack
        total_available = inv_count(backpack, obj_id)
        noted_id = get_noted_id(obj_id, obj_types)
        if noted_id > 0 and noted_id != obj_id:
            total_available += inv_count(backpack, noted_id)

        if total_available < quantity:
            return None, None, "You don't have enough of that item."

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
        return None, None, "Invalid offer type."

    # ── create offer ──────────────────────────────────────────────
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
    repository.offer_book[key] = offer
    return offer, backpack, None


def cancel_offer(session, slot):
    """Refund the remaining escrow and replace the active offer.

    Return (offer, collection), or (None, None) if the slot isn't active.
    The caller sends the update before snapshotting and saving collections.
    """
    username = session.username.lower()
    key = (username, slot)
    offer = repository.offer_book.get(key)
    if offer is None or not offer.is_active:
        return None, None

    collection = repository.get_collection_inv(session, slot)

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

    repository.offer_book[key] = offer
    return offer, collection


def collection_empty(collection):
    """True if no slot of the collection inv contains a positive count."""
    for i in range(collection.size):
        entry = collection[i]
        if entry is not None and entry[1] > 0:
            return False
    return True


def offer_finished(offer):
    """True if the offer is completed, cancelled, or aborted."""
    return offer.status not in (STATUS_BUY_ACTIVE, STATUS_SELL_ACTIVE)


def collect_payout(collection, collect_idx, target, server, entry, *, as_note=False):
    """Transfer an already-selected positive payout into a destination inventory.

    Return the amount added. On partial pickup, keep the original item ID
    in the collection; the UI decides how to report insufficient space.
    """
    obj_id, count = entry
    add_id = obj_id
    if as_note:
        obj_types = getattr(server, 'obj_types', None)
        noted = get_noted_id(obj_id, obj_types)
        if noted > 0:
            add_id = noted

    added = inv_add(target, server, add_id, count)
    if added > 0:
        if added >= count:
            collection[collect_idx] = None
        else:
            collection[collect_idx] = (obj_id, count - added)
    return added
