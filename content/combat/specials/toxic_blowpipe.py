"""Toxic Siphon from ToxicBlowpipe.SpecialAttack.js and ToxicBlowpipe.plugin.js."""

from api.config import refs
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin, WeaponHooks
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.player_output.output import _synth_sound
from engine.game.proj_types import ProjAnimType
from engine.game.projectile import create_projectile


def can_attack(server, equipment, session, weapon):
    return check_ammo(equipment, session, weapon[0], weapon)


def attack(server, equipment, npc_combat, session, st, npc, spec, weapon, tick, energy_after):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
    return swing_ranged(equipment, npc_combat, session, st, npc, tick,
                        equip_ctx=equip_ctx, special=spec, energy_after=energy_after)


def dart_shot(session, npc, travel):
    # ToxicBlowpipeCombatMethod uses fixed flight cycles and the default arc.
    cfg = ProjAnimType(start_height=160, end_height=140, delay=40, angle=16,
                       length_adjustment=0, progress=64, step_multiplier=0)
    return create_projectile(session, npc, cfg, spotanim=travel, end_time=60)


def play_sounds_and_drain(session, spec, energy_after):
    _synth_sound(session, 2696)
    _synth_sound(session, spec.attack_synth_id, delay=32)
    session.varps.set_varp(refs.varps.sa_energy, energy_after)


def impact_effect(damage):
    # TSPS remembers uncapped damage before the target's remaining HP is applied.
    heal = damage // 2
    if heal <= 0:
        return None

    def on_land(session, _state, _npc, _applied, _tick):
        from content.consumables.consumables import _heal
        _heal(session, heal)

    return on_land


SPECIAL = CombatSpecial(
    id="toxic_blowpipe",
    item_ids=(12926, 28688),
    energy_tenths=500,
    profile=SpecType(name="Toxic Siphon", accuracy_mult=2.0, damage_mult=1.5,
                     seq_id=876, attack_synth_id=800),
    can_attack=can_attack,
    attack=attack,
)


class ToxicBlowpipeSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
    hooks = WeaponHooks(projectile=dart_shot, launch_sound=play_sounds_and_drain,
                        ranged_impact=impact_effect)
