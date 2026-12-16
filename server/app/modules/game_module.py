from api.core.core_module import CoreModule
from engine.events.event_id_map import KeyedEventMap, SuspendEventMap
from engine.events.event_map import UnboundEventMap
from engine.game.cheat.cheat_command_map import CheatCommandMap
from engine.game.entity.controller_list import ControllerList
from engine.game.entity.npc_list import NpcList
from engine.game.entity.player_list import PlayerList
from engine.game.map_clock import MapClock
from engine.game.queue.engine_queue_cache import EngineQueueCache
from engine.game.region.region_list import RegionListSmall, RegionListLarge, RegionListWorldEntity
from server.shared.module.event_module import EventModule


class GameModule:
    @staticmethod
    def bind(bindings):
        CoreModule.bind(bindings)
        EventModule.bind(bindings)
        bindings.bind(MapClock, MapClock)
        bindings.bind(NpcList, NpcList)
        bindings.bind(PlayerList, PlayerList)
        bindings.bind(ControllerList, ControllerList)
        bindings.bind(RegionListSmall, RegionListSmall)
        bindings.bind(RegionListLarge, RegionListLarge)
        bindings.bind(RegionListWorldEntity, RegionListWorldEntity)
        bindings.bind(KeyedEventMap, KeyedEventMap)
        bindings.bind(SuspendEventMap, SuspendEventMap)
        bindings.bind(UnboundEventMap, UnboundEventMap)
        bindings.bind(CheatCommandMap, CheatCommandMap)
        bindings.bind(EngineQueueCache, EngineQueueCache)
