"""
content/grand_exchange/ge_defs.py — Grand Exchange constants.

PURE DATA. No logic, no engine imports. Same contract as crafting_defs.py /
herblore_defs.py / firemaking_defs.py: every line is reviewable against the
cache without reading any code.

SOURCES  (all rev-239 osrs-dumps, machine-verified)
    symbols/npc.sym ............ GE clerk IDs 2148–2151
    symbols/interface.sym ...... 465 ge_offers, 467 ge_offers_side,
                                 402 ge_collect, 383 ge_history
    symbols/component.sym ...... all children enumerated below
    symbols/varp.sym ........... tradingpost_search (1151),
                                 ge_last_searched (2674),
                                 armourhitsound (375), bankpin_2 (563),
                                 traderemoved_other (1043)
    config/dump.varbit ......... 4396 ge_newoffer_quantity,
                                 4397 ge_newoffer_type,
                                 4398 ge_newoffer_price,
                                 4439 ge_selectedslot,
                                 4284 ge_price_custom
    symbols/inv.sym ............ 518–523 tradingpost_sell_0..5,
                                 526–531 ge_offer_0..5,
                                 537–538 ge_offer_6..7,
                                 539–540 ge_collect_6..7
    config/dump.enum ........... enum_150 (slot→collection inv),
                                 enum_245 (slot→component),
                                 enum_1011 (slot→collect component)
    config/dump.npc ............ ge_clerk_1: op1=Talk-to, op3=Exchange,
                                 op4=History, op5=Sets

WIRE FORMAT  (rsprot osrs-239 UpdateStockMarketSlotEncoder)
    UPDATE_STOCKMARKET_SLOT — opcode 56, size 20, @Consistent:
    p1(slot) p1(status) p2(obj) p4(price) p4(count)
    p4(completedCount) p4(completedGold)
"""

from dataclasses import dataclass, field
import time

from api.config import refs

# ── NPCs (npc.sym) ────────────────────────────────────────────────
NPC_GE_CLERK_1 = 2148   # ge_clerk_1
NPC_GE_CLERK_2 = 2149   # ge_clerk_2
NPC_GE_CLERK_3 = 2150   # ge_clerk_3
NPC_GE_CLERK_4 = 2151   # ge_clerk_4
GE_CLERKS = (2148, 2149, 2150, 2151)

OP_TALK_TO  = 1
OP_EXCHANGE = 3   # opens 465+467
OP_HISTORY  = 4   # opens 383
OP_SETS     = 5   # item set exchange (deferred)

# ── locs (loc.sym) ────────────────────────────────────────────────
LOC_GE_BOOTH = 10061   # exchange_bank_wall_exchange
                       # op1=Exchange, op3=Collect

# ── interfaces (interface.sym) ────────────────────────────────────
IFACE_GE_OFFERS  = refs.interfaces.ge_offers   # ge_offers        (main modal)
IFACE_GE_SIDE    = refs.interfaces.ge_offers_side   # ge_offers_side   (side panel — inventory)
IFACE_GE_COLLECT = refs.interfaces.ge_collect   # ge_collect       (collection box)
IFACE_GE_HISTORY = refs.interfaces.ge_history   # ge_history       (trade history)
IFACE_GE_VIEW    = refs.interfaces.ge_viewonly   # ge_viewonly      (read-only, deferred)

# ── components — 465 ge_offers (component.sym) ────────────────────
#    465:0  universe       — root layer, carries onload (cs2 803)
#    465:2  frame          — steelborder container
#    465:3  history        — "History" button, events=2 baked
#    465:4  back           — "Back" button, events=2 baked
#    465:5  index          — 8-slot grid container
#    465:6  collectall     — collect-all button row
#    465:7  index_0 .. 465:14 index_7 — per-slot containers (cc_created)
#    465:15 details        — offer details panel
#    465:24 details_collect
#    465:25 details_modify
#    465:26 setup          — offer setup panel
#    465:27 setup_desc     — item description text
#    465:28 setup_marketprice — guide price text
#    465:29 setup_fee      — fee/total text, events=2
#    465:30 setup_confirm  — "Confirm" button, events=2 baked, op1="Confirm"
#    465:33 tooltip        — tooltip layer
CMP_HISTORY     = refs.components.ge_offers_history    # events=2
CMP_BACK        = refs.components.ge_offers_back    # events=2
CMP_CONFIRM     = refs.components.ge_offers_setup_confirm   # events=2, op1="Confirm"
CMP_SETUP_FEE   = refs.components.ge_offers_setup_fee   # events=2

