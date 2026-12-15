"""The ammo-free magic special from EclipseAtlatl.SpecialAttack.js."""

import random

from api.config import refs
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin, WeaponHooks
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.combat_commons import ANIM_PRIO_ATTACK, HitType, PendingHit
from api.player_output.output import _msg, _play_player_anim, _send_npc_spotanim, _send_player_spotanim
from api.stats.stats import add_magic_xp
from content.items.eclipse_atlatl import has_full_set


def can_attack(server, equipment, session, weapon):
    if has_full_set(session):
        return True
    _msg(session, "You must wear the full Eclipse Moon armour set to use this special attack.")
    return False


def attack(server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy_after):
    weapon_id = weapon[0]
    consumed = min(50, server.combat_system.burns.consume(npc))
    session.varps.set_varp(refs.varps.sa_energy, energy_after)
    _play_player_anim(session, state, spec.seq_id, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, spec.player_spotanim_id)
    style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode)).name
    state.action_delay = tick + equipment.weapon_fx(weapon_id).speed - (style == "rapid")

    accuracy = server.weapon_attack_manager
    if accuracy.roll_staff_accuracy(session, npc, multiplier=spec.accuracy_mult):
        maximum = npc_combat._pvn_ranged_max_hit.compute_base_max_hit(session, style)
        damage = min(npc.hp, random.randint(consumed // 2, maximum + consumed))
        add_magic_xp(session, damage)
        def on_land(attacker, _state, target, _damage, _tick):
            _send_npc_spotanim(attacker, target.index, spec.target_spotanim_id)

        state.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=1, hit_type=HitType.MAGIC,
            source_index=session.player_index, on_land=on_land,
            target_life=(npc, npc.spawn_generation)))
    npc.retaliate_queue.append((session.player_index, tick + 1))
    state.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    return True


SPECIAL = CombatSpecial(
    id="eclipse_atlatl",
    item_ids=(29000, 29851),
    profile=SpecType(
        name="Eclipse", accuracy_mult=1.5, effects=("consume_burn",),
        seq_id=11060, player_spotanim_id=2797, target_spotanim_id=2798,
    ),
    energy_tenths=500,
    can_attack=can_attack,
    attack=attack,
)


class EclipseAtlatlSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
    hooks = WeaponHooks(special_range=lambda session, equipment, item: 1)
