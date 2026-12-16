"""Area scripts use resolved area IDs and always require a label."""
from api.player.events.engine_queue_events import EngineQueueEvents
from api.script.script_event_extensions import on_protected_event
from engine.events.event_bus import EventBus
from engine.events.event_map import handler_module
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.plugin.scripts.script_context import ScriptContext


def _on_engine_queue(context: ScriptContext, queue_type: EngineQueueType, label: int, action) -> None:
    key = EventBus.compose_long_key(label, queue_type)
    on_protected_event(context, EngineQueueEvents.Labelled, key, action)
    context.engine_queue_cache.add_labelled(queue_type, label, handler_module(action))


def on_area(context: ScriptContext, area: int, action) -> None:
    _on_engine_queue(context, EngineQueueType.Area, area, action)


def on_area_exit(context: ScriptContext, area: int, action) -> None:
    _on_engine_queue(context, EngineQueueType.AreaExit, area, action)
