"""Shared execution helpers for data-driven melee and ranged specials.

Shared definitions supply static profiles and animation overrides; content
owns special-specific activation/effects. These helpers preserve the existing hit, XP, projectile,
and retaliation order; the content dispatcher chooses when to call them.
"""
import logging
import random

from api.config import refs
from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, HitType, MSG_NO_AMMO,
    PendingHit,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_CRUSH, PARAM_ATTACK_SLASH,
    PARAM_ATTACK_STAB, PARAM_MELEE_STRENGTH,
    WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim, _send_proj_anim,
    _send_player_spotanim, _send_npc_spotanim, _synth_sound,
)
from api.stats.stats import (
    STAT_ATTACK, STAT_STRENGTH, add_combat_xp, add_ranged_xp,
)
from engine.game.proj_types import (
    PROJ_BY_NAME, SPOT_LAUNCH_HEIGHT, proj_end_time, proj_hit_delay,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, melee_attack_roll, melee_max_hit, npc_defence_roll,
)
from api.combat.combat_formulas.prayer_bonuses import (
    melee_attack_prayer_pct, melee_strength_prayer_pct,
)
from api.combat.combat_manager.ranged_ammo import check_ammo, consume_ammo
from api.combat.method.impl.ranged_combat_method import roll_ranged_hits
from api.combat.combat_weapon.special_attack_registry import get_special_animation_overrides
from content.combat.specials.dragon_halberd import sweep_spotanim

logger = logging.getLogger("rsprox.combat.spec")

# ─── Attack type lookup (same as _swing in combat_pvn.py) ──────────────
_ATYPE_PARAM = {
    "stab":  PARAM_ATTACK_STAB,
    "slash": PARAM_ATTACK_SLASH,
    "crush": PARAM_ATTACK_CRUSH,
}



# ═══════════════════════════════════════════════════════════════════════
# Generic melee spec pipeline — handles any spec with multipliers + anims.
# ═══════════════════════════════════════════════════════════════════════

def _generic_melee_spec(equipment, npc_combat, session, st, npc,
                        spec, weapon_id, tick):
    """Full generic melee spec: anim → roll → hit → XP → queue.

    Pipeline (matching OpenRune activateMeleeSpecial):
      1. Resolve weapon-specific anim overrides
      2. Player attack anim
      3. Player spotanim
      4. Attack sound
      5. NPC retaliation queue + defend anim
      6. Roll accuracy (× accuracy_mult, guaranteed if -1)
      7. Roll damage (× damage_mult, clamp to min_hit)
      8. Target spotanim (on hit only)
      9. Impact sound (on hit only)
     10. XP
     11. Queue hit (delay 1)
     12. Return True (continue combat)
    """
    damage = _generic_melee_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)
    # XP — OpenRune giveCombatXp at swing time, capped to remaining HP
    com_mode = session.varps.get_varp(refs.varps.com_mode)
    _, style = equipment.stance_type_style(weapon_id, com_mode)
    add_combat_xp(session, style, min(damage, npc.hp))

    # Queue hit (delay 1 — lands next tick)
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=1,
        hit_type=HitType.MELEE, source_index=session.player_index))

    return True  # continue combat


