"""Cross-session Grand Exchange state, collection inventories and JSON persistence.

The content plugin owns interface packets and event registration. The
repository owns the shared offer book, offline payouts and trade history.
"""

import json
import logging
import os

from api.grand_exchange.ge_offer import GEOffer, STATUS_EMPTY, COLLECTION_INVS, GE_SLOTS
from engine.game.inv import get_inv

logger = logging.getLogger("rsprox.content.ge")

GE_DATA_DIR  = "data"
GE_DATA_FILE = os.path.join(GE_DATA_DIR, "grand_exchange.json")

sessions_ref = None  # set during startup


# ── offer book (global, cross-session) ────────────────────────────

offer_book = {}   # (username_lower, slot) -> GEOffer
# collection state stored per-player as inv objects on the session,
# populated from JSON at login.

# Per-player collection data loaded from JSON at login, keyed by
# username_lower. Each entry is a dict of slot -> [(obj, count), ...].
collection_data = {}

# Trade history, keyed by username_lower. Each entry is a list of dicts.
# Max 20 entries per player (matches Zenyte). Newest at end.
history_data = {}
MAX_HISTORY = 20


def load_ge_data():
    """Load the global GE state from JSON at server boot."""
    global offer_book, collection_data, history_data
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
        offer_book[(offer.owner, offer.slot)] = offer

    # Restore collection data
    collection_data = data.get("collections", {})
    history_data = data.get("history", {})

    logger.info(f"ge: loaded {len(offer_book)} offers, "
                f"{len(collection_data)} players with collections")


def save_ge_data():
    """Save the global GE state to JSON."""
    os.makedirs(GE_DATA_DIR, exist_ok=True)

    offers = []
    for offer in offer_book.values():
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
        "collections": collection_data,
        "history": history_data,
    }

    try:
        with open(GE_DATA_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except OSError as e:
        logger.error(f"ge: failed to save {GE_DATA_FILE}: {e}")


def get_collection_inv(session, slot):
    return get_inv(session, COLLECTION_INVS[slot])


def get_all_sessions():
    """Return the global players dict {index: session}."""
    if sessions_ref is not None:
        return sessions_ref
    return {}


def add_history(username, entry):
    """Add a history entry, capping at MAX_HISTORY."""
    if username not in history_data:
        history_data[username] = []
    history_data[username].append(entry)
    while len(history_data[username]) > MAX_HISTORY:
        history_data[username].pop(0)


def deposit_to_collection(owner, slot, collect_slot, obj_id, count):
    """Add items/coins to a player's collection inv.

    ALWAYS updates collection_data (for JSON persistence).
    ALSO updates the live session inv if the player is online.
    """
    # Always update collection_data so save_ge_data() persists it
    if owner not in collection_data:
        collection_data[owner] = {}
    slot_key = str(slot)
    if slot_key not in collection_data[owner]:
        collection_data[owner][slot_key] = [None, None]
    slot_data = collection_data[owner][slot_key]
    while len(slot_data) <= collect_slot:
        slot_data.append(None)
    existing = slot_data[collect_slot]
    old_count = existing[1] if existing and len(existing) >= 2 else 0
    slot_data[collect_slot] = [obj_id, old_count + count]

    # Also update the live session inv if the player is online
    for _idx, s in get_all_sessions().items():
        if getattr(s, 'username', '').lower() == owner:
            inv = get_collection_inv(s, slot)
            existing_inv = inv[collect_slot]
            old_inv = existing_inv[1] if existing_inv else 0
            inv[collect_slot] = (obj_id, old_inv + count)
            return


def save_collection_state(session):
    """Snapshot this player's collection inv contents into the global
    collection_data dict so save_ge_data() persists it."""
    username = session.username.lower()
    coll = {}
    for slot in range(GE_SLOTS):
        inv = get_collection_inv(session, slot)
        slot_data = []
        for i in range(inv.size):
            entry = inv[i]
            slot_data.append(list(entry) if entry else None)
        if any(e is not None for e in slot_data):
            coll[str(slot)] = slot_data
    if coll:
        collection_data[username] = coll
    elif username in collection_data:
        del collection_data[username]


def restore_collection_state(session, username):
    """Restore saved collection inventories before login offer packets."""
    # Restore collection inv contents from saved data (in-memory only)
    coll = collection_data.get(username, {})
    for slot in range(GE_SLOTS):
        inv = get_collection_inv(session, slot)
        saved = coll.get(str(slot))
        if saved:
            for i, entry in enumerate(saved):
                if i < inv.size and entry is not None:
                    inv[i] = tuple(entry)


def find_free_slot(session):
    """Find the first empty GE slot for this player, or None."""
    username = session.username.lower()
    for i in range(GE_SLOTS):
        if (username, i) not in offer_book:
            return i
    return None


def record_offer_history(username, offer):
    """Record only offers with completed trades, after clearing their slots."""
    # Record in history (matches Zenyte — only if amount != 0)
    if offer.completed_count > 0:
        add_history(username, {
            "obj_id": offer.obj_id,
            "quantity": offer.completed_count,
            "price": offer.completed_gold,
            "type": offer.offer_type,
        })
