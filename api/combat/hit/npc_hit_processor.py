"""
npc_hit_processor.py - player→NPC hits landing (rsmod
api/npc/hit/processor: StandardNpcHitProcessor.kt).

Extracted from combat_pvn.py (combat decomposition, Extraction 3):
apply_pending_hits + land_hit (underscore dropped - public API).

NPC main decrements queued hits before NPC swings. Melee damage
lands one tick after the swing. Damage application, hitsplat, headbar, and
the instance damage attribution all happen in land_hit - the single
damage-application point for player→NPC combat.

Cross-group calls:
  land_hit → start_death (api.combat.death.npc_death) when hp hits 0.
"""

__all__ = [
    "apply_pending_hits",
    "land_hit",
]

import logging

from api.combat.combat_commons import (
    ANIM_PRIO_DEFEND, HEADBAR_HEALTH_30, HEADBAR_SEGMENTS, HITMARK_REGULAR_DAMAGE,
    HITMARK_ZERO_DAMAGE,
)
from api.combat.death.npc_death import start_death
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import _play_npc_anim, _synth_sound

logger = logging.getLogger("rsprox.combat")


def apply_pending_hits(server, npc_combat, seq_durations,
                       session, st, tick=0, *, toxins=None):
    """Tick down pending hits; land when delay reaches 0.

    on_land sitting: a hit's on_land callback (landing-time effects -
    freeze / drain / heal) fires AFTER land_hit with the APPLIED
    damage (the roll capped to the hp the target had at landing).
    Fizzled hits never fire it, so effects can't touch a target that
    died or despawned before the hit arrived."""
    world = server.npc_world
    encounters = getattr(server, "encounter_registry", None)
    remaining = []
    for hit in st.pending_hits:
        hit.delay -= 1
        if hit.delay > 0:
            remaining.append(hit)
            continue
        npc = world.get(hit.target_index)
        if npc is None or npc.dead:
            continue                # target despawned/dying - hit fizzles
        if hit.target_life is not None:
            fired_at, generation = hit.target_life
            if npc is not fired_at or npc.spawn_generation != generation:
                continue
        if hit.defend_on_impact and npc.hp > hit.damage:
            block_anim = npc_combat.get(npc.type_id).block_anim
            if block_anim >= 0:
                _play_npc_anim(st, npc, block_anim, ANIM_PRIO_DEFEND)
        if hit.splash:
            splats = (0,)
        elif hit.extra_splats:
            splats = _land_splats(npc_combat, seq_durations, session, st, npc,
                                  (hit.damage, *hit.extra_splats), encounters=encounters)
        else:
            splats = (land_hit(npc_combat, seq_durations, session, st, npc, hit.damage, encounters=encounters),)
        applied = sum(splats)
        if toxins is not None and hit.venom_target is not None and applied > 0 and not npc.dead:
            fired_at, generation = hit.venom_target
            if npc is fired_at and npc.spawn_generation == generation:
                toxins.try_blowpipe_venom(npc, session, tick)
        if toxins is not None and hit.poison_severity:
            toxins.apply(npc, session, tick, hit.poison_severity)
        if hit.on_land is not None:
            # Exception-safe: a broken effect callback must not stop
            # the remaining hits from landing (same rationale as the
            # publish_unbound try/except).
            try:
                hit.on_land(session, st, npc, applied, tick)
            except Exception:
                logger.exception(f"on_land callback failed "
                                 f"(npc {npc.index})")
        if hit.on_splats_land is not None:
            try:
                hit.on_splats_land(session, npc, splats)
            except Exception:
                logger.exception("on_splats_land callback failed (npc %s)", npc.index)
    st.pending_hits = remaining


def land_hit(npc_combat, seq_durations, session, st, npc, damage, *, encounters, toxin_hitmark=None):
    """Damage application + hitsplat + headbar + defend sound.
    rsmod StandardNpcHitProcessor: splat 16 for damage, 12 for a
    zero (miss); headbar fill computed AFTER damage; the defend
    SOUND plays here at landing (playDefendSound), but the defend
    ANIM played back at swing time (PlayerAttackManager.
    queueMeleeHit -> combatPlayDefendAnim) - see combat_pvn._swing."""
    return _land_splats(npc_combat, seq_durations, session, st, npc, (damage,),
                        encounters=encounters, toxin_hitmark=toxin_hitmark)[0]


def _land_splats(npc_combat, seq_durations, session, st, npc, rolls, *, encounters, toxin_hitmark=None):
    """Apply every splat of one PendingHit before running its after-hit effects."""
    _ensure_npc_hp(npc_combat, npc)
    encounter = encounters.current(npc) if encounters is not None else None
    applied = []
    for damage in rolls:
        if toxin_hitmark is None and getattr(session, "god_mode", False):
            damage = npc.hp
        elif encounter is not None:
            damage = 0 if encounter.invulnerable else int(damage * encounter.damage_scale)
        damage = min(damage, npc.hp)
        npc.hp -= damage
        applied.append(damage)
        splat = (toxin_hitmark or HITMARK_REGULAR_DAMAGE) if damage > 0 else HITMARK_ZERO_DAMAGE
        # The NPC_INFO hitsplat value is a Smart1or2, even on high-HP targets.
        npc.hitsplats.append((splat, min(damage, 0x7FFF), 0))
    # Instance damage attribution (Wave 4) - no-op unless the NPC
    # belongs to an instance session.
    from api.instances.instance_manager import get_instance_manager
    _inst_mgr = get_instance_manager()
    if _inst_mgr is not None and toxin_hitmark is None and session is not None:
        _inst_mgr.record_damage(npc, session, sum(applied))
    fill = npc.hp * HEADBAR_SEGMENTS // npc.max_hp
    npc.headbar = (HEADBAR_HEALTH_30, fill)
    defs = npc_combat.get(npc.type_id)

    if npc.hp <= 0:
        start_death(npc_combat, seq_durations, session, st, npc, defs, encounters)
    elif toxin_hitmark is None and session is not None:
        _synth_sound(session, defs.defend_sound)
    return tuple(applied)
