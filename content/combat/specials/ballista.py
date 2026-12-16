"""Concentrated Shot from TSPS Ballista.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_manager.ranged_ammo import check_ammo, spend_quiver_shot
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER, worn_bonuses
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.method.impl.ranged_combat_method import queue_ranged_hits, ranged_launches, roll_ranged_hits
from api.combat.weapon_profile import ranged_profile
from api.player_output.output import _broadcast_proj_anim, _play_player_anim, _send_npc_spotanim, _synth_sound
from engine.game.projectile import tile_distance


SPECIAL_NAME = "Concentrated Shot"


def can_attack(server, equipment, session, weapon):
    return check_ammo(equipment, session, weapon[0], session.worn[WEARPOS_QUIVER])


def attack(server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy_after):
    weapon_id = weapon[0]
    ammo = session.worn[WEARPOS_QUIVER]
    style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
    state.action_delay = tick + max(1, equipment.weapon_fx(weapon_id).speed - (style.name == "rapid"))
    bonuses = worn_bonuses(equipment, session)

    session.varps.set_varp(refs.varps.sa_energy, energy_after)
    _play_player_anim(session, state, spec.seq_id, ANIM_PRIO_ATTACK)
    _synth_sound(session, spec.attack_synth_id)

    shot = ranged_profile(weapon_id, "BALLISTA").shots[0]
    travel, _ = equipment.ammo_fx(ammo[0])
    # CombatPosition.projectileDistance measures between the actors' tiles.
    distance = tile_distance(session.cur_x, session.cur_z, npc.cur_x, npc.cur_z)
    projectile, delay = next(ranged_launches(
        session, npc, (shot,), shot.travel_graphic or travel or 205, distance, distance,
    ))
    _broadcast_proj_anim(session, projectile, target=npc)
    _send_npc_spotanim(session, npc.slot_id, spec.target_spotanim_id, height=177, delay=projectile.end_time)
    spend_quiver_shot(session, npc, WEARPOS_QUIVER)

    defs = npc_combat.get(npc.type_id)
    rolled = roll_ranged_hits(equipment, npc_combat, session, npc, defs, style, spec, 1, bonuses=bonuses)
    queue_ranged_hits(session, state, npc, defs, style, tick, rolled, (delay,))
    return True


SPECIAL = CombatSpecial(
    id="ballista",
    item_ids=(19478, 19481, 23630, 26712, 27188),
    profile=SpecType(
        name=SPECIAL_NAME,
        accuracy_mult=1.25,
        damage_mult=1.25,
        seq_id=7222,
        target_spotanim_id=344,
        attack_synth_id=2536,
    ),
    energy_tenths=650,
    can_attack=can_attack,
    attack=attack,
)


class BallistaSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
