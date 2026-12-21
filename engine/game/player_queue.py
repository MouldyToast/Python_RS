import logging
from collections.abc import Callable
from dataclasses import dataclass

__all__ = ["queue_action", "set_timer", "clear_timer", "clear_timers", "clear_actions",
           "advance_recurring_timers", "process_queues", "process_timers", "delay", "is_delayed"]

logger = logging.getLogger("rsprox.player_queue")


@dataclass(slots=True)
class _Timer:
    remaining: int
    callback: Callable
    interval: int


def delay(session, ticks):
    session._delay_ticks = max(0, int(ticks))


def is_delayed(session):
    walk = getattr(session, "_forced_walk", None)
    script = getattr(session, "_movement_script", None)
    return (getattr(session, "_delay_ticks", 0) > 0
            or (script is not None and script.protected)
            or (walk is not None and walk.protected))


def queue_action(owner, delay, callback):
    """Run on the due pass even during protection, unless the session logs out."""
    if getattr(owner, "_logout_reason", None) is not None:
        return
    if not hasattr(owner, "_action_queue"):
        owner._action_queue = []
    owner._action_queue.append((max(1, int(delay)), callback))


def set_timer(player, key, ticks, callback, *, repeat=False):
    """Fire after player_tick. Repeating intervals count full cycles from registration."""
    if not isinstance(ticks, int) or ticks < 1:
        raise ValueError("Timer duration must be a positive number of ticks")
    if getattr(player, "_logout_reason", None) is not None:
        return
    if not hasattr(player, "_timers"):
        player._timers = {}
    player._timers.pop(key, None)
    player._timers[key] = _Timer(ticks, callback, ticks if repeat else 0)


def clear_timer(player, key):
    if timers := getattr(player, "_timers", None):
        timers.pop(key, None)


def clear_actions(player):
    if actions := getattr(player, "_action_queue", None):
        actions.clear()


def clear_timers(player):
    if timers := getattr(player, "_timers", None):
        timers.clear()


def advance_recurring_timers(player):
    """Count elapsed cycles before input can start or replace a repeating timer."""
    if timers := getattr(player, "_timers", None):
        for timer in timers.values():
            if timer.interval:
                timer.remaining -= 1


def process_queues(owner):
    if getattr(owner, "_delay_ticks", 0) > 0:
        owner._delay_ticks -= 1

    if timers := getattr(owner, "_timers", None):
        for timer in timers.values():
            if not timer.interval:
                timer.remaining -= 1

    actions = getattr(owner, "_action_queue", None)
    if not actions:
        return

    ready = []
    owner._action_queue = []
    for ticks, callback in actions:
        if ticks <= 1:
            ready.append(callback)
        else:
            owner._action_queue.append((ticks - 1, callback))

    # Only a logout requested during this pass interrupts its detached batch.
    logout_reason = getattr(owner, "_logout_reason", None)
    for callback in ready:
        _run(owner, callback)
        if getattr(owner, "_logout_reason", None) != logout_reason:
            break


def process_timers(player):
    timers = getattr(player, "_timers", None)
    if not timers:
        return
    for key in tuple(timers):
        timer = timers.get(key)
        if timer is not None and timer.remaining <= 0:
            if timer.interval:
                timer.remaining = timer.interval
            else:
                del timers[key]
            _run(player, timer.callback)


def _run(owner, callback):
    try:
        callback(owner)
    except Exception:
        logger.exception("Scheduled action failed for %s", getattr(owner, "username", type(owner).__name__))
