"""World-local player versus NPC attack execution."""
from dataclasses import dataclass

from api.combat.attack_registry import SpellAttackRegistry, WeaponRegistry
from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
from api.combat.combat_scripts import combat_pvn as swings
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_RIGHTHAND
from api.combat.combat_weapon.special_attack_registry import SpecialAttackRegistry, equipped_effects
from api.inv_plugin.combat_equipment_ops import EquipCtx
from api.mechanics.toxins.npc_burns import NpcBurns
from api.npc.combat_npc_defs import NpcCombatDefs, _ensure_npc_hp
from api.spells.magic_spell_registry import MagicSpellRegistry
from api.spells_autocast.autocast_weapons import AutocastWeapons
from api.player.player_extensions import clear_route
from engine.interact.interaction_state import request_route
from engine.game.movement.route_request import RouteRequestCoord
from engine.map.coord_grid import CoordGrid
from engine.game.npc_world import NpcWorld
from engine.routefinder.step_validator import StepValidator
from api.route.ray_cast_validator import RayCastValidator
from engine.routefinder.reach_strategy import melee_reached
from engine.routefinder.reach.rectangular_bounds import collides as bounds_collide


@dataclass
class PvNCombat:
    equipment: EquipmentDefs
    npc_combat: NpcCombatDefs
    npc_world: NpcWorld
    equip_ctx: EquipCtx
    burns: NpcBurns
    weapon_registry: WeaponRegistry
    special_attack_registry: SpecialAttackRegistry
    spell_attack_registry: SpellAttackRegistry
    magic_spell_registry: MagicSpellRegistry
    magic_rune_manager: MagicRuneManager
    autocast_weapons: AutocastWeapons
    ray_cast_validator: RayCastValidator

    def attack_mode(self, player):
        return swings._player_attack_mode(self.equipment, player, player.combat, self.weapon_registry)

    def attack(self, session, npc, tick, interaction, *, approach=False, spell=None):
        st = session.combat
        if spell is not None:
            st.cast_spell = spell.component & 0xFFFF
        elif st.target_index != npc.slot_id:
            st.cast_spell = None
        if st.target_index != npc.slot_id:
            st.target_index = npc.slot_id
            _ensure_npc_hp(self.npc_combat, npc)
            session.player_info_state.set_face_entity(npc.slot_id)

        npc.last_targeted_tick = tick
        normalize = equipped_effects(self.equipment, session).normalize
        if normalize:
            normalize(session, WEARPOS_RIGHTHAND, self.equip_ctx)
        mode, attack_range = self.attack_mode(session)
        adjacent_melee = mode == "melee" and attack_range == 1
        if approach and adjacent_melee:
            interaction.set_ap_range(-1)
            return
        distance = -1 if adjacent_melee else attack_range
        if not self.in_range(session, npc, mode, attack_range):
            interaction.set_ap_range(distance)
            return
        if session.route_request is not None or session.route_destination.is_not_empty():
            clear_route(session)
        if st.action_delay > tick:
            interaction.keep_alive(distance)
            return
        session.player_info_state.set_face_entity(npc.slot_id)
        if self.swing(session, npc, mode, tick) and spell is None:
            interaction.keep_alive(distance)
        else:
            st.cast_spell = None
            st.target_index = None

    def in_range(self, session, npc, mode, attack_range):
        size = npc.size
        px, pz = session.cur_x, session.cur_z
        collision = self.npc_world.collision
        if bounds_collide(px, pz, npc.cur_x, npc.cur_z, 1, 1, size, size):
            for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if collision is None or StepValidator(collision).can_travel(session.cur_level, px, pz, dx, dz):
                    request_route(session, RouteRequestCoord(CoordGrid.from_coords(px + dx, pz + dz, session.cur_level)))
                    break
            return False
        if mode == "melee" and attack_range == 1:
            return melee_reached(collision, session.cur_level, px, pz, 1, npc.cur_x, npc.cur_z, size)
        nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
        nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
        if max(abs(px - nx), abs(pz - nz)) > attack_range:
            return False
        return mode != "melee" or collision is None or self.ray_cast_validator.has_line_of_sight(
            session.coords, npc.coords, dest_width=size, dest_length=size,
        )

    def swing(self, session, npc, mode, tick):
        st = session.combat
        if session.varps.get_varp(301) and not equipped_effects(self.equipment, session).owns_special:
            # Legacy special implementations still use the equipment context's world.
            result = self.special_attack_registry.dispatch(
                self.equip_ctx.server, self.equipment, self.npc_combat, session, st, npc, mode, tick)
            if result is not None:
                return result
        if mode == "magic":
            return swings.magic_attack(self, self.equipment, session, st, npc, tick)
        weapon = session.worn[WEARPOS_RIGHTHAND]
        ranged = mode == "ranged"
        specialized = (self.weapon_registry.get_ranged(weapon) if ranged
                       else self.weapon_registry.get_melee(weapon))
        if specialized is not None:
            return swings._registry_weapon_attack(self.equipment, session, st, npc, weapon,
                                                   specialized, tick, ranged=ranged)
        if ranged:
            return swings.swing_ranged(self.equipment, self.npc_combat, session, st, npc, tick,
                                       equip_ctx=self.equip_ctx, burns=self.burns)
        return swings._swing(self.equipment, self.npc_combat, session, st, npc, tick,
                             equip_ctx=self.equip_ctx)
