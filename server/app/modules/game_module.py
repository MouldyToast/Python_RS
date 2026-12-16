from api.core.core_module import CoreModule
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap
from engine.game.cheat.cheat_command_map import CheatCommandMap
from engine.game.queue.engine_queue_cache import EngineQueueCache
from server.shared.module.event_module import EventModule


class GameModule:
    @staticmethod
    def bind(bindings):
        CoreModule.bind(bindings)
        EventModule.bind(bindings)
        bindings.bind(KeyedEventMap, KeyedEventMap)
        bindings.bind(SuspendEventMap, SuspendEventMap)
        bindings.bind(UnboundEventMap, UnboundEventMap)
        bindings.bind(CheatCommandMap, CheatCommandMap)
        bindings.bind(EngineQueueCache, EngineQueueCache)