def _generic_melee_core(equipment, npc_combat, session, st, npc,
                        spec, weapon_id, tick, return_hit=False):
    """Steps 1–9 of the generic melee pipeline. Returns the damage
    value so custom handlers can add effects after the hit without
    re-implementing the anim/roll boilerplate.

    `return_hit=True` returns `(damage, hit)` instead, where `hit` is
    the raw accuracy-roll result. A miss and a successful roll of 0
    are BOTH damage 0, and the specs that fire on a successful hit
    rather than on damage (SGS Healing Blade, ZGS Ice Cleave — see
    the wiki's "Successful hit" page) cannot tell them apart from the
    damage alone. DWH is the documented exception in the other
    direction: it needs the hit to deal damage, so it does not ask
    for the flag.

    Does NOT grant XP or queue the hit — the caller does that
    (either _generic_melee_spec for Tier 1, or the custom handler
    for Tier 2).
    """
    com_mode = session.varps.get_varp(refs.varps.com_mode)  # varp com_mode
    atype, style = equipment.stance_type_style(weapon_id, com_mode)
    defs = npc_combat.get(npc.type_id)

    # 1. Resolve weapon-specific anim overrides
    seq = spec.seq_id
    player_spot = spec.player_spotanim_id
    target_spot = spec.target_spotanim_id
    overrides = get_special_animation_overrides(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        player_spot = overrides.get("player_spotanim_id", player_spot)
        target_spot = overrides.get("target_spotanim_id", target_spot)

    # 1b. Halberd sweep: the arc graphic is directional and the registry
    # can only hold one id, so it was pinned to west for every swing.
    # Resolve it per-attack instead. Runs after the override block so it
    # wins over the catalogue's old colour-only entry.
    if spec.name == "Sweep":
        target_spot = sweep_spotanim(session, npc, weapon_id)

    # 2. Player attack anim
    if seq is not None:
        _play_player_anim(session, st, seq, ANIM_PRIO_ATTACK)

    # 3. Player spotanim
    if player_spot is not None:
        _send_player_spotanim(session, player_spot)

    # 4. Attack sound
    if spec.attack_synth_id is not None:
        _synth_sound(session, spec.attack_synth_id)

    # 5. NPC retaliation + defend anim
    # OpenRune queueCombatRetaliate (delay=1 — fires the tick the hit lands)
    npc.retaliate_queue.append((session.player_index, tick + 1))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND)

    # 6. Roll accuracy
    bonuses = worn_bonuses(equipment, session)
    att_bonus = bonuses[_ATYPE_PARAM[atype]]

    if spec.accuracy_mult == -1:
        # Guaranteed hit (e.g. Powershot)
        hit = True
    else:
        mult = spec.accuracy_mult if spec.accuracy_mult else 1.0
        from engine.game.npc_world import npc_effective_level
        atk_roll = int(melee_attack_roll(
            session.stats[STAT_ATTACK][0], style, att_bonus,
            melee_attack_prayer_pct(session)) * mult)
        def_roll = npc_defence_roll(
            npc_effective_level(npc, defs, "defence"),
            defs.defence_bonus(atype))
        chance = hit_chance(atk_roll, def_roll)
        hit = random.random() < chance

    # 7. Roll damage
    if hit:
        mult = spec.damage_mult if spec.damage_mult else 1.0
        max_hit = int(melee_max_hit(
            session.stats[STAT_STRENGTH][0], style,
            bonuses[PARAM_MELEE_STRENGTH],
            melee_strength_prayer_pct(session)) * mult)
        damage = random.randint(0, max_hit)
        if spec.min_hit is not None and damage < spec.min_hit:
            damage = spec.min_hit
    else:
        damage = 0

    # 8. Target spotanim (on hit only)
    if target_spot is not None and damage > 0:
        _send_npc_spotanim(session, npc.index, target_spot)

    # 9. Impact sound (on hit only)
    if spec.impact_synth_id is not None and damage > 0:
        _synth_sound(session, spec.impact_synth_id)

    logger.info(f"[{session.username}] spec '{spec.name}' "
                f"({atype}/{style}) vs {npc.name}: "
                f"acc_mult={spec.accuracy_mult} "
                f"dmg_mult={spec.damage_mult} "
                f"{'HIT' if hit else 'MISS'} dmg={damage}")

    return (damage, hit) if return_hit else damage


# ═══════════════════════════════════════════════════════════════════════
# Shared helper: queue a melee hit + XP (avoids repeating in every handler)
# ═══════════════════════════════════════════════════════════════════════

def _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      delay=1, on_land=None):
    """Grant XP and queue a single melee hit. Used by every custom
    handler so they don't each re-derive the style. `on_land` is the
    optional landing-time effect callback (see apply_pending_hits)."""
    com_mode = session.varps.get_varp(refs.varps.com_mode)
    _, style = equipment.stance_type_style(weapon_id, com_mode)
    add_combat_xp(session, style, min(damage, npc.hp))
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=delay,
        hit_type=HitType.MELEE, source_index=session.player_index,
        on_land=on_land))


# ═══════════════════════════════════════════════════════════════════════
# Generic ranged spec pipeline — Sitting 3.
#
# Mirrors swing_ranged (combat_pvn): same ammo gate (thrown weapons
# shoot themselves, everything else shoots the quiver), same projectile
# flight math, same PvN ranged formula services with an INTERIM bare-
# formula fallback — but with the spec's accuracy/damage multipliers
# threaded through the services' special_multiplier parameter (OpenRune
# parity) and the spec's anim/spotanim/sound data replacing the weapon's
# normal fx where set.
#
# Registry hit_count is honored: hit_count=2 specs fire two projectiles
# with INDEPENDENT accuracy+damage rolls, consuming one ammo per hit.
# The legacy double-shot path keeps its visual stagger and shared hit delay.
#
# Unlike _generic_melee_core (which leaves XP + hit queueing to the
# caller), _generic_ranged_core runs the WHOLE pipeline including XP
# and hit queueing — projectile timing and per-hit queueing are too
# intertwined to split — and returns the total ROLLED damage so custom
# handlers can add effects (blowpipe heal), or None when the shot
# couldn't fire (no ammo — caller stops combat).
# ═══════════════════════════════════════════════════════════════════════

_DOUBLE_VISUAL_STAGGER = 10     # client cycles between double-shot
                                # projectiles — visual only, hits land
                                # on the first projectile's tick


def _ranged_setup(equipment, session, weapon_id):
    """Ammo gate + fx resolution — the swing_ranged preamble.
    Returns (fx, style, ammo_slot, ammo, travel, launch, cfg), or
    None when the shot can't fire (no ammo / no projectile data —
    caller sends MSG_NO_AMMO and stops combat)."""
    fx = equipment.weapon_fx(weapon_id)
    com_mode = session.varps.get_varp(refs.varps.com_mode)
    style = equipment.ranged_fight_style(weapon_id, com_mode)
    thrown = fx.category == "Thrown"
    ammo_slot = WEARPOS_RIGHTHAND if thrown else WEARPOS_QUIVER
    ammo = session.worn[ammo_slot]
    if not check_ammo(equipment, session, weapon_id, ammo):
        return False
    travel, launch = (equipment.ammo_fx(ammo[0])
                      if ammo is not None else (None, None))
    cfg = PROJ_BY_NAME.get(fx.proj_anim)
    if ammo is None or travel is None or cfg is None:
        return None
    return fx, style, ammo_slot, ammo, travel, launch, cfg


