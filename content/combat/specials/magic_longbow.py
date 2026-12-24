"""Powershot from TSPS MagicLongbow.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_manager.ranged_ammo import check_ammo, spend_quiver_shot
from api.combat.combat_position import edge_distance
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER
from api.combat.combat_weapon.weapon_attack_animations import weapon_interface
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.method.impl.ranged_combat_method import (
    magic_bow_max_hit, queue_ranged_hits, roll_ranged_hits,
)
from api.combat.weapon_profile import ranged_profile
from api.player_output.output import (
    _broadcast_proj_anim, _play_player_anim, _send_player_spotanim, _synth_sound,
)
from engine.game.proj_types import ProjAnimType, proj_end_time
from engine.game.projectile import create_projectile, tile_distance

SPECIAL_NAME = "Powershot"
MAGIC_COMP_BOW = 10284
PROJECTILE = ProjAnimType(start_height=163, end_height=146, delay=41, angle=15,
                          length_adjustment=5, progress=11, step_multiplier=5)


def can_attack(server, equipment, session, weapon):
    return check_ammo(equipment, session, weapon[0], session.worn[WEARPOS_QUIVER])


def attack(server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy_after):
    weapon_id = weapon[0]
    style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
    base = max(1, equipment.weapon_fx(weapon_id).speed - (style.name == "rapid"))
    session.action_delay = tick + base + (weapon_id == MAGIC_COMP_BOW)
    session.varps.set_varp(refs.varps.sa_energy, energy_after)
    animation = equipment.weapon_attack_animation(weapon_id, style.child, "range", against_npc=True)
    _play_player_anim(session, state, animation, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, spec.player_spotanim_id, height=96, slot=1)
    distance = edge_distance(session, npc)
    projectile = create_projectile(session, npc, PROJECTILE, spotanim=spec.projectile_spotanim_id,
                                   end_time=proj_end_time(PROJECTILE, distance))
    _broadcast_proj_anim(session, projectile, target=npc)
    _synth_sound(session, spec.attack_synth_id)

    # Floor recovery uses the target edge. The hit uses the actor tile.
    profile = ranged_profile(weapon_id, weapon_interface(weapon_id))
    shot = profile.shots[0]
    spend_quiver_shot(session, npc, WEARPOS_QUIVER, tick + shot.hit_delay(distance) + 1)
    delay = shot.hit_delay(tile_distance(session.cur_x, session.cur_z, npc.cur_x, npc.cur_z)) + 1
    defs = npc_combat.get(npc.type_id)
    rolled = roll_ranged_hits(equipment, npc_combat, session, npc, defs, style, spec,
                              max_hit_override=magic_bow_max_hit(equipment, session))
    queue_ranged_hits(session, state, npc, defs, style, tick, rolled, (delay,))
    return True


SPECIAL = CombatSpecial(
    id="magic_longbow",
    item_ids=(859, 10284),
    profile=SpecType(
        name=SPECIAL_NAME,
        accuracy_mult=-1,
        effects=("guaranteed_hit",),
        player_spotanim_id=250,
        projectile_spotanim_id=249,
        attack_synth_id=2536,
    ),
    energy_tenths=350,
    can_attack=can_attack,
    attack=attack,
)


class MagicLongbowSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
