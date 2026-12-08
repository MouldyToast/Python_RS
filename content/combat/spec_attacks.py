"""
content/combat/spec_attacks.py — Special attack dispatch.

Sitting 1: Foundation + generic melee specs.

Pure function-based dispatch. The registry data (SPEC_TYPES, WEAPON_SPECS)
IS the lookup — no registration step needed. When a player swings with spec
armed, try_spec_attack reads the equipped weapon's obj_id, looks it up, and
either runs the generic pipeline or delegates to a custom handler.

The only edit required in combat_pvn.py is wrapping the existing swing
dispatch in an ``if ok is None:`` guard, with a spec check above it.

Reference: OpenRune PvNCombat.kt specialAttackType check,
           OpenRune PlayerCommons.kt activateMeleeSpecial,
           rsmod SpecialAttackScript.kt.
Install path: content/combat/spec_attacks.py
"""

__all__ = [
    "try_spec_attack",
]

import logging
import random

from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, HitType, MSG_NO_AMMO,
    PendingHit,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_CRUSH, PARAM_ATTACK_RANGED, PARAM_ATTACK_SLASH,
    PARAM_ATTACK_STAB, PARAM_MELEE_STRENGTH, PARAM_RANGED_STRENGTH,
    WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim, _send_proj_anim,
    _send_player_spotanim, _send_npc_spotanim, _synth_sound,
)
from api.stats.stats import (
    STAT_ATTACK, STAT_RANGED, STAT_STRENGTH, STAT_HITPOINTS,
    STAT_PRAYER, _send_stat, add_combat_xp, add_ranged_xp,
)
from engine.game.npc_world import (
    drain_npc_level, freeze_npc, npc_effective_level,
)
from engine.game.proj_types import (
    PROJ_BY_NAME, SPOT_LAUNCH_HEIGHT, proj_end_time, proj_hit_delay,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, melee_attack_roll, melee_max_hit, npc_defence_roll,
    player_ranged_attack_roll, player_ranged_max_hit,
)
from api.combat.combat_formulas.prayer_bonuses import (
    melee_attack_prayer_pct, melee_strength_prayer_pct,
    ranged_attack_prayer_pct, ranged_strength_prayer_pct,
)
from api.combat.combat_manager.ranged_ammo import check_ammo, consume_ammo
from api.combat.ranged.blowpipe import PIPES
from api.combat.ranged.ranged_data import ROSEWOOD_BLOWPIPE
from api.npc.combat_npc_defs import ranged_defence_bonus
from content.combat.spec_attack_registry import (
    get_ammo_projectile, get_spec,
)
from content.combat.specials import eclipse_atlatl as eclipse_special
from content.combat.specials import tonalztics_of_ralos as division_special
from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.zaryte_crossbow import EVOKE
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS

logger = logging.getLogger("rsprox.combat.spec")

# ─── Varps ─────────────────────────────────────────────────────────────
VARP_SA_ENERGY = 300   # varp sa_energy: 0-1000 (tenths of %)
VARP_SA_ATTACK = 301   # varp sa_attack: 0 = disarmed, 1 = armed

# ─── Attack type lookup (same as _swing in combat_pvn.py) ──────────────
_ATYPE_PARAM = {
    "stab":  PARAM_ATTACK_STAB,
    "slash": PARAM_ATTACK_SLASH,
    "crush": PARAM_ATTACK_CRUSH,
}


# ═══════════════════════════════════════════════════════════════════════
# Weapon animation overrides — variant weapons that share a spec type
# but use different anims/spotanims than the canonical weapon.
# Only fields that differ need to be listed.
# ═══════════════════════════════════════════════════════════════════════

WEAPON_ANIM_OVERRIDES: dict[int, dict] = {
    # Power of Death variants
    22296: {"seq_id": 7967, "player_spotanim_id": 1516},  # Staff of Light
    24144: {"seq_id": 3652, "player_spotanim_id": 1733},  # Staff of Balance
    # Crystal halberd (white sweep, not red)
    23987: {"target_spotanim_id": 1235},
    # Statius warhammer
    22622: {"player_spotanim_id": 844},
    # Crystal axe (Lumber Up)
    23673: {"player_spotanim_id": 1689},
    # Crystal harpoon (Fishstabber)
    23762: {"seq_id": 8333, "player_spotanim_id": 1688},
    # Infernal harpoon (Fishstabber)
    21031: {"seq_id": 7394, "player_spotanim_id": 246},
    # Blessed saradomin sword
    12808: {"seq_id": 1133},
    # Emberlight (Weaken)
    29589: {"player_spotanim_id": 2810},
}


# ═══════════════════════════════════════════════════════════════════════
# Custom handlers — Tier 2 specs with unique mechanics.
# Sitting 2 populates this: _dwh, _dds, _dragon_claws, _sgs, _zgs, _bgs.
# Sitting 3 adds ranged + instant specs.
# ═══════════════════════════════════════════════════════════════════════

