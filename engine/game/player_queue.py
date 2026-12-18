__all__ = ["queue_action", "clear_queue", "process_queues", "process_timers",
           "delay", "is_delayed"]

import logging

logger = logging.getLogger("rsprox.player_queue")


def delay(session, ticks):
    session._delay_ticks = max(0, int(ticks))


def is_delayed(session):
    return getattr(session, "_delay_ticks", 0) > 0


def queue_action(owner, delay, callback, *, key=None):
    if not hasattr(owner, "_action_queue"):
        owner._action_queue = []
    if key is not None:
        clear_queue(owner, key=key)
    owner._action_queue.append((max(1, int(delay)), callback, key))


def clear_queue(owner, *, key=None):
    if key is None:
        owner._action_queue = []
    elif actions := getattr(owner, "_action_queue", None):
        owner._action_queue = [action for action in actions if action[2] != key]


def process_queues(owner):
    if is_delayed(owner):
        owner._delay_ticks -= 1

    actions = getattr(owner, "_action_queue", None)
    if not actions:
        return

    ready = []
    owner._action_queue = []
    for ticks, callback, key in actions:
        if ticks <= 1 and key is None:
            ready.append(callback)
        else:
            owner._action_queue.append((ticks - 1, callback, key))

    _run(owner, ready)


def process_timers(owner):
    actions = getattr(owner, "_action_queue", None)
    if not actions:
        return
    ready = [callback for ticks, callback, key in actions if ticks <= 0]
    if ready:
        owner._action_queue = [action for action in actions if action[0] > 0]
        _run(owner, ready)


def _run(owner, ready):
    for callback in ready:
        try:
            callback(owner)
        except Exception:
            logger.exception("Queued action failed for %s", getattr(owner, "username", type(owner).__name__))
