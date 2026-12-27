__all__ = [
    "apply_pending_hits",
    "land_hit",
]

import logging

from engine.game.npc_activity import mark_pending
from engine.game.npc_display import show_headbar, show_hitmark

from engine.world import current_world, same_area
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
    world = server.npc_world
    remaining = []
    for hit in st.pending_hits:
        hit.delay -= 1
        if hit.delay > 0:
            remaining.append(hit)
            continue
        npc = world.get(hit.target_index)
        if npc is None or npc.dead or not hit.targets(npc) or not same_area(session, npc):
            continue
        if hit.defend_on_impact and npc.hp > hit.damage:
            block_anim = npc_combat.get(npc.type_id).block_anim
            if block_anim >= 0:
                _play_npc_anim(st, npc, block_anim, ANIM_PRIO_DEFEND)
        if hit.blocked_on_launch is not None:
            rolls = (0,) if hit.splash else (hit.damage, *hit.extra_splats)
            splats = _land_splats(npc_combat, seq_durations, session, st, npc, rolls,
                                  blocked=hit.blocked_on_launch)
        elif hit.splash:
            splats = (0,)
        elif hit.extra_splats:
            splats = _land_splats(npc_combat, seq_durations, session, st, npc,
                                  (hit.damage, *hit.extra_splats))
        else:
            splats = (land_hit(npc_combat, seq_durations, session, st, npc, hit.damage),)
        applied = sum(splats)
        if toxins is not None and hit.venomous and applied > 0 and not npc.dead:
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


def land_hit(npc_combat, seq_durations, session, st, npc, damage, *, toxin_hitmark=None):
    return _land_splats(npc_combat, seq_durations, session, st, npc, (damage,),
                        toxin_hitmark=toxin_hitmark)[0]


def _land_splats(npc_combat, seq_durations, session, st, npc, rolls, *, toxin_hitmark=None, blocked=None):
    """Apply every splat of one PendingHit before running its after-hit effects."""
    if session is not None and not same_area(session, npc):
        return [0] * len(rolls)
    mark_pending(npc)
    _ensure_npc_hp(npc_combat, npc)
    encounter = current_world().encounters.current(npc)
    applied = []
    for damage in rolls:
        if toxin_hitmark is None and getattr(session, "god_mode", False):
            damage = npc.hp
        elif encounter is not None:
            immune = encounter.invulnerable if blocked is None else blocked
            damage = 0 if immune else int(damage * encounter.damage_scale)
        damage = min(damage, npc.hp)
        npc.hp -= damage
        applied.append(damage)
        splat = (toxin_hitmark or HITMARK_REGULAR_DAMAGE) if damage > 0 else HITMARK_ZERO_DAMAGE
        show_hitmark(npc, splat, damage)
    from api.instances.instance_manager import get_instance_manager
    _inst_mgr = get_instance_manager()
    if toxin_hitmark is None and session is not None:
        targeting = getattr(npc, "targeting", None)
        if targeting is not None:
            st.remember_npc(npc)
            targeting.attackers.add(st.identity)
        if _inst_mgr is not None:
            _inst_mgr.record_damage(npc, session, sum(applied))
    fill = npc.hp * HEADBAR_SEGMENTS // npc.max_hp
    show_headbar(npc, HEADBAR_HEALTH_30, fill)
    defs = npc_combat.get(npc.type_id)

    if npc.hp <= 0:
        start_death(seq_durations, session, st, npc, defs)
    elif toxin_hitmark is None and session is not None:
        _synth_sound(session, defs.defend_sound)
    return tuple(applied)