# dict[spec_name, handler_fn(server, equipment, npc_combat, session,
#                             st, npc, spec, weapon_id, tick) -> bool]
# Populated after the handler function definitions (bottom of file).
CUSTOM_HANDLERS: dict[str, object] = {}
_CROSSBOW_SPECIALS = {"Armadyl Eye": ARMADYL_EYE, "Evoke": EVOKE}


# ═══════════════════════════════════════════════════════════════════════
# Entry point — called from combat_pvn.py when varp 301 != 0
# ═══════════════════════════════════════════════════════════════════════

def try_spec_attack(server, equipment, npc_combat, session, st, npc,
                    mode, tick):
    """Called from combat_pvn when varp 301 (sa_attack) != 0.

    Returns:
        True  — spec fired, continue combat
        False — spec fired but combat should stop (energy fail, etc.)
        None  — weapon has no spec, caller does normal swing

    OpenRune reference: PvNCombat.kt:68-88 (delay before spec),
    PlayerCommons.kt:143-158 (energy check + deduct).
    """
    weapon = session.worn[WEARPOS_RIGHTHAND]
    weapon_id = weapon[0] if weapon is not None else None
    if weapon_id is None:
        return None  # unarmed — no spec

    result = get_spec(weapon_id)
    if result is None:
        return None  # weapon has no spec registered

    spec, energy = result
    crossbow = _CROSSBOW_SPECIALS.get(spec.name)
    if crossbow is not None:
        if st.cast_spell is not None:
            return None
        if not check_ammo(equipment, session, weapon_id, session.worn[WEARPOS_QUIVER]):
            return False
    if weapon_id in RALOS_IDS and st.cast_spell is not None:
        return None
    if weapon_id in ATLATL_DARTS:
        if st.cast_spell is not None:
            return None
        if not eclipse_special.can_attack(session):
            return False
    if weapon_id in PIPES or weapon_id == ROSEWOOD_BLOWPIPE:
        if not check_ammo(equipment, session, weapon_id, session.worn[WEARPOS_QUIVER]):
            return False

    # ── Disarm spec immediately ──
    # OpenRune PvNCombat.kt:74-76: specialAttackType = None before the
    # spec body runs, even if it fails the energy check.
    if crossbow is None:
        session.varps.set_varp(VARP_SA_ATTACK, 0)

    # ── Energy check ──
    # OpenRune PlayerCommons.kt:143-148
    current = session.varps.get_varp(VARP_SA_ENERGY)
    if current < energy:
        if crossbow is not None:
            session.varps.set_varp(VARP_SA_ATTACK, 0)
        _msg(session, "You don't have enough power left.")
        logger.info(f"[{session.username}] spec '{spec.name}' FAILED: "
                    f"energy {current}/{energy}")
        return False

    if crossbow is not None:
        result = crossbow.attack(equipment, npc_combat, session, st, npc, spec,
                                 weapon_id, tick, current - energy)
        session.varps.set_varp(VARP_SA_ATTACK, 0)
        return result

    if weapon_id in ATLATL_DARTS:
        return eclipse_special.attack(server, equipment, npc_combat, session, st,
                                      npc, spec, weapon_id, tick, current - energy)

    # ── Deduct energy ──
    # OpenRune deducts after the spec body returns True; we deduct
    # upfront (simpler, same observable result for all Sitting 1 specs).
    session.varps.set_varp(VARP_SA_ENERGY, current - energy)

    # ── Set attack delay BEFORE the spec body ──
    # OpenRune PvNCombat.kt: setNextAttackDelay runs before
    # activateMeleeSpecial. Delay applies even if the spec fails a
    # condition check after this point.
    fx = equipment.weapon_fx(weapon_id)
    com_mode = session.varps.get_varp(43)  # varp com_mode
    rapid = mode == "ranged" and equipment.ranged_fight_style(weapon_id, com_mode).name == "rapid"
    st.action_delay = tick + (max(1, fx.speed - 1) if rapid
                              else fx.speed)

    logger.info(f"[{session.username}] spec '{spec.name}' "
                f"energy {current}-{energy}={current - energy} "
                f"weapon={equipment.name(weapon_id)} "
                f"next_swing=tick {st.action_delay}")

    # ── Dispatch: custom handler or generic pipeline ──
    custom = CUSTOM_HANDLERS.get(spec.name)
    if custom is not None:
        return custom(server, equipment, npc_combat, session, st,
                      npc, spec, weapon_id, tick)

    # Sitting 3: generic ranged pipeline. Registry hit_count doubles
    # are handled generically, so Snapshot / Duality / Concentrated
    # Shot need no custom handler — they only appear in CUSTOM_HANDLERS
    # when they carry a quirk (Snapshot's prayer-less damage).
    if mode == "ranged":
        return _generic_ranged_spec(equipment, npc_combat, session,
                                    st, npc, spec, weapon_id, tick)

    return _generic_melee_spec(equipment, npc_combat, session, st,
                               npc, spec, weapon_id, tick)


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
    com_mode = session.varps.get_varp(43)
    _, style = equipment.stance_type_style(weapon_id, com_mode)
    add_combat_xp(session, style, min(damage, npc.hp))

    # Queue hit (delay 1 — lands next tick)
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=1,
        hit_type=HitType.MELEE, source_index=session.player_index))

    return True  # continue combat


