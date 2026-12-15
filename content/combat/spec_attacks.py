"""Special-attack activation and weapon-specific content dispatch.

Called by combat_pvn when special attack is armed. The static catalog supplies
the spec and energy cost. Weapon-specific activation gates and custom effects
stay here; shared hit execution lives in api.combat.combat_manager.

Reference: OpenRune PvNCombat.kt and PlayerCommons.kt;
TSPS server/plugins/combat/SpecialAttacks.plugin.js and specials/
(commit 7b4e860766b7f15a7c11542d6cd4631ba12e13fd).
"""
__all__ = [
    "try_spec_attack",
]

import logging
import random

from api.config import refs
from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_MELEE_STRENGTH, WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim,
    _send_npc_spotanim, _synth_sound,
)
from api.stats.stats import (
    STAT_ATTACK, STAT_STRENGTH, STAT_HITPOINTS,
    STAT_PRAYER, _send_stat,
)
from engine.game.npc_world import (
    drain_npc_level, freeze_npc, npc_effective_level,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, melee_attack_roll, melee_max_hit, npc_defence_roll,
)
from api.combat.combat_formulas.prayer_bonuses import (
    melee_attack_prayer_pct, melee_strength_prayer_pct,
)
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_manager.special_attack_manager import (
    _ATYPE_PARAM, _finish_melee_hit, _generic_melee_core,
    _generic_melee_spec, _generic_ranged_spec,
)
from api.combat.combat_weapon.special_attack_registry import get_spec
from content.combat.data.special_attack_fx import WEAPON_ANIM_OVERRIDES
from api.combat.ranged.blowpipe import PIPES
from api.combat.ranged.ranged_data import ROSEWOOD_BLOWPIPE
from content.combat.specials import accursed_sceptre, ballista, dark_bow, eye_of_ayak, magic_shortbow, osmumtens_fang, soulreaper_axe
from content.combat.specials import eclipse_atlatl as eclipse_special
from content.combat.specials import tonalztics_of_ralos as division_special
from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.zaryte_crossbow import EVOKE
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS

logger = logging.getLogger("rsprox.combat.spec")

# ─── Varps ─────────────────────────────────────────────────────────────
VARP_SA_ENERGY = refs.varps.sa_energy   # varp sa_energy: 0-1000 (tenths of %)
VARP_SA_ATTACK = refs.varps.sa_attack   # varp sa_attack: 0 = disarmed, 1 = armed

# ═══════════════════════════════════════════════════════════════════════
# Custom handlers — Tier 2 specs with unique mechanics.
# Sitting 2 populates this: _dwh, _dds, _dragon_claws, _sgs, _zgs, _bgs.
# Sitting 3 adds ranged + instant specs.
# ═══════════════════════════════════════════════════════════════════════

# dict[spec_name, handler_fn(server, equipment, npc_combat, session,
#                             st, npc, spec, weapon_id, tick) -> bool]
# Populated after the handler function definitions (bottom of file).
CUSTOM_HANDLERS: dict[str, object] = {}
_QUIVER_SPECIALS = {ballista.SPECIAL_NAME: ballista, magic_shortbow.SPECIAL_NAME: magic_shortbow}
_POWERED_STAFF_SPECIALS = {accursed_sceptre.SPECIAL_NAME: accursed_sceptre, eye_of_ayak.SPECIAL_NAME: eye_of_ayak}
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
    if spec.name == soulreaper_axe.SPECIAL_NAME and (mode != "melee" or st.cast_spell is not None):
        return None
    if spec.name == osmumtens_fang.SPECIAL_NAME and st.cast_spell is not None:
        return None
    powered_staff_special = _POWERED_STAFF_SPECIALS.get(spec.name)
    if powered_staff_special is not None:
        if st.cast_spell is not None:
            return None
        session.varps.set_varp(VARP_SA_ATTACK, 0)
        current = session.varps.get_varp(VARP_SA_ENERGY)
        if current < energy:
            _msg(session, "You don't have enough power left.")
            return False
        return powered_staff_special.attack(
            server, equipment, npc_combat, session, st, npc, weapon, tick, current - energy)
    quiver_special = _QUIVER_SPECIALS.get(spec.name)
    if quiver_special is not None:
        if st.cast_spell is not None:
            return None
        if not quiver_special.can_attack(equipment, session, weapon_id):
            return False
    crossbow = _CROSSBOW_SPECIALS.get(spec.name)
    if crossbow is not None:
        if st.cast_spell is not None:
            return None
        if not check_ammo(equipment, session, weapon_id, session.worn[WEARPOS_QUIVER]):
            return False
    if spec.name == dark_bow.SPECIAL_NAME and not dark_bow.can_attack(equipment, session, weapon_id):
        return False
    owns_start = quiver_special or crossbow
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

    # Dedicated TSPS methods stay armed through their hit rolls.
    if owns_start is None:
        session.varps.set_varp(VARP_SA_ATTACK, 0)

    # ── Energy check ──
    # OpenRune PlayerCommons.kt:143-148
    current = session.varps.get_varp(VARP_SA_ENERGY)
    if current < energy:
        if owns_start is not None:
            session.varps.set_varp(VARP_SA_ATTACK, 0)
        _msg(session, "You don't have enough power left.")
        logger.info(f"[{session.username}] spec '{spec.name}' FAILED: "
                    f"energy {current}/{energy}")
        return False

    if owns_start is not None:
        result = owns_start.attack(equipment, npc_combat, session, st, npc, spec,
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
    com_mode = session.varps.get_varp(refs.varps.com_mode)  # varp com_mode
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

    # Ranged specials without their own method use the generic pipeline.
    if mode == "ranged":
        return _generic_ranged_spec(equipment, npc_combat, session,
                                    st, npc, spec, weapon_id, tick)

    return _generic_melee_spec(equipment, npc_combat, session, st,
                               npc, spec, weapon_id, tick)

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
    com_mode = session.varps.get_varp(refs.varps.com_mode)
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


CUSTOM_HANDLERS[dark_bow.SPECIAL_NAME] = dark_bow.attack
CUSTOM_HANDLERS["Toxic Siphon"] = _blowpipe    # blowpipe: heal 50%
CUSTOM_HANDLERS["Rapid Burst"] = _rapid_burst
CUSTOM_HANDLERS["Division"] = division_special.attack
CUSTOM_HANDLERS[osmumtens_fang.SPECIAL_NAME] = osmumtens_fang.attack
CUSTOM_HANDLERS[soulreaper_axe.SPECIAL_NAME] = soulreaper_axe.attack
