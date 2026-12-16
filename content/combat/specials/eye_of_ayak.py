"""Soul Rend from TSPS EyeOfAyak.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
from api.npc.combat_npc_defs import magic_defence_bonus
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _send_player_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.stats.stats import add_magic_defensive_xp, add_magic_xp
from content.items.eye_of_ayak import CHARGED, EyeOfAyak

SOUNDS = ((10313, 21), (10322, 81), (10319, 108), (10311, 122))
ATTACK_SPEED = 5
HIT_DELAY = 5


def rend(target, defs, damage):
    if damage <= 0:
        return
    if target.soul_rend_base_magic_defence is None:
        target.soul_rend_base_magic_defence = magic_defence_bonus(defs, target)
    target.soul_rend_damage += damage
    target.defence_bonus_overrides["magic"] = max(0, target.soul_rend_base_magic_defence - target.soul_rend_damage)


def can_attack(server, equipment, session, weapon):
    staff = server.weapon_registry.get_magic(CHARGED)
    if staff is not None and staff.charges_of(weapon) > 0:
        return True
    mes(session, EyeOfAyak.no_charges_message)
    server.weapon_attack_manager.stop_combat(session)
    return False


def attack(server, equipment, npc_combat, session, state, target, spec, weapon, tick, energy):
    staff = server.weapon_registry.get_magic(CHARGED)
    remaining = staff.charges_of(weapon)
    session.varps.set_varp(refs.varps.sa_energy, energy)
    staff.use_charge(session, weapon, remaining)
    staff.manager.set_next_attack_delay(state, tick, ATTACK_SPEED)
    _play_player_anim(session, state, spec.seq_id, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, spec.player_spotanim_id)
    _send_npc_spotanim(session, target.slot_id, spec.target_spotanim_id)
    for sound, delay in SOUNDS:
        _synth_sound(session, sound, delay=delay)

    style = MagicAttackStyle.from_style(get_attack_style(session, equipment)) or MagicAttackStyle.Accurate
    accurate = staff.manager.roll_staff_accuracy(session, target, style, spec.accuracy_mult)
    damage = 0
    if accurate:
        rolled, _ = staff.roll_accurate_hit(session, target, staff.base_max_hit(session), spec.damage_mult)
        damage = min(target.hp, rolled)
        award_xp = add_magic_defensive_xp if style is MagicAttackStyle.Longrange else add_magic_xp
        award_xp(session, damage)

    def landed(caster, _state, npc, damage, _tick):
        if caster.hp <= 0:
            return
        _synth_sound(caster, spec.impact_synth_id)
        if accurate:
            rend(npc, npc_combat.get(npc.type_id), damage)

    # CombatFactory adds the NPC-processing tick to the special's pending delay.
    staff.manager.queue_magic_hit(
        session, state, target, damage, 0, HIT_DELAY + 1, tick=tick,
        on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate, defend_on_impact=True,
    )
    return staff.manager.continue_combat(session)


SPECIAL = CombatSpecial(
    id="eye_of_ayak",
    item_ids=(CHARGED,),
    profile=SpecType(
        name="Soul Rend", accuracy_mult=2.0, damage_mult=1.3,
        effects=("magic_defence_drain",), seq_id=12394,
        player_spotanim_id=3364, target_spotanim_id=3365,
        impact_synth_id=EyeOfAyak.land_sound,
    ),
    energy_tenths=500,
    can_attack=can_attack,
    attack=attack,
)


class EyeOfAyakSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