# Dragon halberd "Sweep" arc — one spotanim per (colour, direction).
# Red north/south sit at 478/506, nowhere near the rest of the family.
_HALBERD_SWEEP = {
    "red":     {"north": 506,  "south": 478,  "east": 1172, "west": 1231},
    "white":   {"north": 1233, "south": 1232, "east": 1234, "west": 1235},
    "darkred": {"north": 1892, "south": 1891, "east": 1893, "west": 1894},
    "blue":    {"north": 1896, "south": 1895, "east": 1897, "west": 1898},
}

# Weapon -> arc colour. Anything unlisted falls back to red, which is the
# behaviour every halberd had before this change.
#   3204  dragon_halberd            red
#   23987 crystal_halberd           white  (was WEAPON_ANIM_OVERRIDES 1235)
#   24125 crystal_halberd_2500      white  (had no override — used red)
#   28049 bh_dragon_halberd_corrupted  UNVERIFIED, left on red. darkred
#         and blue exist and are unclaimed; if the corrupted halberd looks
#         wrong in game, "darkred" is the likely answer.
_HALBERD_COLOUR = {3204: "red", 23987: "white", 24125: "white"}


def _halberd_sweep_spotanim(session, npc, weapon_id):
    """Pick the sweep arc facing the tile actually being attacked.

    Uses the NPC's nearest occupied tile rather than its south-west
    origin, so a large NPC gets the arc on the side being struck.
    """
    colour = _HALBERD_COLOUR.get(weapon_id, "red")
    size = getattr(npc, "size", 1)
    nx = min(max(session.cur_x, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(session.cur_z, npc.cur_z), npc.cur_z + size - 1)
    dx = nx - session.cur_x
    dz = nz - session.cur_z
    if abs(dx) >= abs(dz):
        direction = "east" if dx >= 0 else "west"
    else:
        direction = "north" if dz >= 0 else "south"
    return _HALBERD_SWEEP[colour][direction]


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
    com_mode = session.varps.get_varp(43)  # varp com_mode
    atype, style = equipment.stance_type_style(weapon_id, com_mode)
    defs = npc_combat.get(npc.type_id)

    # 1. Resolve weapon-specific anim overrides
    seq = spec.seq_id
    player_spot = spec.player_spotanim_id
    target_spot = spec.target_spotanim_id
    overrides = WEAPON_ANIM_OVERRIDES.get(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        player_spot = overrides.get("player_spotanim_id", player_spot)
        target_spot = overrides.get("target_spotanim_id", target_spot)

    # 1b. Halberd sweep: the arc graphic is directional and the registry
    # can only hold one id, so it was pinned to west for every swing.
    # Resolve it per-attack instead. Runs after the override block so it
    # wins over WEAPON_ANIM_OVERRIDES' old colour-only entry.
    if spec.name == "Sweep":
        target_spot = _halberd_sweep_spotanim(session, npc, weapon_id)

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
    com_mode = session.varps.get_varp(43)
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
# Both hits land on the SAME tick (msb wiki: "can hit three times in
# one game tick" — the two spec arrows + a regular shot), with a small
# visual-only stagger on the second projectile. This makes Snapshot
# (msb), Duality (dragon knife), and Concentrated Shot (ballista) pure
# Tier 1 — no handler functions. The dark bow overrides the stagger so
# its hitsplats land 1 tick apart (wiki: not simultaneous on the
# regular bow).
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
# Dark bow: visual offset and hit timing are set independently. The old
# single _DBOW_STAGGER = 30 did both jobs, and 30 cycles is a whole tick
# — the arrows launched 600ms apart, far wider than live.
_DBOW_VISUAL_STAGGER = 6        # client cycles (~120ms) between the two
                                # arrows leaving the bow — cosmetic only
_DBOW_HIT_TICK_GAP = 0          # both arrows land on the SAME tick, so the
                                # two hitsplats stack and are both visible —
                                # same as claws (4) and DDS (2). The engine
                                # renders up to 4 at once (npc_info writes
                                # limit=4 per hitmark). The flight visual is
                                # independent; _DBOW_VISUAL_STAGGER controls
                                # how far apart the arrows leave the bow.


def _ranged_setup(equipment, session, weapon_id):
    """Ammo gate + fx resolution — the swing_ranged preamble.
    Returns (fx, style, ammo_slot, ammo, travel, launch, cfg), or
    None when the shot can't fire (no ammo / no projectile data —
    caller sends MSG_NO_AMMO and stops combat)."""
    fx = equipment.weapon_fx(weapon_id)
    com_mode = session.varps.get_varp(43)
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
                         spec, weapon_id, tick, max_hit_override=None):
    """Full ranged spec pipeline (anim → projectiles → ammo → rolls
    → fx → XP → hit queue → retaliation). Returns the total ROLLED
    damage across all hits, or None when the shot couldn't fire.
    `max_hit_override` replaces the service/INTERIM max hit (Snapshot's
    prayer-less damage quirk)."""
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
    overrides = WEAPON_ANIM_OVERRIDES.get(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        player_spot = overrides.get("player_spotanim_id", player_spot)
        target_spot = overrides.get("target_spotanim_id", target_spot)

    com_mode = session.varps.get_varp(43)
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

    # 5-7. rolls — services with special_multiplier, INTERIM fallback
    acc_mult = spec.accuracy_mult if spec.accuracy_mult else 1.0
    dmg_mult = spec.damage_mult if spec.damage_mult else 1.0
    guaranteed = spec.accuracy_mult == -1
    defs = npc_combat.get(npc.type_id)
    _acc = getattr(npc_combat, '_pvn_ranged_accuracy', None)
    _mhit = getattr(npc_combat, '_pvn_ranged_max_hit', None)
    _atype = style.attack_type

    if max_hit_override is not None:
        max_hit = max_hit_override
    elif _mhit is not None:
        max_hit = _mhit.get_max_hit(session, npc, _atype, rstyle,
                                    special_multiplier=dmg_mult)
    else:
        bonuses = worn_bonuses(equipment, session)
        max_hit = int(player_ranged_max_hit(
            session.stats[STAT_RANGED][0], rstyle,
            bonuses[PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session)) * dmg_mult)

    rolled = []
    for _ in range(hits):
        if guaranteed:
            hit = True
        elif _acc is not None:
            hit = _acc.roll_ranged_accuracy(
                session, npc, _atype, rstyle,
                special_multiplier=acc_mult)
        else:
            bonuses = worn_bonuses(equipment, session)
            atk_roll = int(player_ranged_attack_roll(
                session.stats[STAT_RANGED][0], rstyle,
                bonuses[PARAM_ATTACK_RANGED],
                ranged_attack_prayer_pct(session)) * acc_mult)
            def_roll = npc_defence_roll(
                npc_effective_level(npc, defs, "defence"),
                ranged_defence_bonus(defs, _atype))
            hit = random.random() < hit_chance(atk_roll, def_roll)
        if hit:
            damage = random.randint(0, max_hit)
            if spec.min_hit is not None and damage < spec.min_hit:
                damage = spec.min_hit
        else:
            damage = 0
        rolled.append(damage)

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
                f"max={max_hit} hitDelay={hit_delay}t")
    return total


def _generic_ranged_spec(equipment, npc_combat, session, st, npc,
                         spec, weapon_id, tick):
    """Tier 1 ranged spec wrapper: run the core, stop combat on a
    failed shot (no ammo)."""
    total = _generic_ranged_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)
    return total is not None


