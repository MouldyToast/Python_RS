from inspect import getmodule

from engine.events.event_bus import EventBus


def on_engine_queue(context, queue_type, action, *, label=None):
    """Keep flags in sync with successful registrations, including label zero."""
    if label is None:
        context.event_bus.subscribe("engine_queue_default", queue_type, action)
        context.engine_queue_cache.add_default(queue_type, getmodule(action))
    else:
        key = EventBus.compose_key(label, queue_type)
        context.event_bus.subscribe("engine_queue_labelled", key, action)
        context.engine_queue_cache.add_labelled(queue_type, label, getmodule(action))
