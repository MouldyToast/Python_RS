from engine.events.event_bus import EventBus
from engine.game.cheat.cheat_command_map import CheatCommandMap
from engine.game.queue.engine_queue_cache import EngineQueueCache
from engine.plugin.scripts.script_context import ScriptContext


class GameModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(EventBus, EventBus)
        bindings.bind(CheatCommandMap, CheatCommandMap)
        bindings.bind(EngineQueueCache, EngineQueueCache)
        bindings.bind(ScriptContext, ScriptContext)