# ═══════════════════════════════════════════════════════════════════════
# DWH — Smash: 1.5× damage, drain 30% of NPC's current defence on hit
# ═══════════════════════════════════════════════════════════════════════

def _dwh(server, equipment, npc_combat, session, st, npc,
         spec, weapon_id, tick):
    damage = _generic_melee_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)

    def _drain_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. DWH is the documented exception to the
        "a successful roll is enough" rule — the hit has to DEAL
        DAMAGE, so a successful roll of 0 drains nothing (Mod Ash,
        29 May 2017). Reading defence at LANDING rather than at swing
        time is what makes back-to-back specs stack off the already
        drained value: 70% -> 49% -> 34.3% of the original."""
        if applied <= 0:
            return
        defs = npc_combat.get(npc_.type_id)
        current_def = npc_effective_level(npc_, defs, "defence")
        drain = current_def * 30 // 100     # floored — wiki rounds down
        if drain > 0:
            drain_npc_level(npc_, defs, "defence", drain)
            logger.info(f"[{session_.username}] DWH drain: "
                        f"defence {current_def} -> "
                        f"{npc_effective_level(npc_, defs, 'defence')}")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_drain_on_land)
    return True


# ═══════════════════════════════════════════════════════════════════════
# DDS — Puncture: 1.15× acc, 1.15× dmg, two independent hits
# ═══════════════════════════════════════════════════════════════════════

def _dds(server, equipment, npc_combat, session, st, npc,
         spec, weapon_id, tick):
    # Two independent rolls, each with the spec multipliers.
    # Both hits share the same anim/spotanim (played once by the first
    # core call). The second core call only rolls — no duplicate anim.
    d1 = _generic_melee_core(equipment, npc_combat, session, st,
                              npc, spec, weapon_id, tick)
    d2 = _generic_melee_core(equipment, npc_combat, session, st,
                              npc, spec, weapon_id, tick)
    _finish_melee_hit(equipment, session, st, npc, weapon_id, d1, delay=1)
    _finish_melee_hit(equipment, session, st, npc, weapon_id, d2, delay=1)
    logger.info(f"[{session.username}] DDS: {d1}+{d2}={d1+d2}")
    return True


# ═══════════════════════════════════════════════════════════════════════
# Dragon claws — Slice and Dice: quad-hit distribution
#
# Algorithm (OSRS Wiki / community-verified):
#   Roll accuracy once. On hit, roll damage D (0..max).
#   Pattern 1 (D > 0): [D, D//2, D//4, D - D//2 - D//4]
#     (remainder absorbs rounding — total always equals D + D//2 + D//4 + rem)
#   Pattern 2 (D == 0, re-roll hit): [0, D2, D2//2, D2 - D2//2]
#   Pattern 3 (D2 == 0, re-roll hit): [0, 0, D3+1, D3]
#   Pattern 4 (all miss or zero): [0, 0, 0, min(1, max_hit)]
# ═══════════════════════════════════════════════════════════════════════

def _dragon_claws(server, equipment, npc_combat, session, st, npc,
                  spec, weapon_id, tick):
    com_mode = session.varps.get_varp(43)
    atype, style = equipment.stance_type_style(weapon_id, com_mode)
    defs = npc_combat.get(npc.type_id)

    # --- Resolve anims (once) ---
    seq = spec.seq_id
    target_spot = spec.target_spotanim_id
    overrides = WEAPON_ANIM_OVERRIDES.get(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        target_spot = overrides.get("target_spotanim_id", target_spot)
    if seq is not None:
        _play_player_anim(session, st, seq, ANIM_PRIO_ATTACK)
    if spec.attack_synth_id is not None:
        _synth_sound(session, spec.attack_synth_id)

    # --- Retaliation + defend anim ---
    npc.retaliate_queue.append((session.player_index, tick + 1))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND)

    # --- Accuracy + damage setup ---
    bonuses = worn_bonuses(equipment, session)
    att_bonus = bonuses[_ATYPE_PARAM[atype]]
    atk_roll = melee_attack_roll(
        session.stats[STAT_ATTACK][0], style, att_bonus,
        melee_attack_prayer_pct(session))
    def_roll = npc_defence_roll(
        npc_effective_level(npc, defs, "defence"),
        defs.defence_bonus(atype))
    max_hit = melee_max_hit(
        session.stats[STAT_STRENGTH][0], style,
        bonuses[PARAM_MELEE_STRENGTH],
        melee_strength_prayer_pct(session))

    def _roll_hit():
        return random.random() < hit_chance(atk_roll, def_roll)

    # --- Distribution algorithm ---
    hits = [0, 0, 0, 0]
    if _roll_hit():
        d = random.randint(0, max_hit)
        if d > 0:
            # Pattern 1: [D, D//2, D//4, remainder]
            h2 = d // 2
            h3 = d // 4
            hits = [d, h2, h3, d - h2 - h3]
        else:
            # D == 0, re-roll
            if _roll_hit():
                d2 = random.randint(0, max_hit)
                if d2 > 0:
                    # Pattern 2: [0, D2, D2//2, remainder]
                    h3 = d2 // 2
                    hits = [0, d2, h3, d2 - h3]
                else:
                    # Pattern 3: guaranteed minimum
                    hits = [0, 0, 1, 1]
            else:
                # Second roll missed
                if _roll_hit():
                    d3 = random.randint(0, max_hit)
                    if d3 > 0:
                        # Pattern 3: [0, 0, D3+1, D3]
                        hits = [0, 0, d3 + 1, d3]
                    else:
                        hits = [0, 0, 1, 1]
                else:
                    # All missed — guaranteed minimum
                    hits = [0, 0, 0, max(1, min(1, max_hit))]
    else:
        # First roll missed entirely — no damage, but claws still
        # attempt patterns 2-4 (OSRS: first miss = all miss)
        hits = [0, 0, 0, 0]

    # --- Target spotanim on any nonzero hit ---
    total = sum(hits)
    if target_spot is not None and total > 0:
        _send_npc_spotanim(session, npc.index, target_spot)

    # --- Queue all 4 hits + XP ---
    for h in hits:
        _finish_melee_hit(equipment, session, st, npc, weapon_id, h,
                          delay=1)

    logger.info(f"[{session.username}] claws: "
                f"{hits} total={total}")
    return True


# ═══════════════════════════════════════════════════════════════════════
# SGS — Healing Blade: 2× acc, 1.1× dmg, heal 50% (min 10), prayer 25% (min 5)
# ═══════════════════════════════════════════════════════════════════════

def _sgs(server, equipment, npc_combat, session, st, npc,
         spec, weapon_id, tick):
    damage, hit = _generic_melee_core(equipment, npc_combat, session,
                                      st, npc, spec, weapon_id, tick,
                                      return_hit=True)

    def _leech_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. `applied` is deliberately IGNORED: the
        leech is computed from the swing's damage ROLL, before
        overkill capping and before damage immunities. A roll of 40
        into a target with 2 hp left still heals 20/10, and a roll of
        40 into a kurask heals 20/10 while dealing nothing. The roll
        is closed over from the swing."""
        # Heal HP: 50% of the roll, minimum 10
        heal = max(10, damage // 2)
        before_hp = session_.hp
        new_hp = min(session_.max_hp, session_.hp + heal)
        if new_hp > session_.hp:
            session_.hp = new_hp
            _, centi = session_.stats[STAT_HITPOINTS]
            _send_stat(session_, STAT_HITPOINTS, session_.hp,
                       centi // 100)

        # Restore prayer: 25% of the roll, minimum 5
        pray_restore = max(5, damage // 4)
        cur_pray, pray_centi = session_.stats[STAT_PRAYER]
        # Base prayer level from XP (cap for restoration)
        from api.stats.stats import xp_for_level
        pray_base = 1
        while pray_base < 99 and pray_centi // 100 >= xp_for_level(
                pray_base + 1):
            pray_base += 1
        new_pray = min(pray_base, cur_pray + pray_restore)
        if new_pray > cur_pray:
            session_.stats[STAT_PRAYER] = [new_pray, pray_centi]
            _send_stat(session_, STAT_PRAYER, new_pray,
                       pray_centi // 100)

        logger.info(f"[{session_.username}] SGS leech: "
                    f"hp+{new_hp - before_hp} "
                    f"pray+{new_pray - cur_pray} "
                    f"(roll={damage})")

    # Fires on a SUCCESSFUL hit, damage 0 included — not on a miss.
    # Gating on `hit` rather than `damage > 0` is the whole reason
    # _generic_melee_core grew return_hit.
    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_leech_on_land if hit else None)
    return True


# ═══════════════════════════════════════════════════════════════════════
# BGS — Warstrike: 2× acc, 1.21× dmg, drain stats in order by damage
#
# Drain order (wiki): defence → strength → PRAYER → attack → magic →
# ranged. The damage dealt is distributed across stats in order; each
# stat is drained to 0 before spilling into the next. NPCs carry no
# prayer level, so that slot is a no-op here (drain_npc_level returns
# 0 for a stat outside _STAT_FIELDS) — it is listed in its real
# position so the order is already correct for the PvP path.
# ═══════════════════════════════════════════════════════════════════════

_BGS_DRAIN_ORDER = ("defence", "strength", "prayer", "attack",
                    "magic", "ranged")


def _bgs(server, equipment, npc_combat, session, st, npc,
         spec, weapon_id, tick):
    damage = _generic_melee_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)

    def _drain_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. Drains "equivalent to the damage hit",
        so the APPLIED damage — unlike SGS, the wiki gives Warstrike
        no pre-cap / pre-immunity carve-out, and singling SGS out is
        what implies the rest use damage actually dealt."""
        if applied <= 0:
            return
        defs = npc_combat.get(npc_.type_id)
        remaining = applied
        drained = []
        for stat in _BGS_DRAIN_ORDER:
            if remaining <= 0:
                break
            actual = drain_npc_level(npc_, defs, stat, remaining)
            if actual > 0:
                remaining -= actual
                drained.append(f"{stat}-{actual}")
        if drained:
            logger.info(f"[{session_.username}] BGS drain: "
                        f"{', '.join(drained)} (dmg={applied})")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_drain_on_land)
    return True


# ═══════════════════════════════════════════════════════════════════════
# Register all custom handlers
# ═══════════════════════════════════════════════════════════════════════

CUSTOM_HANDLERS["Smash"] = _dwh               # DWH: 30% defence drain
CUSTOM_HANDLERS["Puncture"] = _dds             # DDS: double hit
CUSTOM_HANDLERS["Slice and Dice"] = _dragon_claws  # Claws: quad hit
CUSTOM_HANDLERS["Healing Blade"] = _sgs        # SGS: heal + prayer
CUSTOM_HANDLERS["Warstrike"] = _bgs            # BGS: stat drain sequence


# ═══════════════════════════════════════════════════════════════════
# ZGS — Ice Cleave: 2× acc, 1.1× dmg, freeze 32 ticks (19.2s) on a
# SUCCESSFUL hit — damage 0 included, the hold is not damage-gated
# (wiki "Successful hit"). Same duration as Ice Barrage (both
# "20 seconds" on the
# wiki = 32 game ticks). The ice-block graphic (spotanim 369) comes
# from the spec registry's target_spotanim_id via _generic_melee_core.
# ═══════════════════════════════════════════════════════════════════

_ZGS_FREEZE_TICKS = 32


def _zgs(server, equipment, npc_combat, session, st, npc,
         spec, weapon_id, tick):
    damage, hit = _generic_melee_core(equipment, npc_combat, session,
                                      st, npc, spec, weapon_id, tick,
                                      return_hit=True)

    def _freeze_on_land(session_, st_, npc_, applied, tick_):
        # Landing-time (delay-1) hold. `applied` is unused: the hold
        # fires on a successful hit, damage 0 included — reaching
        # here already means the hit landed and the accuracy roll
        # passed (see the `if hit` gate below).
        if freeze_npc(npc_, _ZGS_FREEZE_TICKS, tick_):
            logger.info(f"[{session_.username}] ZGS freeze: "
                        f"{npc_.name} held until tick "
                        f"{npc_.frozen_until}")
        else:
            logger.info(f"[{session_.username}] ZGS freeze: "
                        f"{npc_.name} already held/immune — "
                        f"no re-hold")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_freeze_on_land if hit else None)
    return True


CUSTOM_HANDLERS["Ice Cleave"] = _zgs           # ZGS: freeze on hit


# ═══════════════════════════════════════════════════════════════════════
# Dark bow — two arrows, ammo-variant spec (wiki-verified):
#   dragon arrows → "Descent of Dragons": 1.5× max, min 8/arrow,
#     CAP 48/arrow, dragon-head projectile (1099) + impact (1100)
#   anything else → "Descent of Darkness": 1.3× max, min 5/arrow,
#     smoke projectile (1101) + impact (1103)
# The per-arrow minimum is GUARANTEED — it lands even when the
# accuracy roll fails ("have to pass regular accuracy check to be able
# to deal more than their minimum guaranteed hit"). Each arrow rolls
# accuracy independently, and the two hitsplats land 1 tick apart.
# Launch spotanim comes from the ammo's double_id (per-metal double-
# arrow launch graphics — the registry SpecType's 1111 is the DRAGON
# double launch, wrong for the generic variant).
# ═══════════════════════════════════════════════════════════════════════

DRAGON_ARROW_IDS = {11212, 11227, 11228, 11229}
                                # dragon_arrow (+p/p+/p++), obj.sym

# (mult, min_hit, cap, travel_spot, impact_spot) — spotanim.sym:
# darkbow_dragon_head_flying_projanim/impact, darkbow_generic_smoke_
# arrow_flight, darkbow_smoke_arrow_impact
_DBOW_DRAGON = (1.5, 8, 48, 1099, 1100)
_DBOW_OTHER = (1.3, 5, None, 1101, 1103)


def _dark_bow(server, equipment, npc_combat, session, st, npc,
              spec, weapon_id, tick):
    setup = _ranged_setup(equipment, session, weapon_id)
    if setup is None:
        _msg(session, MSG_NO_AMMO)
        return False
    if setup is False:
        return False                # wrong ammo — check_ammo messaged
    fx, style, ammo_slot, ammo, travel, launch, cfg = setup
    rstyle = style.name
    if ammo[1] < 2:
        _msg(session, MSG_NO_AMMO)      # both specs fire two arrows
        return False

    ammo_id = ammo[0]
    mult, min_hit, cap, proj, impact = (
        _DBOW_DRAGON if ammo_id in DRAGON_ARROW_IDS else _DBOW_OTHER)
    variant = ("Descent of Dragons" if ammo_id in DRAGON_ARROW_IDS
               else "Descent of Darkness")

    # anim + double-arrow launch glow + spec sound
    _play_player_anim(session, st, spec.seq_id, ANIM_PRIO_ATTACK)
    ammo_proj = get_ammo_projectile(ammo_id)
    launch_spot = (ammo_proj.double_id
                   if ammo_proj is not None
                   and ammo_proj.double_id is not None else launch)
    if launch_spot is not None:
        _send_player_spotanim(session, launch_spot,
                              height=SPOT_LAUNCH_HEIGHT, delay=0)
    if spec.attack_synth_id is not None:
        _synth_sound(session, spec.attack_synth_id)

    # Two projectiles. The second is offset by a few client cycles so the
    # dragon heads fly close together as they do live; its hitsplat tick
    # is set explicitly rather than being inferred from the flight time,
    # which is what forced the old full-tick launch gap.
    end1, hd1 = _spawn_ranged_proj(session, npc, proj, cfg)
    end2, _ = _spawn_ranged_proj(session, npc, proj, cfg,
                                 offset=_DBOW_VISUAL_STAGGER)
    hd2 = hd1 + _DBOW_HIT_TICK_GAP
    consume_ammo(session, npc, ammo_slot)
    consume_ammo(session, npc, ammo_slot)

    defs = npc_combat.get(npc.type_id)
    _acc = getattr(npc_combat, '_pvn_ranged_accuracy', None)
    _mhit = getattr(npc_combat, '_pvn_ranged_max_hit', None)
    _atype = style.attack_type

    if _mhit is not None:
        max_hit = _mhit.get_max_hit(session, npc, _atype, rstyle,
                                    special_multiplier=mult)
    else:
        bonuses = worn_bonuses(equipment, session)
        max_hit = int(player_ranged_max_hit(
            session.stats[STAT_RANGED][0], rstyle,
            bonuses[PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session)) * mult)

    rolled = []
    for _ in range(2):
        if _acc is not None:
            hit = _acc.roll_ranged_accuracy(session, npc, _atype,
                                            rstyle)
        else:
            bonuses = worn_bonuses(equipment, session)
            atk_roll = player_ranged_attack_roll(
                session.stats[STAT_RANGED][0], rstyle,
                bonuses[PARAM_ATTACK_RANGED],
                ranged_attack_prayer_pct(session))
            def_roll = npc_defence_roll(
                npc_effective_level(npc, defs, "defence"),
                ranged_defence_bonus(defs, _atype))
            hit = random.random() < hit_chance(atk_roll, def_roll)
        if hit:
            damage = max(min_hit, random.randint(0, max_hit))
            if cap is not None:
                damage = min(damage, cap)
        else:
            damage = min_hit            # guaranteed even on a miss
        rolled.append(damage)

    for damage, end, hd in ((rolled[0], end1, hd1),
                            (rolled[1], end2, hd2)):
        if damage > 0:
            _send_npc_spotanim(session, npc.index, impact, delay=end)
        add_ranged_xp(session, rstyle, min(damage, npc.hp))
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=hd,
            hit_type=HitType.RANGED, source_index=session.player_index))
    if spec.impact_synth_id is not None:
        _synth_sound(session, spec.impact_synth_id, delay=end1)

    npc.retaliate_queue.append((session.player_index, tick + hd1))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND,
                   delay=end1)

    logger.info(f"[{session.username}] spec '{variant}' vs "
                f"{npc.name}: hits={rolled} max={max_hit} "
                f"(min {min_hit}/arrow"
                f"{', cap ' + str(cap) if cap else ''})")
    return True


# ═══════════════════════════════════════════════════════════════════════
# Toxic Siphon uses the blowpipe's loaded dart and rolls before paying
# the shot's costs. TSPS heals for half the rolled damage on impact.
# ═══════════════════════════════════════════════════════════════════════

def _blowpipe(server, equipment, npc_combat, session, st, npc,
              spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
    return swing_ranged(equipment, npc_combat, session, st, npc, tick,
                        equip_ctx=equip_ctx, pipe_special=True)


def _rapid_burst(server, equipment, npc_combat, session, st, npc,
                 spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    return swing_ranged(equipment, npc_combat, session, st, npc, tick, rapid_burst=spec)


# ═══════════════════════════════════════════════════════════════════════
# MSB(i) — Snapshot: two arrows, same-tick hits (generic double), BUT
# with the wiki-documented damage quirk: the special's max hit ignores
# ranged prayers and the slayer helm — which is exactly the bare
# player_ranged_max_hit formula at base prayer pct (100). Accuracy keeps
# prayers (and the service pipeline) as normal.
# ═══════════════════════════════════════════════════════════════════════

def _snapshot(server, equipment, npc_combat, session, st, npc,
              spec, weapon_id, tick):
    com_mode = session.varps.get_varp(43)
    rstyle = equipment.ranged_fight_style(weapon_id, com_mode).name
    bonuses = worn_bonuses(equipment, session)
    prayerless_max = player_ranged_max_hit(
        session.stats[STAT_RANGED][0], rstyle,
        bonuses[PARAM_RANGED_STRENGTH], 100)   # prayer pct: base 100
    total = _generic_ranged_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick,
                                 max_hit_override=prayerless_max)
    return total is not None


CUSTOM_HANDLERS["Descent of Darkness"] = _dark_bow  # dbow ammo-variant
CUSTOM_HANDLERS["Toxic Siphon"] = _blowpipe    # blowpipe: heal 50%
CUSTOM_HANDLERS["Rapid Burst"] = _rapid_burst
CUSTOM_HANDLERS["Division"] = division_special.attack
CUSTOM_HANDLERS["Snapshot"] = _snapshot        # msb: prayer-less dmg
