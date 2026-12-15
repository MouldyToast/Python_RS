"""Shared offer model, wire status values and inventory layout."""

from dataclasses import dataclass, field
import time

# ── status byte values ────────────────────────────────────────────
# From RuneLite RSGrandExchangeOfferMixin — the real bit flag layout:
#   Bit 3 (8): IS_SELLING     type()   = (state & 8) >> 3
#   Bit 2 (4): COMPLETED      stockmarket_isofferfinished checks this
#   Bit 1 (2): LIVE           active offers
#   Bit 0 (1): LOCAL          just-made / just-cancelled / completed
# Cancelled and complete send the same wire byte (COMPLETED + LOCAL);
# the client distinguishes them by completedCount < totalQuantity.
STATUS_EMPTY          = 0
STATUS_BUY_ACTIVE     = 2    # LIVE
STATUS_BUY_COMPLETE   = 5    # COMPLETED + LOCAL
STATUS_BUY_CANCELLED  = 5    # COMPLETED + LOCAL (same as complete)
STATUS_SELL_ACTIVE    = 10   # IS_SELLING + LIVE
STATUS_SELL_COMPLETE  = 13   # IS_SELLING + COMPLETED + LOCAL
STATUS_SELL_CANCELLED = 13   # IS_SELLING + COMPLETED + LOCAL (same as complete)

TYPE_BUY  = 0
TYPE_SELL = 1

OBJ_COINS = 995

# Collection inv slot indices
COLLECT_SLOT_ITEMS = 0   # bought items / unsold items
COLLECT_SLOT_COINS = 1   # gold received / gold refunded


# ── collection inventories — enum_150 mapping ─────────────────────
# CRITICAL — slots 0–5 use legacy tradingpost_sell_* names, NOT
# ge_collect_*. Only slots 6–7 use ge_collect_*. enum_150 is the
# sole authority.
#
# Revision 243 defines three slots per container. The collection UI
# addresses two payout slots:
#   slot 0 = items (bought items for buy, unsold items for cancelled sell)
#   slot 1 = coins (gold received for sell, gold refunded for cancelled buy)
COLLECTION_INVS = {
    0: 518,   # tradingpost_sell_0
    1: 519,   # tradingpost_sell_1
    2: 520,   # tradingpost_sell_2
    3: 521,   # tradingpost_sell_3
    4: 522,   # tradingpost_sell_4
    5: 523,   # tradingpost_sell_5
    6: 539,   # ge_collect_6
    7: 540,   # ge_collect_7
}
COLLECTION_PAYOUT_SLOTS = 2

# ── offer inventories (server-side only, NOT transmitted) ─────────
OFFER_INVS = {
    0: 526,   # ge_offer_0
    1: 527,   # ge_offer_1
    2: 528,   # ge_offer_2
    3: 529,   # ge_offer_3
    4: 530,   # ge_offer_4
    5: 531,   # ge_offer_5
    6: 537,   # ge_offer_6
    7: 538,   # ge_offer_7
}

# ── constants ─────────────────────────────────────────────────────
GE_SLOTS  = 8

# ── offer dataclass ───────────────────────────────────────────────
@dataclass
class GEOffer:
    """A single GE offer. Stored globally, keyed by (owner, slot)."""
    owner: str              # username (lowercase)
    slot: int               # 0–7
    offer_type: int         # TYPE_BUY (0) or TYPE_SELL (1)
    obj_id: int             # item ID
    quantity: int           # total to buy/sell
    price: int              # price per item
    completed_count: int = 0
    completed_gold: int = 0
    status: int = STATUS_BUY_ACTIVE
    created_at: float = field(default_factory=time.time)

    def active_status(self):
        """The wire status byte for an active offer of this type."""
        return STATUS_SELL_ACTIVE if self.offer_type == TYPE_SELL else STATUS_BUY_ACTIVE

    def complete_status(self):
        return STATUS_SELL_COMPLETE if self.offer_type == TYPE_SELL else STATUS_BUY_COMPLETE

    def cancelled_status(self):
        return STATUS_SELL_CANCELLED if self.offer_type == TYPE_SELL else STATUS_BUY_CANCELLED

    @property
    def remaining(self):
        return self.quantity - self.completed_count

    @property
    def is_finished(self):
        return self.completed_count >= self.quantity

    @property
    def is_active(self):
        return self.status in (STATUS_BUY_ACTIVE, STATUS_SELL_ACTIVE)
