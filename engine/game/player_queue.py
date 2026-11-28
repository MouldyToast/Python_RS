"""engine/game/player_queue.py — Per-player action queue.

Port of rsmod's PlayerQueueList / PlayerQueueProcessor.

rsmod processes player queues BEFORE timers and interactions in each
tick (PlayerMainProcess.kt: processQueues → processTimers →
processInteractions).  This guarantees that a queued telejump fires
before any new interaction runs, matching the OSRS client's expectation
that the departure anim plays for N ticks at the source tile before the
jump.

Usage (content code)::

    from engine.game.player_queue import queue_action, clear_queue

    # Schedule callback(session) to fire after ``delay`` ticks:
    queue_action(session, delay=3, callback=my_fn)

    # Cancel all pending actions for this player:
    clear_queue(session)

Processing (player_main_process.py)::

    from engine.game.player_queue import process_queues
    process_queues(session)   # call once per tick, before interactions

Architecture
~~~~~~~~~~~~
rsmod uses five queue categories (Weak, Soft, Normal, Strong,
LongAccelerate/LongDiscard) that control modal-close behaviour and
launch eligibility (ProtectedAccess gating).  This implementation
starts with a single FIFO list and no categories.  When combat
retaliates, logout acceleration, or modal-close semantics require
priority ordering, the internal list can be upgraded to named entries
without changing the ``queue_action`` / ``process_queues`` API.
"""

__all__ = ["queue_action", "clear_queue", "process_queues",
           "delay", "is_delayed"]

import logging

logger = logging.getLogger("rsprox.player_queue")

_ATTR = "_action_queue"
_DELAY_ATTR = "_delay_ticks"


def delay(session, ticks):
    """Delay the player for `ticks` game ticks (rsmod
    PathingEntity.delay / Zenyte lock()).

    While delayed, walk clicks and op clicks are dropped at the input
    layer (player_input_process / interaction_dispatcher) — the rsmod
    MoveGameClickHandler pattern.  Overwrites any existing delay
    (rsmod semantics: delay = currentMapClock + cycles).  Expiry is
    implicit: the counter ticks down in process_queues, so a delay of
    N expires on the same tick an N-tick queue_action fires — an
    obstacle that queues its finish at delay=N and delays the player
    N is unlocked exactly when the finish runs.
    """
    setattr(session, _DELAY_ATTR, max(0, int(ticks)))


def is_delayed(session):
    """True while a delay() is active — gate for input handlers."""
    return getattr(session, _DELAY_ATTR, 0) > 0


def queue_action(session, delay, callback):
    """Schedule *callback(session)* to fire after *delay* ticks.

    The callback fires on the tick the counter reaches 0 — i.e. the
    tick AFTER the one that added it when ``delay=1``.  This matches
    rsmod's semantics where ``queue(type, 1, args)`` fires next tick.

    Multiple actions can be queued simultaneously; they fire in the
    order they were added (FIFO).
    """
    q = getattr(session, _ATTR, None)
    if q is None:
        q = []
        setattr(session, _ATTR, q)
    q.append([max(1, int(delay)), callback])


def clear_queue(session):
    """Drop all pending queued actions for this player."""
    q = getattr(session, _ATTR, None)
    if q:
        q.clear()


def process_queues(session):
    """Tick down and fire expired queued actions.

    Called once per player per tick from ``player_main_process.py``,
    BEFORE timer and interaction processing (matching rsmod's cycle
    order).

    Entries whose countdown reaches 0 are removed and their callback
    is invoked with ``(session,)``.  If a callback queues a new
    action, that action does NOT process this tick — it starts
    counting down next tick (snapshot-length iteration).
    """
    # Tick the delay counter down FIRST — even with an empty queue —
    # so is_delayed() flips false on the tick the delay expires,
    # matching rsmod's `delay > processedMapClock` check.
    d = getattr(session, _DELAY_ATTR, 0)
    if d > 0:
        setattr(session, _DELAY_ATTR, d - 1)

    q = getattr(session, _ATTR, None)
    if not q:
        return

    # Snapshot current length so newly-queued actions from callbacks
    # don't get processed this tick.
    n = len(q)
    fired_indices = []
    for i in range(n):
        entry = q[i]
        entry[0] -= 1
        if entry[0] <= 0:
            fired_indices.append(i)

    if not fired_indices:
        return

    # Remove in reverse order to keep indices stable, then fire FIFO.
    callbacks = []
    for i in reversed(fired_indices):
        callbacks.append(q.pop(i))
    callbacks.reverse()

    for _, cb in callbacks:
        try:
            cb(session)
        except Exception:
            logger.exception(
                f"[{getattr(session, 'username', '?')}] "
                f"queued action raised")