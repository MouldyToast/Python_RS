import logging
from collections.abc import Callable
from dataclasses import dataclass

__all__ = ["queue_action", "weak_queue", "clear_weak_actions", "has_action", "cancel_action",
           "queue_at_tick", "tick_action_deadline", "process_tick_actions",
           "set_timer", "clear_timer", "clear_timers", "clear_actions",
           "advance_recurring_timers", "process_queues", "process_delayed_actions", "process_timers", "delay", "is_delayed"]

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


@dataclass(slots=True)
class _DelayedAction:
    remaining: int
    callback: Callable


@dataclass(slots=True, eq=False)
class _WeakAction:
    remaining: int
    callback: Callable


@dataclass(slots=True)
class _TickAction:
    due_tick: int
    callback: Callable


def _enqueue(owner, key, action):
    if getattr(owner, "_logout_reason", None) is not None:
        return
    if not hasattr(owner, "_action_queue"):
        owner._action_queue = {}
    # Replacements take their new position in FIFO order.
    owner._action_queue.pop(key, None)
    owner._action_queue[key] = action


def queue_action(owner, delay, callback, *, key=None):
    """Run on the due pass even during protection. Only named actions replace."""
    _enqueue(owner, object() if key is None else key, _DelayedAction(max(1, int(delay)), callback))


def weak_queue(player, key, cycles, callback):
    """Interruptible work after ordinary callbacks. Return a delay to repeat."""
    if type(cycles) is not int or cycles < 1:
        raise ValueError("Weak queue delay must be positive")
    _enqueue(player, key, _WeakAction(cycles, callback))


def clear_weak_actions(player):
    # A callback may be interrupted by its own gameplay effects.
    if getattr(player, "_running_weak", None) is not None:
        player._running_weak = None
    if actions := getattr(player, "_action_queue", None):
        for key, action in tuple(actions.items()):
            if isinstance(action, _WeakAction):
                del actions[key]


def has_action(owner, key):
    return key in getattr(owner, "_action_queue", {})


def cancel_action(owner, key):
    return getattr(owner, "_action_queue", {}).pop(key, None) is not None


def queue_at_tick(owner, key, due_tick, callback):
    """Use an absolute deadline at a registered player_tick listener's position."""
    _enqueue(owner, key, _TickAction(due_tick, callback))


def tick_action_deadline(session, key):
    """Read the deadline before the listener runs, including on the recast tick."""
    action = getattr(session, "_action_queue", {}).get(key)
    return action.due_tick if isinstance(action, _TickAction) else 0


def process_tick_actions(session, tick=0, *, keys, **_):
    """Run this listener's absolute deadlines in queue order, consuming before dispatch."""
    actions = getattr(session, "_action_queue", None)
    if not actions:
        return
    for key, action in tuple(actions.items()):
        if not isinstance(action, _TickAction) or key not in keys or tick < action.due_tick:
            continue
        if getattr(session, "_logout_reason", None) is not None:
            return
        if actions.get(key) is action:
            del actions[key]
            action.callback(session)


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
    clear_weak_actions(player)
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


def process_queues(player):
    if getattr(player, "_delay_ticks", 0) > 0:
        player._delay_ticks -= 1

    if timers := getattr(player, "_timers", None):
        for timer in timers.values():
            if not timer.interval:
                timer.remaining -= 1

    process_delayed_actions(player)
    if actions := getattr(player, "_action_queue", None):
        _process_weak_actions(player, actions)


def _process_weak_actions(player, actions):
    # OpenRune revisits weak continuations in the same pass. Each entry
    # counts that pass only once, including when access is protected.
    counted = set()
    while actions and getattr(player, "_logout_reason", None) is None:
        ran = False
        for key, action in tuple(actions.items()):
            if not isinstance(action, _WeakAction) or actions.get(key) is not action:
                continue
            if action not in counted:
                counted.add(action)
                action.remaining -= 1
            if action.remaining > 0 or is_delayed(player):
                continue
            ui = getattr(player, "ui", None)
            if getattr(player, "open_modal_ifaces", None) or getattr(ui, "modals", None):
                continue
            del actions[key]
            player._running_weak = action
            try:
                cycles = action.callback(player)
                if cycles is not None and player._running_weak is action and key not in actions:
                    weak_queue(player, key, cycles, action.callback)
            except Exception:
                logger.exception("Weak action %r failed for %s", key, getattr(player, "username", player))
            finally:
                player._running_weak = None
            ran = True
            if getattr(player, "_logout_reason", None) is not None:
                return
        if not ran:
            break


def process_delayed_actions(owner):
    """Advance relative callbacks once per world or player pass."""
    actions = getattr(owner, "_action_queue", None)
    if not actions:
        return

    # Snapshot due entries before callbacks can cancel, replace or enqueue work.
    ready = []
    for key, action in actions.items():
        if isinstance(action, _DelayedAction):
            action.remaining -= 1
            if action.remaining <= 0:
                ready.append((key, action))

    logout_reason = getattr(owner, "_logout_reason", None)
    for key, action in ready:
        if actions.get(key) is not action:
            continue
        del actions[key]
        if getattr(owner, "_logout_reason", None) == logout_reason:
            _run(owner, action.callback)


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