def _spawn_ranged_proj(session, npc, travel, cfg, offset=0):
    """One projectile at the target — swing_ranged's flight math —
    optionally started `offset` client cycles late (double-shot
    stagger; the start delay is baked into the envelope tuple's third
    field). Returns (end_time, hit_delay)."""
    size = npc.size
    nx = min(max(session.cur_x, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(session.cur_z, npc.cur_z), npc.cur_z + size - 1)
    dist = max(abs(session.cur_x - nx), abs(session.cur_z - nz))
    if offset:
        cfg = (cfg[0], cfg[1], cfg[2] + offset) + tuple(cfg[3:])
    end_time = proj_end_time(cfg, dist)
    _send_proj_anim(session, travel, cfg, end_time,
                    -(session.player_index + 1),
                    session.cur_x, session.cur_z,
                    npc.index + 1, npc.cur_x, npc.cur_z, npc.level)
    return end_time, proj_hit_delay(end_time)


def _generic_ranged_core(equipment, npc_combat, session, st, npc,
                         spec, weapon_id, tick):
    """Full ranged spec pipeline (anim → projectiles → ammo → rolls
    → fx → XP → hit queue → retaliation). Returns the total ROLLED
    damage across all hits, or None when the shot couldn't fire."""
    setup = _ranged_setup(equipment, session, weapon_id)
    if setup is None:
        _msg(session, MSG_NO_AMMO)
        return None
    if setup is False:
        return None                 # wrong ammo — check_ammo messaged
    fx, style, ammo_slot, ammo, travel, launch, cfg = setup
    rstyle = style.name

    hits = max(1, spec.hit_count)
    if ammo[1] < hits:
        _msg(session, MSG_NO_AMMO)      # double shots need 2 ammo
        return None

    # 1-3. anim / player spot / sound — spec data (with per-weapon
    # overrides), falling back to the weapon's normal stance fx
    seq = spec.seq_id
    player_spot = spec.player_spotanim_id
    target_spot = spec.target_spotanim_id
    proj_spot = spec.projectile_spotanim_id
    overrides = get_special_animation_overrides(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        player_spot = overrides.get("player_spotanim_id", player_spot)
        target_spot = overrides.get("target_spotanim_id", target_spot)

    com_mode = session.varps.get_varp(refs.varps.com_mode)
    _play_player_anim(session, st,
                      seq if seq is not None else fx.anims[com_mode & 3],
                      ANIM_PRIO_ATTACK)
    _synth_sound(session, spec.attack_synth_id
                 if spec.attack_synth_id is not None
                 else fx.sounds[com_mode & 3])
    if player_spot is not None:
        _send_player_spotanim(session, player_spot)
    elif launch is not None:
        _send_player_spotanim(session, launch,
                              height=SPOT_LAUNCH_HEIGHT, delay=0)

    # 4. projectiles + ammo — the spec projectile replaces the ammo's
    proj = proj_spot if proj_spot is not None else travel
    end_time, hit_delay = _spawn_ranged_proj(session, npc, proj, cfg)
    for i in range(1, hits):
        _spawn_ranged_proj(session, npc, proj, cfg,
                           offset=i * _DOUBLE_VISUAL_STAGGER)
    for _ in range(hits):
        consume_ammo(session, npc, ammo_slot)

    defs = npc_combat.get(npc.type_id)
    rolled = roll_ranged_hits(equipment, npc_combat, session, npc, defs, style, spec, hits)

    # 8-9. target fx at impact (once, on any damaging hit)
    if any(rolled):
        if target_spot is not None:
            _send_npc_spotanim(session, npc.index, target_spot,
                               delay=end_time)
        if spec.impact_synth_id is not None:
            _synth_sound(session, spec.impact_synth_id, delay=end_time)

    # 10-11. XP + hit queue — all hits land the same tick
    for damage in rolled:
        add_ranged_xp(session, rstyle, min(damage, npc.hp))
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=hit_delay,
            hit_type=HitType.RANGED, source_index=session.player_index))

    # retaliation + defend anim (once)
    npc.retaliate_queue.append((session.player_index, tick + hit_delay))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND,
                   delay=end_time)

    total = sum(rolled)
    logger.info(f"[{session.username}] spec '{spec.name}' (ranged/"
                f"{rstyle}) vs {npc.name}: hits={rolled} "
                f"hitDelay={hit_delay}t")
    return total


def _generic_ranged_spec(equipment, npc_combat, session, st, npc,
                         spec, weapon_id, tick):
    """Tier 1 ranged spec wrapper: run the core, stop combat on a
    failed shot (no ammo)."""
    total = _generic_ranged_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)
    return total is not None
