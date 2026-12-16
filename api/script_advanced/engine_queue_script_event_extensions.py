from api.player.events.engine_queue_events import EngineQueueEvents
from api.script.script_event_extensions import on_protected_event
from engine.events.event_bus import EventBus
from engine.events.event_map import handler_module


def on_engine_queue(context, queue_type, action, *, label=None):
    """Keep flags in sync with successful registrations, including label zero."""
    if label is None:
        on_protected_event(context, EngineQueueEvents.Default, queue_type, action)
        context.engine_queue_cache.add_default(queue_type, handler_module(action))
    else:
        key = EventBus.compose_long_key(label, queue_type)
        on_protected_event(context, EngineQueueEvents.Labelled, key, action)
        context.engine_queue_cache.add_labelled(queue_type, label, handler_module(action))
