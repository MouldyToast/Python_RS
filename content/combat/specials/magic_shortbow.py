"""Snapshot from TSPS MagicShortbow.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MSG_NO_AMMO
from api.combat.combat_manager.ranged_ammo import check_ammo, spend_quiver_shot
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.method.impl.ranged_combat_method import magic_bow_max_hit, queue_ranged_hits, roll_ranged_hits
from api.player_output.output import (
    _broadcast_proj_anim, _msg, _play_player_anim, _send_player_spotanim, _synth_sound,
)
from engine.game.proj_types import ProjAnimType, proj_end_time
from engine.game.projectile import create_projectile, tile_distance


SPECIAL_NAME = "Snapshot"
PROJECTILES = tuple(
    ProjAnimType(start_height=163, end_height=146, delay=delay, angle=15,
                length_adjustment=adjustment, progress=11, step_multiplier=3)
    for delay, adjustment in ((20, 10), (50, 0))
)


def can_attack(server, equipment, session, weapon):
    ammo = session.worn[WEARPOS_QUIVER]
    if not check_ammo(equipment, session, weapon[0], ammo):
        return False
    if ammo is None or ammo[1] < len(PROJECTILES):
        _msg(session, MSG_NO_AMMO)
        return False
    return True


def attack(server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy_after):
    weapon_id = weapon[0]
    style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
    session.action_delay = tick + max(1, equipment.weapon_fx(weapon_id).speed - (style.name == "rapid")) + 1

    session.varps.set_varp(refs.varps.sa_energy, energy_after)
    _play_player_anim(session, state, spec.seq_id, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, spec.player_spotanim_id, height=92, delay=30, slot=1)
    _synth_sound(session, spec.attack_synth_id)

    distance = tile_distance(session.cur_x, session.cur_z, npc.cur_x, npc.cur_z)
    ends = [proj_end_time(shot, distance) for shot in PROJECTILES]
    for shot, end in zip(PROJECTILES, ends):
        projectile = create_projectile(session, npc, shot, spotanim=spec.projectile_spotanim_id, end_time=end)
        _broadcast_proj_anim(session, projectile, target=npc)
    spend_quiver_shot(session, npc, WEARPOS_QUIVER, amount=len(PROJECTILES))

    defs = npc_combat.get(npc.type_id)
    rolled = roll_ranged_hits(
        equipment, npc_combat, session, npc, defs, style, spec, len(PROJECTILES),
        max_hit_override=magic_bow_max_hit(equipment, session),
    )
    # Snapshot subtracts the NPC processing tick from PendingHit's delay;
    # CombatFactory adds it back, so the queued delay is exactly ceil(end / 30).
    delays = [(end + 29) // 30 for end in ends]
    queue_ranged_hits(session, state, npc, defs, style, tick, rolled, delays)
    return True


SPECIAL = CombatSpecial(
    id="magic_shortbow",
    item_ids=(861, 12788, 20558),
    profile=SpecType(
        name=SPECIAL_NAME,
        accuracy_mult=10 / 7,
        hit_count=2,
        effects=("double_hit",),
        seq_id=1074,
        player_spotanim_id=256,
        projectile_spotanim_id=249,
        attack_synth_id=2545,
    ),
    energy_tenths=550,
    energy_overrides=((12788, 500),),
    can_attack=can_attack,
    attack=attack,
)


class MagicShortbowSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
