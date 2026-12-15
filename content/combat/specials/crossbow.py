"""Shared start and hit sequence of the TSPS Armadyl and Zaryte specials."""

from dataclasses import dataclass
import random

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, HitType, PendingHit
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_defence_roll, player_ranged_attack_roll, player_ranged_max_hit,
)
from api.combat.combat_formulas.prayer_bonuses import ranged_attack_prayer_pct, ranged_strength_prayer_pct
from api.combat.combat_manager.ranged_ammo import check_ammo, spend_quiver_shot
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_RANGED, PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, worn_bonuses,
)
from api.npc.combat_npc_defs import ranged_defence_bonus
from api.player_output.output import (
    _area_sound_at, _play_npc_anim, _play_player_anim, _send_proj_anim, _synth_sound,
)
from api.stats.stats import STAT_RANGED, add_ranged_xp
from content.combat.enchanted_bolts import roll_bolt_effect
from engine.game.npc_world import npc_effective_level
from engine.game.proj_types import ProjAnimType


@dataclass(frozen=True)
class CrossbowSpecial:
    sequence: int
    projectile: int
    trajectory: ProjAnimType
    sound: int
    sound_radius: int | None = None
    sound_delay: int = 0
    bolt_chance: float = 1.0
    guaranteed_on_accuracy: bool = False

    @staticmethod
    def can_attack(server, equipment, session, weapon):
        return check_ammo(equipment, session, weapon[0], session.worn[WEARPOS_QUIVER])

    def attack(self, server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy_after):
        weapon_id = weapon[0]
        ammo_id = session.worn[WEARPOS_QUIVER][0]
        # CombatFactory.getMethod keeps the fired ammo in Combat. The
        # ordinary combat roll also retains its equipped bonuses when
        # decrementAmmo clears the quiver in the special's start().
        bonuses = worn_bonuses(equipment, session)
        style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
        state.action_delay = tick + max(1, equipment.weapon_fx(weapon_id).speed - (style.name == "rapid"))

        session.varps.set_varp(refs.varps.sa_energy, energy_after)
        _play_player_anim(session, state, self.sequence, ANIM_PRIO_ATTACK)
        if self.sound_radius is None:
            _synth_sound(session, self.sound)
        else:
            _area_sound_at(session, self.sound, self.sound_radius, delay=self.sound_delay)
        _send_proj_anim(session, self.projectile, self.trajectory, 75,
                        -(session.player_index + 1), session.cur_x, session.cur_z,
                        npc.index + 1, npc.cur_x, npc.cur_z, npc.level)
        spend_quiver_shot(session, npc, WEARPOS_QUIVER)

        max_hit = getattr(npc_combat, "_pvn_ranged_max_hit", None)
        accuracy = getattr(npc_combat, "_pvn_ranged_accuracy", None)
        if max_hit is not None and accuracy is not None:
            maximum = max_hit.get_max_hit(session, npc, style.attack_type, style.name, bonuses=bonuses)
            accurate = accuracy.roll_ranged_accuracy(
                session, npc, style.attack_type, style.name,
                special_multiplier=spec.accuracy_mult, bonuses=bonuses)
        else:
            ranged = session.stats[STAT_RANGED][0]
            maximum = player_ranged_max_hit(
                ranged, style.name, bonuses[PARAM_RANGED_STRENGTH], ranged_strength_prayer_pct(session))
            attack_roll = player_ranged_attack_roll(
                ranged, style.name, bonuses[PARAM_ATTACK_RANGED], ranged_attack_prayer_pct(session))
            defs = npc_combat.get(npc.type_id)
            defence_roll = npc_defence_roll(
                npc_effective_level(npc, defs, "defence"), ranged_defence_bonus(defs, style.attack_type))
            accurate = random.random() < hit_chance(int(attack_roll * spec.accuracy_mult), defence_roll)
        damage = random.randint(0, maximum) if accurate else 0
        bolt = roll_bolt_effect(equipment, npc_combat, session, npc, weapon_id,
                               ammo_id, maximum, accurate, damage, self.bolt_chance,
                               guaranteed_on_accuracy=self.guaranteed_on_accuracy)
        damage = min(bolt.damage, npc.hp)
        add_ranged_xp(session, style.name, damage)

        def on_land(player, state, target, applied, tick):
            if not target.dead:
                block = npc_combat.get(target.type_id).block_anim
                if block >= 0:
                    _play_npc_anim(state, target, block, ANIM_PRIO_DEFEND)
            if bolt.on_land is not None:
                bolt.on_land(player, state, target, applied, tick)

        # The same-plane special hits use two ticks plus NPC processing order.
        hit_delay = 3
        state.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=hit_delay,
            hit_type=HitType.RANGED, source_index=session.player_index,
            on_land=on_land, poison_severity=bolt.poison_severity,
            target_life=(npc, npc.spawn_generation),
        ))
        npc.retaliate_queue.append((session.player_index, tick + hit_delay))
        state.engaged_npcs.add(npc.index)
        npc.aggressive_player = session.player_index
        npc.last_combat = max(npc.last_combat, tick)
        return True
