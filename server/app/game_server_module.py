from functools import partial
from typing import Callable

from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.invtx.player_inv_changed_event import InvChangeInterceptor
from api.inv_plugin import combat_equipment_ops as equipment_ops
from api.parsers.dumps_loader import DumpsLoader
from api.player.interact.held_interactions import HeldInteractions, HeldEquipOp, HeldDropOp
from api.player.interact.worn_interactions import WornInteractions, WornUnequipOp
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher

from api.core.module.player_module import PlayerModule
from api.repo.obj.obj_repository import ObjRepository
from engine.game.obj_type_decoder import ObjTypeData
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
        GameServerModule.bind_inventory(bindings, server)
        bindings.bind(PacketHandlerRegistry, PacketHandlerRegistry)
        bindings.bind(PersistenceRegistry, PersistenceRegistry)
        bindings.bind(SpecialAttackRegistry, SpecialAttackRegistry)
        bindings.bind(ClientCheatHandler, ClientCheatHandler)
        bindings.bind(XpModifiers, XpModifiers)
        bindings.bind(InvisibleLevels, InvisibleLevels)
        bindings.bind(EncounterRegistry, EncounterRegistry)
        GameServerModule.bind_objects(bindings, server)
        bindings.bind(NpcWorld, lambda: server.npc_world)
        bindings.bind_instance(Callable[[], int], lambda: server.tick)
        bindings.bind_instance(Callable[[object, int], int],
                               lambda inv, item: inv_add(inv, server, item, 1))
        for module in PluginModuleLoader.load(scan):
            module.bind(bindings)
        return bindings

    @staticmethod
    def bind_objects(bindings, server):
        PlayerModule.bind(bindings)
        bindings.bind(GroundObjRegistry, lambda: server.ground_objs)
        bindings.bind(dict[int, ObjTypeData], lambda: server.obj_types)
        bindings.bind(ObjRepository, ObjRepository)

    @staticmethod
    def bind_inventory(bindings, server):
        # The combat data is installed after module binding and before script construction.
        bindings.bind(InvChangeInterceptor, InvChangeInterceptor)
        bindings.bind(DumpsLoader, lambda: server.dumps_loader)
        bindings.bind(EquipmentDefs, lambda: server.combat_system.equipment)
        bindings.bind(HeldEquipOp, lambda: partial(equipment_ops.equip_from_inv,
                                                  server.combat_system.equip_ctx))
        bindings.bind(HeldDropOp, lambda: partial(equipment_ops.drop_or_destroy,
                                                 server.combat_system.equip_ctx))
        bindings.bind(WornUnequipOp, lambda: partial(equipment_ops.unequip,
                                                    server.combat_system.equip_ctx))
        bindings.bind(HeldInteractions, HeldInteractions)
        bindings.bind(WornInteractions, WornInteractions)
        bindings.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
