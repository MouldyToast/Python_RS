from typing import Callable

from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.skills.skill_xp import XpModifiers, InvisibleLevels
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import inv_add
from engine.game.npc_world import NpcWorld
from engine.module.injector import Injector
from server.shared.loader.plugin_module_loader import PluginModuleLoader


class GameServerModule:
    @staticmethod
    def create_injector(server, scan):
        bindings = Injector()
        bindings.bind(XpModifiers, XpModifiers)
        bindings.bind(InvisibleLevels, InvisibleLevels)
        bindings.bind(EncounterRegistry, EncounterRegistry)
        bindings.bind_instance(GroundObjRegistry, server.ground_objs)
        bindings.bind_instance(NpcWorld, server.npc_world)
        bindings.bind_instance(Callable[[], int], lambda: server.tick)
        bindings.bind_instance(Callable[[object, int], int],
                               lambda inv, item: inv_add(inv, server, item, 1))
        for module in PluginModuleLoader.load(scan):
            module.bind(bindings)
        return bindings
