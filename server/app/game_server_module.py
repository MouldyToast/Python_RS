from typing import Callable

from api.account.character.persistence_registry import PersistenceRegistry
from api.combat.combat_weapon.special_attack_registry import SpecialAttackRegistry
from engine.packet_handler_registry import PacketHandlerRegistry

from api.net.rsprot.handlers.client_cheat_handler import ClientCheatHandler
from server.app.modules.game_module import GameModule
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
        GameModule.bind(bindings)
        bindings.bind(PacketHandlerRegistry, PacketHandlerRegistry)
        bindings.bind(PersistenceRegistry, PersistenceRegistry)
        bindings.bind(SpecialAttackRegistry, SpecialAttackRegistry)
        bindings.bind(ClientCheatHandler, ClientCheatHandler)
        bindings.bind(XpModifiers, XpModifiers)
        bindings.bind(InvisibleLevels, InvisibleLevels)
        bindings.bind(EncounterRegistry, EncounterRegistry)
        bindings.bind(GroundObjRegistry, lambda: server.ground_objs)
        bindings.bind(NpcWorld, lambda: server.npc_world)
        bindings.bind_instance(Callable[[], int], lambda: server.tick)
        bindings.bind_instance(Callable[[object, int], int],
                               lambda inv, item: inv_add(inv, server, item, 1))
        for module in PluginModuleLoader.load(scan):
            module.bind(bindings)
        return bindings