# ── components — 467 ge_offers_side (component.sym) ───────────────
#    467:0  items — inventory grid, carries onload (cs2 781)
#    467:1  glow  — yellow border glow layer
CMP_SIDE_ITEMS = refs.components.ge_offers_side_items

# ── components — 402 ge_collect (component.sym) ───────────────────
#    402:0  universe       — onload (cs2 788), references enum_1011
#    402:2  frame          — onload: steelborder("Collection Box")
#    402:3  collect_inv    — "Collect to inventory", events=2
#    402:4  collect_bank   — "Collect to bank", events=2
#    402:5–12 collect_0..7 — per-slot layers (cc_created children)
CMP_COLLECT_INV  = refs.components.ge_collect_collect_inv   # events=2
CMP_COLLECT_BANK = refs.components.ge_collect_collect_bank   # events=2

# ── varps (varp.sym) ─────────────────────────────────────────────
VARP_TRADINGPOST_SEARCH = refs.varps.tradingpost_search   # obj — currently selected item
VARP_GE_LAST_SEARCHED   = refs.varps.ge_last_searched   # obj — last item searched

# ── varbits (varbit.sym + dump.varbit) ────────────────────────────
# CRITICAL — bankpin_2 (varp 563) carries BOTH newoffer_quantity AND
# newoffer_type. armourhitsound (varp 375) carries ge_selectedslot
# AND ge_transmit_taxrate. ALL access MUST be via set_varbit, NEVER
# set_varp — a raw set_varp would wipe the adjacent field.
VARBIT_NEWOFFER_QUANTITY = refs.varbits.ge_newoffer_quantity   # bankpin_2 (563), bits 0–30
VARBIT_NEWOFFER_TYPE     = refs.varbits.ge_newoffer_type   # bankpin_2 (563), bit 31  (0=buy, 1=sell)
VARBIT_NEWOFFER_PRICE    = 4398   # traderemoved_other (1043), bits 0–30
VARBIT_SELECTED_SLOT     = refs.varbits.ge_selectedslot   # armourhitsound (375), bits 4–7  (1-indexed!)
VARBIT_PRICE_CUSTOM      = refs.varbits.ge_price_custom   # bank_extratab, bits 13–19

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

# ── constants ─────────────────────────────────────────────────────
OBJ_COINS = 995
GE_SLOTS  = 8

# ── sounds (from probe log) ──────────────────────────────────────
SOUND_GE_OFFER_PLACED = 3925   # delay=5 in probe
SOUND_GE_COIN_POUCH   = 3928   # delay=0 in probe

# ── "last offer" varps (varp.sym) — set after confirm ─────────────
VARP_GE_LAST_OFFER_ITEM     = refs.varps.ge_last_offer_item   # ge_last_offer_item (obj)
VARP_GE_LAST_OFFER_QUANTITY = refs.varps.ge_last_offer_quantity   # ge_last_offer_quantity (int)
VARP_GE_LAST_OFFER_PRICE    = refs.varps.ge_last_offer_price   # ge_last_offer_price (int)

# ── CS2 scripts ───────────────────────────────────────────────────
CS2_GE_ITEM_SEARCH = refs.client_scripts.meslayer_mode14   # opens item search bar
    # Probe: src=[750, "What would you like to buy?", 1, -1, 1]

# Collection inv slot indices
COLLECT_SLOT_ITEMS = 0   # bought items / unsold items
COLLECT_SLOT_COINS = 1   # gold received / gold refunded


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
