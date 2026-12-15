"""Projectile timing and hit rolls for player ranged attacks."""

import random

from api.combat.combat_commons import ANIM_PRIO_DEFEND, HitType, PendingHit
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_defence_roll, player_ranged_attack_roll, player_ranged_max_hit,
)
from api.combat.combat_formulas.prayer_bonuses import ranged_attack_prayer_pct, ranged_strength_prayer_pct
from api.combat.combat_weapon.combat_equipment import PARAM_ATTACK_RANGED, PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, worn_bonuses
from api.combat.ranged.ranged_data import AMMUNITION, ammunition_base_id
from api.npc.combat_npc_defs import ranged_defence_bonus
from api.player_output.output import _play_npc_anim
from api.stats.stats import STAT_RANGED, add_ranged_xp
from engine.game.npc_world import npc_effective_level
from engine.game.projectile import create_projectile
from engine.game.proj_types import ProjAnim


def start_graphic(ammo_id, launch):
    ammunition = AMMUNITION.get(ammunition_base_id(ammo_id))
    if ammunition is not None and ammunition.double_launch_graphic is not None:
        return ammunition.double_launch_graphic
    return launch


def ranged_launches(source, target, profiles, travel, distance, hit_distance, *,
                    pipe_special=False):
    """Yield flight packets and their hit delays, including NPC processing."""
    if not pipe_special:
        for profile in profiles:
            landing_ticks = profile.hit_delay(hit_distance)
            yield create_projectile(
                source, target, profile.projectile, spotanim=travel,
                end_time=profile.projectile_end(distance, landing_ticks),
            ), landing_ticks + 1
        return

    profile = profiles[0]
    cfg = profile.projectile._replace(start_height=160, end_height=140, delay=40)
    end_time = 60
    hit_delay = profile.hit_delay(hit_distance) + 1
    yield ProjAnim.from_type(
        cfg, spotanim=travel, end_time=end_time, source_index=-(source.player_index + 1),
        target_index=target.index + 1,
        start_coord=(target.level, source.cur_x, source.cur_z),
        end_coord=(target.level, target.cur_x, target.cur_z),
    ), hit_delay


def magic_bow_max_hit(equipment, session):
    # TSPS calculates this from the equipped ammunition when PendingHit rolls,
    # after start has paid for the arrows.
    ammo = session.worn[WEARPOS_QUIVER]
    strength = equipment.param(ammo[0], PARAM_RANGED_STRENGTH) if ammo else 0
    level = session.stats[STAT_RANGED][0]
    return max(0, (320 + (level + 10) * (strength + 64)) // 640)


def roll_ranged_hits(equipment, npc_combat, session, npc, defs, style, spec=None, hits=1, *,
                     bonuses=None, max_hit_override=None, damage_ratio=(1, 1)):
    """Roll each projectile independently with the weapon method's damage modifiers."""
    acc_mult = (spec.accuracy_mult or 1.0) if spec is not None else 1.0
    dmg_mult = (spec.damage_mult or 1.0) if spec is not None else 1.0
    guaranteed = acc_mult == -1
    accuracy = getattr(npc_combat, "_pvn_ranged_accuracy", None)
    max_hit_service = getattr(npc_combat, "_pvn_ranged_max_hit", None)
    rstyle = style.name
    attack_type = style.attack_type

    if bonuses is None:
        bonuses = worn_bonuses(equipment, session)
    if max_hit_override is not None:
        max_hit = max_hit_override
    elif max_hit_service is not None:
        max_hit = max_hit_service.get_max_hit(
            session, npc, attack_type, rstyle, special_multiplier=dmg_mult, bonuses=bonuses,
        )
    else:
        max_hit = int(player_ranged_max_hit(
            session.stats[STAT_RANGED][0], rstyle,
            bonuses[PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session)) * dmg_mult)

    numerator, denominator = damage_ratio
    max_hit = max_hit * numerator // denominator
    rolled = []
    for _ in range(hits):
        if guaranteed:
            hit = True
        elif accuracy is not None:
            hit = accuracy.roll_ranged_accuracy(
                session, npc, attack_type, rstyle,
                special_multiplier=acc_mult, bonuses=bonuses)
        else:
            atk_roll = int(player_ranged_attack_roll(
                session.stats[STAT_RANGED][0], rstyle,
                bonuses[PARAM_ATTACK_RANGED],
                ranged_attack_prayer_pct(session)) * acc_mult)
            def_roll = npc_defence_roll(
                npc_effective_level(npc, defs, "defence"),
                ranged_defence_bonus(defs, attack_type))
            hit = random.random() < hit_chance(atk_roll, def_roll)
        if hit:
            damage = random.randint(0, max_hit)
            if spec is not None and spec.min_hit is not None and damage < spec.min_hit:
                damage = spec.min_hit
        else:
            damage = 0
        rolled.append(damage)
    return rolled


def queue_ranged_hits(session, state, npc, defs, style, tick, rolled, delays):
    """Queue a hit per projectile and bind it to the NPC life that was fired on."""

    def block(_player, combat, target, _applied, _tick):
        if not target.dead and target.hp > 0 and defs.block_anim >= 0:
            _play_npc_anim(combat, target, defs.block_anim, ANIM_PRIO_DEFEND)

    for roll, delay in zip(rolled, delays):
        damage = min(roll, npc.hp)
        add_ranged_xp(session, style.name, damage)
        state.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=delay,
            hit_type=HitType.RANGED, source_index=session.player_index,
            on_land=block, target_life=(npc, npc.spawn_generation),
        ))
    npc.retaliate_queue.append((session.player_index, tick + delays[0]))
    state.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
