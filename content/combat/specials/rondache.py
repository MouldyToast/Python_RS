"""Shield Slam from TSPS Rondache.SpecialAttack.js."""

from random import randint

from api.config import refs
from api.areas.multiway import in_multiway
from api.combat.combat_commons import ANIM_PRIO_ATTACK, COMBAT_ACTIVECOMBAT_DELAY, PendingHit
from api.combat.combat_formulas.combat_formulas import melee_attack_roll, npc_defence_roll
from api.combat.combat_formulas.prayer_bonuses import melee_attack_prayer_pct
from api.combat.combat_weapon.combat_equipment import PARAM_ATTACK_CRUSH, WEARPOS_RIGHTHAND, worn_bonuses
from api.player_output.output import _msg, _play_player_anim, _send_player_spotanim
from api.stats.stats import STAT_ATTACK, add_combat_xp
from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from content.combat.effects.rondache import RONDACHE_IDS, apply_rondache, charges, set_charges, wears_rondache
from engine.game.npc_world import npc_effective_level
from engine.routefinder.reach_strategy import melee_reached

MIN_CHARGES = 10
ACCURACY_PER_CHARGE = 6
SHIELD_SLAM_SEQUENCE = 15108
SHIELD_SLAM_SPOTANIM = 4422


def activate(server, session):
    """Resolve the instant shield action and queue its hit for the next tick."""
    if not wears_rondache(session):
        return
    used = charges(session)
    if used < MIN_CHARGES:
        _msg(session, "Your rondache needs at least 10 charges to use Shield Slam.")
        return
    state = session.combat
    world = server.npc_world
    target = world.get(state.target_index) if state.target_index is not None else None
    if target is None:
        _msg(session, "You need a target to use Shield Slam.")
        return
    if state.dying_ticks >= 0 or target.dead or target.hp <= 0 or session.cur_level != target.level:
        return
    tick = server.tick
    if not in_multiway(session):
        if (state.aggressive_npc_index not in (-1, target.index)
                and state.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick):
            return
        if (target.aggressive_player not in (-1, session.player_index)
                and target.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick):
            return
    if not melee_reached(world.collision, session.cur_level, session.cur_x, session.cur_z, 1,
                         target.cur_x, target.cur_z, target.size):
        return

    combat = server.combat_system
    equipment = combat.equipment
    weapon = session.worn[WEARPOS_RIGHTHAND]
    weapon_id = weapon[0] if weapon else None
    _, style = equipment.stance_type_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
    crush_bonus = worn_bonuses(equipment, session)[PARAM_ATTACK_CRUSH] + ACCURACY_PER_CHARGE * used
    attack = melee_attack_roll(session.stats[STAT_ATTACK][0], style, crush_bonus, melee_attack_prayer_pct(session))
    defs = combat.npc_combat.get(target.type_id)
    defence = npc_defence_roll(npc_effective_level(target, defs, "defence"), defs.defence_bonus("crush"))
    damage = used + used * used // 100 if randint(0, max(0, attack)) > randint(0, max(0, defence)) else 0

    set_charges(session, 0)
    _play_player_anim(session, state, SHIELD_SLAM_SEQUENCE, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, SHIELD_SLAM_SPOTANIM)
    add_combat_xp(session, style, min(damage, target.hp))
    # Input runs before NPC main, which decrements pending delays this tick.
    state.pending_hits.append(PendingHit(
        target_index=target.index, damage=damage, delay=2, source_index=session.player_index,
        target_life=(target, target.spawn_generation),
    ))


class RondacheEffects(WeaponEffectPlugin):
    items = RONDACHE_IDS
    effects = WeaponEffects(incoming_damage=apply_rondache, offhand_special=activate)
