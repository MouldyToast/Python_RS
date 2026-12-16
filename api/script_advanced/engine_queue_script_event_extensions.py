"""Single protected script per default or labelled engine queue key."""
from api.player.events.engine_queue_events import EngineQueueEvents
from api.script.engine_queue_script_event_extensions import _on_engine_queue
from api.script.script_event_extensions import on_protected_event
from engine.events.event_map import handler_module
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_key import ZoneKey
from engine.plugin.scripts.script_context import ScriptContext


def _on_default(context: ScriptContext, queue_type: EngineQueueType, action) -> None:
    on_protected_event(context, EngineQueueEvents.Default, queue_type, action)
    context.engine_queue_cache.add_default(queue_type, handler_module(action))


def on_change_stat(context: ScriptContext, action, *, stat: int | None = None) -> None:
    if stat is None:
        _on_default(context, EngineQueueType.ChangeStat, action)
    else:
        _on_engine_queue(context, EngineQueueType.ChangeStat, stat, action)


def on_advance_stat(context: ScriptContext, action, *, stat: int | None = None) -> None:
    if stat is None:
        _on_default(context, EngineQueueType.AdvanceStat, action)
    else:
        _on_engine_queue(context, EngineQueueType.AdvanceStat, stat, action)


def on_advance_combat(context: ScriptContext, action) -> None:
    _on_default(context, EngineQueueType.AdvanceCombat, action)


def on_mapzone(context: ScriptContext, square: MapSquareKey, action) -> None:
    _on_engine_queue(context, EngineQueueType.Mapzone, square.id, action)


def on_mapzone_exit(context: ScriptContext, square: MapSquareKey, action) -> None:
    _on_engine_queue(context, EngineQueueType.MapzoneExit, square.id, action)


def on_zone(context: ScriptContext, zone: ZoneKey, action) -> None:
    _on_engine_queue(context, EngineQueueType.Zone, zone.packed, action)


def on_zone_exit(context: ScriptContext, zone: ZoneKey, action) -> None:
    _on_engine_queue(context, EngineQueueType.ZoneExit, zone.packed, action)
