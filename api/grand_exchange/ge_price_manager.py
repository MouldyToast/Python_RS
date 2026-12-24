"""
api/grand_exchange/ge_price_manager.py — Rolling average price tracker.

Tracks completed trades and adjusts guide prices every 6 hours, clamped
at ±5%/day. Prices and the last-update timestamp are persisted to
data/ge_prices.json. Fully automatic — no timer or command needed.

HOW IT WORKS
    post_trade() is called after each match fill. It records the trade
    AND checks whether 6+ hours have passed since the last price update.
    If so, it runs update_prices() automatically.

    load_prices() is called at boot. If the saved timestamp shows the
    update is overdue (server was offline during a cycle), it catches up
    immediately.

USAGE
    Boot (after obj_types loaded):
        from api.grand_exchange.ge_price_manager import load_prices
        load_prices()

    After each match fill (in match_offer):
        from api.grand_exchange.ge_price_manager import post_trade
        post_trade(obj_id, fill_qty, exchange_price)

    Guide price lookup:
        from api.grand_exchange.ge_price_manager import get_guide_price
        price = get_guide_price(obj_id, obj_types)

REF  Zenyte GrandExchangePriceManager.java
"""

import json
import logging
import os
import time
import threading

from config import DATA_DIR

logger = logging.getLogger("rsprox.content.ge.prices")

# ── config ────────────────────────────────────────────────────────
PERCENTAGE_PER_DAY = 5.0
HOUR_INTERVAL = 6
UPDATE_INTERVAL_SECS = HOUR_INTERVAL * 3600
PRICE_FILE = DATA_DIR / "ge_prices.json"

# Derived: max price change per update cycle
_PCT_PER_CYCLE = PERCENTAGE_PER_DAY / (24.0 / HOUR_INTERVAL) / 100.0

# ── state ─────────────────────────────────────────────────────────
_prices = {}           # {obj_id: float}  — current rolling prices
_pending = {}          # {obj_id: [(amount, price), ...]}  — since last update
_last_update = 0.0     # epoch timestamp of last price update
_lock = threading.Lock()


# ── public API ────────────────────────────────────────────────────

def post_trade(obj_id, amount, price):
    """Record a completed trade fill. Called from match_offer.

    Automatically triggers update_prices() if 6+ hours have passed
    since the last update.
    """
    with _lock:
        _pending.setdefault(obj_id, []).append((amount, price))

    # Check if an update cycle is due
    if time.time() - _last_update >= UPDATE_INTERVAL_SECS:
        update_prices()
    else:
        save_prices()


def get_guide_price(obj_id, obj_types=None):
    """Return the rolling guide price for an item.

    Falls back to obj_types[obj_id].cost (cache value) if no rolling
    price exists yet.
    """
    p = _prices.get(obj_id)
    if p is not None:
        return max(1, round(p))
    if obj_types and obj_id in obj_types:
        return max(1, getattr(obj_types[obj_id], "cost", 1))
    return 1


def update_prices():
    """Process pending trades and adjust rolling prices.

    Each item's price moves toward the volume-weighted average trade
    price, clamped at ±(PERCENTAGE_PER_DAY / cycles_per_day) per cycle.

    Updates the timestamp and saves to disk.
    """
    global _last_update

    with _lock:
        pending = dict(_pending)
        _pending.clear()

    updated = 0
    for obj_id, trades in pending.items():
        total_gold = sum(amt * px for amt, px in trades)
        total_qty = sum(amt for amt, _ in trades)
        if total_qty <= 0:
            continue

        avg_price = total_gold / total_qty
        current = _prices.get(obj_id, avg_price)

        cap = current * _PCT_PER_CYCLE
        if avg_price > current:
            new = min(avg_price, current + cap)
        elif avg_price < current:
            new = max(avg_price, current - cap)
        else:
            new = current

        _prices[obj_id] = new
        updated += 1

    _last_update = time.time()
    save_prices()

    if updated > 0:
        logger.info(f"ge_prices: updated {updated} items, "
                    f"next update at +{HOUR_INTERVAL}h")
    else:
        logger.info(f"ge_prices: no pending trades, timestamp refreshed")


def load_prices():
    """Load rolling prices from JSON at server boot.

    If the saved timestamp shows the update is overdue, runs
    update_prices() immediately to catch up.
    """
    global _last_update

    if not os.path.exists(PRICE_FILE):
        _last_update = time.time()
        logger.info("ge_prices: no save file, starting with cache costs")
        return

    try:
        with open(PRICE_FILE, "r") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        _last_update = time.time()
        logger.error(f"ge_prices: failed to load {PRICE_FILE}: {e}")
        return

    _last_update = data.get("last_update", 0.0)

    for entry in data.get("prices", []):
        _prices[int(entry["id"])] = float(entry["price"])

    # Restore pending trades that survived a restart
    for obj_str, trades in data.get("pending", {}).items():
        obj_id = int(obj_str)
        _pending[obj_id] = [tuple(t) for t in trades]

    pending_count = sum(len(v) for v in _pending.values())
    logger.info(f"ge_prices: loaded {len(_prices)} prices, "
                f"{pending_count} pending trades, "
                f"last update {_format_age(_last_update)} ago")

    # Catch up if overdue (server was offline during a cycle)
    if time.time() - _last_update >= UPDATE_INTERVAL_SECS:
        logger.info("ge_prices: update overdue, running now")
        update_prices()


def save_prices():
    """Write rolling prices, pending trades, and timestamp to JSON."""
    os.makedirs(os.path.dirname(PRICE_FILE) or ".", exist_ok=True)
    with _lock:
        pending_snapshot = {str(k): list(v) for k, v in _pending.items()}
    data = {
        "last_update": _last_update,
        "prices": [{"id": k, "price": round(v, 2)}
                   for k, v in sorted(_prices.items())],
        "pending": pending_snapshot,
    }
    try:
        with open(PRICE_FILE, "w") as f:
            json.dump(data, f)
    except OSError as e:
        logger.error(f"ge_prices: failed to save: {e}")


def _format_age(timestamp):
    """Human-readable age string for log messages."""
    elapsed = time.time() - timestamp
    if elapsed < 60:
        return f"{int(elapsed)}s"
    if elapsed < 3600:
        return f"{int(elapsed // 60)}m"
    return f"{elapsed / 3600:.1f}h"
