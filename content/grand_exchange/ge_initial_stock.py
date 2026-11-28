"""
content/grand_exchange/ge_initial_stock.py — Seed sell offers.

Pre-populates the GE offer book with system sell offers for commonly
needed consumables and tools so a fresh server isn't empty.

USAGE
    At server boot, after _load_ge_data():
        from content.grand_exchange.ge_initial_stock import seed_initial_stock
        seed_initial_stock(offer_book, obj_types)

    Only creates offers that don't already exist (idempotent across
    restarts).

All item IDs verified against rev-239 obj.sym.

REF  Zenyte InitialStock.java
"""

import logging
import time

from content.grand_exchange.ge_defs import (
    GEOffer, TYPE_SELL, STATUS_SELL_ACTIVE,
)

logger = logging.getLogger("rsprox.content.ge.stock")

# ── system owner ──────────────────────────────────────────────────
# Uses a reserved username that can never be a real player.
SYSTEM_OWNER = "__system"

# ── seed data ─────────────────────────────────────────────────────
# (obj_id, quantity)  — all IDs from rev-239 obj.sym
INITIAL_STOCK = (
    # Runes
    (556,  1_000_000),   # airrune
    (555,  1_000_000),   # waterrune
    (557,  1_000_000),   # earthrune
    (554,  1_000_000),   # firerune
    (558,    250_000),   # mindrune
    (559,    250_000),   # bodyrune
    (562,    100_000),   # chaosrune
    (561,     20_000),   # naturerune
    (560,    100_000),   # deathrune
    (565,    100_000),   # bloodrune
    (566,     10_000),   # soulrune
    (563,     20_000),   # lawrune
    (9075,    10_000),   # astralrune

    # Arrows
    (882,    100_000),   # bronze_arrow
    (884,     90_000),   # iron_arrow
    (886,     80_000),   # steel_arrow
    (888,     70_000),   # mithril_arrow
    (890,     60_000),   # adamant_arrow
    (892,     50_000),   # rune_arrow

    # Bolts
    (877,     50_000),   # bolt (bronze)
    (9140,    45_000),   # xbows_crossbow_bolts_iron
    (9141,    40_000),   # xbows_crossbow_bolts_steel
    (9142,    30_000),   # xbows_crossbow_bolts_mithril
    (9143,    20_000),   # xbows_crossbow_bolts_adamantite
    (9144,    10_000),   # xbows_crossbow_bolts_runite
    (8882,    25_000),   # dttd_bone_crossbow_bolt

    # Tools
    (2347,     1_000),   # hammer
    (946,      1_000),   # knife
    (1755,     1_000),   # chisel
    (590,      1_000),   # tinderbox
    (303,      1_000),   # net (small fishing net)
    (305,      1_000),   # big_net (large fishing net)
    (307,      1_000),   # fishing_rod
    (309,      1_000),   # fly_fishing_rod
    (301,      1_000),   # lobster_pot
    (311,      1_000),   # harpoon
    (952,      1_000),   # spade
)


def seed_initial_stock(offer_book, obj_types):
    """Create system sell offers for each item in INITIAL_STOCK.

    offer_book: the global _offer_book dict {(owner, slot): GEOffer}
    obj_types:  server.obj_types for price lookup

    Each item gets one slot, using SYSTEM_OWNER with sequential slot
    numbers starting at 0. Existing system offers are skipped so
    restarts don't duplicate.
    """
    # Find which system slots already exist
    existing = {slot for (owner, slot) in offer_book
                if owner == SYSTEM_OWNER}

    created = 0
    slot = 0
    for obj_id, quantity in INITIAL_STOCK:
        # Skip if this obj already has a system offer
        if any(o.obj_id == obj_id and o.owner == SYSTEM_OWNER
               for o in offer_book.values()):
            slot += 1
            continue

        # Find next free system slot
        while slot in existing:
            slot += 1

        # Price = cache cost (obj_types[id].cost), minimum 1
        price = 1
        if obj_types and obj_id in obj_types:
            price = max(1, getattr(obj_types[obj_id], "cost", 1))

        offer = GEOffer(
            owner=SYSTEM_OWNER,
            slot=slot,
            offer_type=TYPE_SELL,
            obj_id=obj_id,
            quantity=quantity,
            price=price,
            completed_count=0,
            completed_gold=0,
            status=STATUS_SELL_ACTIVE,
            created_at=time.time(),
        )
        offer_book[(SYSTEM_OWNER, slot)] = offer
        existing.add(slot)
        created += 1
        slot += 1

    if created > 0:
        logger.info(f"ge_stock: seeded {created} system sell offers")
    else:
        logger.info("ge_stock: all initial offers already exist")
