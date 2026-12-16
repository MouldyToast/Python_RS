"""Legacy FIFO callbacks processed after coroutine advancement and before timers.

Only callback countdowns live here. PathingEntity owns the action deadline.
"""

__all__ = ["queue_action", "clear_queue", "process_queues"]

import logging

logger = logging.getLogger("rsprox.player_queue")

_ATTR = "_action_queue"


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
