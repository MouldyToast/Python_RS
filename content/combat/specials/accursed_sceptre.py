"""Condemn from TSPS AccursedSceptre.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin, WeaponHooks
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.combat_commons import ANIM_PRIO_ATTACK, AttackStyle, MagicAttackStyle, SYNTH_SPELLFAIL
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.stats.stats import add_magic_defensive_xp, add_magic_xp
from content.items.accursed_sceptre import ACCURSED, ACCURSED_A, NO_ETHER
from engine.game.npc_world import drain_npc_level, npc_effective_level
from engine.game.proj_types import SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT


def style_of(session, equipment, weapon_id):
    style = get_attack_style(session, equipment)
    if weapon_id == ACCURSED_A and style is AttackStyle.DefensiveMelee:
        return MagicAttackStyle.Longrange
    return MagicAttackStyle.from_style(style) or MagicAttackStyle.Accurate


def attack_distance(session, equipment, weapon_id):
    return 9 if style_of(session, equipment, weapon_id) is MagicAttackStyle.Longrange else 7


def condemn(target, defs):
    for stat in ("defence", "magic"):
        base = getattr(defs, stat)
        current = npc_effective_level(target, defs, stat)
        amount = base * 15 // 100
        drain_npc_level(target, defs, stat, max(0, min(amount, current - (base - amount))))


def can_attack(server, equipment, session, weapon):
    staff = server.weapon_registry.get_magic(ACCURSED)
    if staff is not None and staff.charges_of(weapon) > 0:
        return True
    mes(session, NO_ETHER)
    server.weapon_attack_manager.stop_combat(session)
    return False


def attack(server, equipment, npc_combat, session, state, target, spec, weapon, tick, energy):
    staff = server.weapon_registry.get_magic(ACCURSED)
    remaining = staff.charges_of(weapon)
    session.varps.set_varp(refs.varps.sa_energy, energy)
    staff.use_charge(session, weapon, remaining)
    staff.manager.set_next_attack_delay(state, tick, staff.attack_speed)
    distance, end = staff.start_cast(session, target, play_sound=False)
    _play_player_anim(session, state, spec.seq_id, ANIM_PRIO_ATTACK)

    style = style_of(session, equipment, weapon[0])
    accurate = staff.roll_accuracy(session, target, style, special=True)
    damage = 0
    if accurate:
        rolled, _ = staff.roll_accurate_hit(session, target, staff.base_max_hit(session), special=True)
        damage = min(target.hp, rolled)
        award_xp = add_magic_defensive_xp if style is MagicAttackStyle.Longrange else add_magic_xp
        award_xp(session, damage)

    def landed(caster, _state, npc, _damage, _tick):
        if accurate:
            condemn(npc, npc_combat.get(npc.type_id))
        else:
            _send_npc_spotanim(caster, npc.slot_id, SPOT_FAILEDSPELL_IMPACT, height=SPOT_IMPACT_HEIGHT)
            _synth_sound(caster, SYNTH_SPELLFAIL)

    staff.manager.queue_magic_hit(
        session, state, target, damage, end, staff.hit_delay(distance, end), tick=tick,
        on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate,
    )
    return staff.manager.continue_combat(session)


SPECIAL = CombatSpecial(
    id="accursed_sceptre",
    item_ids=(ACCURSED, ACCURSED_A),
    profile=SpecType(
        name="Condemn", accuracy_mult=1.5, damage_mult=1.5,
        effects=("stat_drain",), seq_id=9961,
    ),
    energy_tenths=500,
    can_attack=can_attack,
    attack=attack,
)


class AccursedSceptreSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
    hooks = WeaponHooks(special_range=attack_distance)
