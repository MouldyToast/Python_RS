from dataclasses import dataclass

from engine.events.event_bus import EventBus
from engine.game.cheat.cheat_command_map import CheatCommandMap
from engine.game.queue.engine_queue_cache import EngineQueueCache
from engine.module.injector import inject


@inject
@dataclass(frozen=True, slots=True)
class ScriptContext:
    event_bus: EventBus
    cheat_command_map: CheatCommandMap
    engine_queue_cache: EngineQueueCache


def script_context(bus):
    """Isolated context for single-script harnesses without an application injector."""
    return ScriptContext(bus, CheatCommandMap(), EngineQueueCache())
