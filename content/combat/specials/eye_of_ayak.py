"""Soul Rend from TSPS EyeOfAyak.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
from api.npc.combat_npc_defs import magic_defence_bonus
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _send_player_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.stats.stats import add_magic_defensive_xp, add_magic_xp
from content.items.eye_of_ayak import CHARGED

SPECIAL_NAME = "Soul Rend"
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


def attack(server, equipment, npc_combat, session, state, target, weapon, tick, energy):
    staff = server.weapon_registry.get_magic(CHARGED)
    remaining = staff.charges_of(weapon)
    if remaining <= 0:
        mes(session, staff.no_charges_message)
        staff.manager.stop_combat(session)
        return False

    session.varps.set_varp(refs.varps.sa_energy, energy)
    staff.use_charge(session, weapon, remaining)
    staff.manager.set_next_attack_delay(state, tick, ATTACK_SPEED)
    _play_player_anim(session, state, 12394, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, 3364)
    _send_npc_spotanim(session, target.index, 3365)
    for sound, delay in SOUNDS:
        _synth_sound(session, sound, delay=delay)

    style = MagicAttackStyle.from_style(get_attack_style(session, equipment)) or MagicAttackStyle.Accurate
    accurate = staff.manager.roll_staff_accuracy(session, target, style, 2.0)
    damage = 0
    if accurate:
        rolled, _ = staff.roll_accurate_hit(session, target, staff.base_max_hit(session), 1.3)
        damage = min(target.hp, rolled)
        award_xp = add_magic_defensive_xp if style is MagicAttackStyle.Longrange else add_magic_xp
        award_xp(session, damage)

    def landed(caster, _state, npc, damage, _tick):
        if caster.hp <= 0:
            return
        _synth_sound(caster, staff.land_sound)
        if accurate:
            rend(npc, npc_combat.get(npc.type_id), damage)

    # CombatFactory adds the NPC-processing tick to the special's pending delay.
    staff.manager.queue_magic_hit(
        session, state, target, damage, 0, HIT_DELAY + 1, tick=tick,
        on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate, defend_on_impact=True,
    )
    return staff.manager.continue_combat(session)
