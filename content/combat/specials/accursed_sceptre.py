"""Condemn from TSPS AccursedSceptre.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, AttackStyle, MagicAttackStyle, SYNTH_SPELLFAIL
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.stats.stats import add_magic_defensive_xp, add_magic_xp
from content.items.accursed_sceptre import ACCURSED, ACCURSED_A, NO_ETHER, charges
from engine.game.npc_world import drain_npc_level, npc_effective_level
from engine.game.proj_types import SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT

SPECIAL_NAME = "Condemn"
SPECIAL_ANIMATION = 9961
ITEM_IDS = {ACCURSED, ACCURSED_A}


def is_armed(session, weapon_id):
    return weapon_id in ITEM_IDS and bool(session.varps.get_varp(refs.varps.sa_attack))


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


def attack(server, equipment, npc_combat, session, state, target, weapon, tick, energy):
    staff = server.weapon_registry.get_magic(ACCURSED)
    remaining = charges(weapon)
    if remaining <= 0:
        mes(session, NO_ETHER)
        staff.manager.stop_combat(session)
        return False

    session.varps.set_varp(refs.varps.sa_energy, energy)
    staff.use_charge(session, weapon, remaining)
    staff.manager.set_next_attack_delay(state, tick, staff.attack_speed)
    distance, end = staff.start_cast(session, target, play_sound=False)
    _play_player_anim(session, state, SPECIAL_ANIMATION, ANIM_PRIO_ATTACK)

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
            _send_npc_spotanim(caster, npc.index, SPOT_FAILEDSPELL_IMPACT, height=SPOT_IMPACT_HEIGHT)
            _synth_sound(caster, SYNTH_SPELLFAIL)

    staff.manager.queue_magic_hit(
        session, state, target, damage, end, staff.hit_delay(distance, end), tick=tick,
        on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate,
    )
    return staff.manager.continue_combat(session)
