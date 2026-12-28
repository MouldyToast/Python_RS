__all__ = [
    "apply_incoming_hits",
    "apply_typeless_hit",
]

from engine.world import same_area
import random

from api.combat.combat_commons.combat_effects import replace_active_prayers
from api.combat.combat_commons import defend_anim_data
from api.combat.combat_commons import (
    ANIM_PRIO_DEFEND, HEADBAR_HEALTH_30, HEADBAR_SEGMENTS, HITMARK_REGULAR_DAMAGE,
    HITMARK_ZERO_DAMAGE, HitType, PLAYER_HIT_SOUND_DELAY,
    SYNTH_HUMAN_BLOCK_1, SYNTH_HUMAN_HITS,
)
from api.combat.combat_formulas.prayer_bonuses import (
    VARBIT_PROTECT_MAGIC, VARBIT_PROTECT_MELEE, VARBIT_PROTECT_MISSILES,
)
from api.combat.death.player_death import player_death
from api.combat.hit.npc_hit_processor import land_hit
from api.config.refs import varbits
from api.player_output.output import _msg, _play_player_anim, _synth_sound
from api.stats.stats import STAT_HITPOINTS, STAT_PRAYER, base_level, heal_hitpoints, set_current_level
from api.combat.combat_weapon.special_attack_registry import registry_for
from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND

VARBIT_REDEMPTION = 4120

_PROTECT_VARBIT = {
    HitType.MELEE: VARBIT_PROTECT_MELEE,
    HitType.RANGED: VARBIT_PROTECT_MISSILES,
    HitType.MAGIC: VARBIT_PROTECT_MAGIC,
}


def _apply_damage(session, combat, damage, hitmark):
    combat.damage_taken += damage
    set_current_level(session, STAT_HITPOINTS, session.hp - damage)
    info = session.player_info_state
    info.pending_hitsplats.append((hitmark, damage, 0))
    info.pending_headbar = (HEADBAR_HEALTH_30, session.hp * HEADBAR_SEGMENTS // session.max_hp)


def apply_typeless_hit(session, damage, hitmark=HITMARK_REGULAR_DAMAGE):
    damage = min(damage, session.hp)
    if damage <= 0:
        return
    _apply_damage(session, session.combat, damage, hitmark)
    if session.hp == 0:
        player_death(session, session.combat)


def apply_incoming_hits(server, session, st, tick):
    if not st.incoming_hits:
        return
    world = server.npc_world
    remaining = []
    for hit in st.incoming_hits:
        if tick < hit.land_tick:
            remaining.append(hit)
            continue
        npc = hit.source
        if not same_area(session, npc) or world.get(npc.index) is not npc or npc.dead or npc.hp <= 0:
            continue
        # OpenRune melee checks the slot and type. Rolled projectile and
        # typeless damage can outlast a form change, but source effects cannot.
        same_type = hit.source_type == npc.type_id
        if hit.hit_type == HitType.MELEE and not same_type:
            continue
        same_source = same_type and hit.generation == getattr(npc, "spawn_generation", 0)
        if getattr(session, "private_area", None) is not None and hit.generation != npc.spawn_generation:
            continue
        protection = _PROTECT_VARBIT.get(hit.hit_type)
        damage = hit.damage
        protected = protection is not None and session.varps.get_varbit(protection)
        if hit.impact is not None:
            if (not same_source or npc.level != session.cur_level
                    or (npc.targeting is not None and not npc.targeting.contains(npc, session))):
                continue
            if protected:
                damage = damage * hit.impact.penetration // 100
        elif protected:
            damage = 0
        if getattr(session, "god_mode", False):
            damage = 0
        if damage > 0:
            shield = session.worn[WEARPOS_LEFTHAND]
            modifier = registry_for(server).effects(shield[0]).incoming_damage if shield else None
            if modifier:
                damage = modifier(session, damage)
            damage = min(damage, session.hp)
        if hit.impact is not None:
            block = defend_anim_data.player_block_anim(session)
            _play_player_anim(session, st, block, ANIM_PRIO_DEFEND)
            if hit.damage > 0 and hit.impact.on_hit is not None:
                hit.impact.on_hit(session, tick)
        _synth_sound(session,
                     random.choice(SYNTH_HUMAN_HITS) if damage > 0
                     else SYNTH_HUMAN_BLOCK_1,
                     delay=PLAYER_HIT_SOUND_DELAY)
        splat = HITMARK_REGULAR_DAMAGE if damage > 0 else HITMARK_ZERO_DAMAGE
        _apply_damage(session, st, damage, splat)
        if damage > 0 and session.varps.get_varbit(varbits.vengeance_rebound):
            session.varps.set_varbit(varbits.vengeance_rebound, 0)
            reflected = damage * 3 // 4
            if reflected and same_source:
                combat = server.combat_system
                land_hit(combat.npc_combat, combat.seq_durations, session, st, npc, reflected)
                _msg(session, "Taste vengeance!")
        if (damage > 0 and 0 < session.hp
                and session.hp * 10 < session.max_hp
                and session.varps.get_varbit(VARBIT_REDEMPTION)
                and session.stats[STAT_PRAYER][0] > 0):
            pis = session.player_info_state
            heal = base_level(session.stats, STAT_PRAYER) // 4
            set_current_level(session, STAT_PRAYER, 0)
            heal_hitpoints(session, heal)
            pis.pending_headbar = (
                HEADBAR_HEALTH_30,
                session.hp * HEADBAR_SEGMENTS // session.max_hp)
            replace_active_prayers(session)
            _msg(session, "Your Redemption prayer heals you.")
        if damage > 0 and session.hp > 0 and same_source:
            from api.mechanics.toxins.player_poison import (
                try_poison_from_npc)
            try_poison_from_npc(server, session, npc, tick)
        if session.hp <= 0:
            player_death(session, st)
            remaining = []
            break
    st.incoming_hits = remaining
