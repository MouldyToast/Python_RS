"""Synchronous Grand Exchange offer matching.

The existing price/time ordering and fill sequence are retained.
Content supplies collection and notification callbacks, keeping interface
updates and the collection repository outside the matching service.
Reference: the existing Python_RS Zenyte-style GrandExchangeOfferExecutor port.
"""

import logging

from api.grand_exchange.ge_offer import (
    COLLECT_SLOT_COINS, COLLECT_SLOT_ITEMS, OBJ_COINS, TYPE_BUY, TYPE_SELL,
)

logger = logging.getLogger("rsprox.content.ge")


def match_offer(new_offer, offer_book, *, deposit_to_collection, notify_owner):
    """Try to match a newly-created offer against existing counter-offers.

    Buy offers match against sells at ≤ buy price.
    Sell offers match against buys at ≥ sell price.
    Exchange price = the existing (resting) offer's price.
    Surplus coins refunded to buyer immediately. Returns True if any fill
    occurred, so the caller can refresh the initiating player's interface.
    """
    matches = _find_matching_offers(new_offer, offer_book)
    if not matches:
        return False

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
            deposit_to_collection(counter.owner, counter.slot,
                                   COLLECT_SLOT_COINS, OBJ_COINS,
                                   exchange_gold)
        else:
            # Buyer gets items
            deposit_to_collection(counter.owner, counter.slot,
                                   COLLECT_SLOT_ITEMS, new_offer.obj_id,
                                   fill_qty)
            # Buyer gets surplus refund if their price > exchange price
            surplus = fill_qty * (counter.price - exchange_price)
            if surplus > 0:
                deposit_to_collection(counter.owner, counter.slot,
                                       COLLECT_SLOT_COINS, OBJ_COINS,
                                       surplus)

        # Update counter status
        if counter.completed_count >= counter.quantity:
            counter.status = counter.complete_status()

        # Notify the counter-offer owner if online
        notify_owner(counter)

        # ── Update the new offer (aggressor side) ─────────────
        new_offer.completed_count += fill_qty
        new_offer.completed_gold += exchange_gold

        if is_buy:
            # Buyer gets items
            deposit_to_collection(new_offer.owner, new_offer.slot,
                                   COLLECT_SLOT_ITEMS, new_offer.obj_id,
                                   fill_qty)
            # Buyer gets surplus refund
            surplus = fill_qty * (new_offer.price - exchange_price)
            if surplus > 0:
                deposit_to_collection(new_offer.owner, new_offer.slot,
                                       COLLECT_SLOT_COINS, OBJ_COINS,
                                       surplus)
        else:
            # Seller gets coins
            deposit_to_collection(new_offer.owner, new_offer.slot,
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
        from api.grand_exchange.ge_price_manager import post_trade
        post_trade(new_offer.obj_id, fill_qty, exchange_price)

    # Update new offer status
    if new_offer.completed_count >= new_offer.quantity:
        new_offer.status = new_offer.complete_status()

    return any_filled


def _find_matching_offers(offer, offer_book):
    """Find all counter-offers that can fill this offer.

    Filters: same item, opposite type, price compatible, active, not
    own offers. Matches Zenyte GrandExchangeOfferExecutor.getMatchingOffers().
    """
    matches = []
    is_buy = offer.offer_type == TYPE_BUY

    for (owner, slot), o in offer_book.items():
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
