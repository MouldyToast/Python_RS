from functools import partial
from typing import Callable
from api.repo.region.region_repository import RegionRepository
from api.registry.region.region_registry import RegionRegistry
from engine.map.map_loader import GameMapLoader
from api.player.player import Player
from engine.game.loc_world import LocWorld
from api.npc.combat_npc_defs import SeqDurations

from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.combat.attack_registry import SpellAttackRegistry, WeaponRegistry
from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
from api.combat.pvn_combat import PvNCombat
from api.death.npc_attack_validate_hook import NpcAttackValidateHook
from api.mechanics.toxins.npc_burns import NpcBurns
from api.npc.combat_npc_defs import NpcCombatDefs
from api.spells.magic_spell_registry import MagicSpellRegistry
from api.spells_autocast.autocast_weapons import AutocastWeapons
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
        bindings.bind(GameMapLoader, lambda: server.map_loader)
        bindings.bind(RegionRegistry, RegionRegistry)
        bindings.bind(RegionRepository, RegionRepository)
        GameServerModule.bind_inventory(bindings, server)
        bindings.bind(PacketHandlerRegistry, PacketHandlerRegistry)
        bindings.bind(PersistenceRegistry, PersistenceRegistry)
        GameServerModule.bind_combat(bindings, server)
        bindings.bind(ClientCheatHandler, ClientCheatHandler)
        bindings.bind(XpModifiers, XpModifiers)
        bindings.bind(InvisibleLevels, InvisibleLevels)
        bindings.bind(EncounterRegistry, EncounterRegistry)
        GameServerModule.bind_objects(bindings, server)
        bindings.bind_instance(Callable[[], int], lambda: server.tick)
        bindings.bind_instance(Callable[[object, int], int],
                               lambda inv, item: inv_add(inv, server, item, 1))
        for module in PluginModuleLoader.load(scan):
            module.bind(bindings)
        return bindings

    @staticmethod
    def bind_combat(bindings, server):
        bindings.bind(SpecialAttackRegistry, SpecialAttackRegistry)
        bindings.bind(dict[int, Player], lambda: server._players)
        bindings.bind(LocWorld, lambda: server.loc_world)
        bindings.bind(SeqDurations, lambda: server.combat_system.seq_durations)
        bindings.bind(NpcWorld, lambda: server.npc_world)
        bindings.bind(NpcCombatDefs, lambda: server.combat_system.npc_combat)
        bindings.bind(equipment_ops.EquipCtx, lambda: server.combat_system.equip_ctx)
        bindings.bind(NpcBurns, lambda: server.combat_system.burns)
        bindings.bind(WeaponRegistry, lambda: server.weapon_registry)
        bindings.bind(SpellAttackRegistry, lambda: server.spell_attack_registry)
        bindings.bind(MagicSpellRegistry, lambda: server.magic_spell_registry)
        bindings.bind(MagicRuneManager, lambda: server.magic_rune_manager)
        bindings.bind(AutocastWeapons, lambda: server.autocast_weapons)
        bindings.new_set_binding(NpcAttackValidateHook)
        bindings.bind(PvNCombat, PvNCombat)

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
