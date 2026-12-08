"""
combat_pvn.py — player-vs-NPC combat: attack loop + all three swing
styles (Merge 2 of the combat file consolidation).

Methods extracted from CombatSystem Phase 2b: handle_attack_click,
_player_attack_mode, _swing (the legacy
attack_loop/_chase/_walk_to trio went dead when combat moved onto the
interaction processor — deleted in batch 1, move #1c).
Hit landing, NPC death, and ammo management moved out at the combat
decomposition (2026-08-07): api/combat/hit/npc_hit_processor.py,
api/combat/death/npc_death.py, api/combat/combat_manager/ranged_ammo.py.
handle_cast_click moved in from combat_magic_ops
at S4 (legacy retirement) — OpenRune PvNCombatScript.kt holds both
handlers (attemptCombatOp :78, attemptCombatSpell :90).

Merge 2 absorbed the other two branches of the same attack loop:
  - pvn_combat.py (magic dispatch, Phase 5b of magic port): attack()
    branches CombatAttack.Spell -> attack_magic_spell (rate 5,
    SpellAttackRegistry dispatch) and CombatAttack.Staff ->
    attack_magic_staff (rate 4, WeaponRegistry dispatch), plus the
    magic_attack() attack-loop adapter.
  - combat_ranged.py (ranged swing): swing_ranged().
All PvN swing paths now live here, mirroring OpenRune PvNCombat.kt.
Merge 2 also wired the OpenRune weaponsReg.getMelee/getRanged checks
before the default swings (PvNCombat.kt attackMelee/attackRanged) —
see _registry_weapon_attack.
"""

__all__ = [
    "_player_attack_mode",
    "_swing",
    "_swing_ranged",
    "attack",
    "attack_magic_spell",
    "attack_magic_staff",
    "handle_attack_click",
    "handle_cast_click",
    "magic_attack",
    "swing_ranged",
]

import logging
import random

from engine.game.step_validator import can_travel

from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, CombatAttack, FACE_RESET,
    HitType, MAX_ATTACK_RANGE, MSG_NO_AMMO,
    NPC_ATTACK_RANGE, PendingHit, RANGED_CATEGORIES,
    VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL, cancel,
)
from api.combat.combat_weapon.ascension_crossbows import (
    ASCENSION_CROSSBOWS, shot_animation,
)
from api.combat.combat_weapon.weapon_attack_animations import weapon_interface
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_CRUSH, PARAM_ATTACK_RANGED,
    PARAM_ATTACK_SLASH, PARAM_ATTACK_STAB, PARAM_MELEE_STRENGTH,
    PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.npc.combat_npc_defs import _ensure_npc_hp, ranged_defence_bonus
from api.combat.combat_manager.ranged_ammo import check_ammo, consume_ammo, spend_quiver_shot
from api.combat.ranged.blowpipe import BlowpipeState, DARTS, PIPES, spend_shot
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN
from api.combat.ranged.ranged_data import (
    CROSSBOW_WEAPONS, DART_AMMUNITION, RANGED_WEAPONS, SCORCHING_BOW,
)
from api.combat.weapon_profile import bolt_effect_chance_multiplier, registered_shot_profile
from content.combat.enchanted_bolts import roll_bolt_effect
from content.items.eclipse_atlatl import ATLATL_DARTS, impact_effect as atlatl_impact
from content.items import blade_of_saeldor, bow_of_faerdhinen
from content.items import tonalztics_of_ralos as ralos
from content.items import zoryas_tome
from content.combat.specials import tonalztics_of_ralos as division_special
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim, _send_player_spotanim,
    _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import (
    STAT_ATTACK, STAT_MAGIC, STAT_RANGED, STAT_STRENGTH,
    add_combat_xp, add_ranged_xp,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, melee_attack_roll, melee_max_hit,
    npc_defence_roll, player_ranged_attack_roll, player_ranged_max_hit,
)
from engine.routefinder.reach_strategy import bounds_collide, melee_reached
from engine.game.movement import clear_route, set_route
from api.combat.combat_formulas.prayer_bonuses import (
    melee_attack_prayer_pct, melee_strength_prayer_pct,
    ranged_attack_prayer_pct, ranged_strength_prayer_pct,
)
from api.combat.combat_weapon.combat_equipment import PARAM_ATTACKRANGE
from api.combat.combat_scripts.spells_fx_data import (
    MSG_LOW_MAGIC, SPELL_ATTACK_RANGE,
)
from engine.game.proj_types import (
    ProjAnim,
    PROJ_BY_NAME, SPOT_LAUNCH_HEIGHT, proj_end_time, proj_hit_delay,
)
from api.combat.attack_manager import (
    MAGIC_SPELL_ATTACK_RATE, MAGIC_STAFF_ATTACK_RATE,
)

logger = logging.getLogger("rsprox.combat")

MSG_SPELL_UNREGISTERED = ("You attempt to cast the spell, but nothing "
                          "happens.")
MSG_STAFF_UNREGISTERED = "Your staff fails to respond."


# ------------------------------------------------------------------
# attack click
# ------------------------------------------------------------------

def handle_attack_click(npc_combat, equipment, autocast_slot_to_child,
                        seq_durations, server, session, info, tick=0,
                        interaction=None, **_):
    """OPNPC 'Attack' — fires each tick by the interaction processor.

    First call (target not yet set): validates single-combat, sets
    combat state, face lock.
    Every call: determines attack mode, tells the interaction system
    the required range via set_ap_range, checks action_delay, and
    swings if ready.

    Replaces the old handle_attack_click + attack_loop split.
    OpenRune: attemptCombatAp + attemptCombatOp merged (rsprox-py
    uses a single bus event for both ap and op range).
    """
    npc = info["npc"]
    if getattr(npc, "dead", False):
        return
    st = session.combat
    if st.dying_ticks >= 0:
        return

    # ── First-time setup (target not yet locked) ──
    if st.target_index != npc.index:
        from api.combat.combat_commons import COMBAT_ACTIVECOMBAT_DELAY
        from api.areas.multiway import in_multiway
        _multi = in_multiway(session)
        in_pvn_combat = (st.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick)
        if in_pvn_combat and not _multi:
            if (st.aggressive_npc_index >= 0
                    and st.aggressive_npc_index != npc.index):
                _msg(session, "I'm already under attack.")
                return
        if npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick and not _multi:
            if (npc.aggressive_player >= 0
                    and npc.aggressive_player != session.player_index):
                _msg(session, "Someone else is fighting that.")
                return
        st.cast_spell = None
        st.target_index = npc.index
        _ensure_npc_hp(npc_combat, npc)
        session.player_info_state.set_face_entity(npc.index)
        logger.info(f"[{session.username}] attack -> {npc.name} "
                    f"(slot {npc.index}, hp {npc.hp}/{npc.max_hp})")

    npc.last_targeted_tick = tick  # freezes wander
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if weapon is not None and weapon[0] == ralos.CHARGED:
        equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
        ralos.normalize_weapon(session, WEARPOS_RIGHTHAND, equip_ctx)

    # ── Determine attack mode and range ──
    mode, attack_range = _player_attack_mode(
        equipment, autocast_slot_to_child, session, st)

    # ── Tell the interaction processor our range ──
    # Bare assignment, NOT set_ap_range: rsmod PvNCombatScript.
    # attemptCombatAp calls apRange() only on the paths that DECLINE to
    # attack. Calling it after acting makes the processor re-route the
    # player toward the target between swings.
    _ap = -1 if mode == "melee" else attack_range
    if interaction is not None:
        interaction.ap_range = _ap

    # ── Collision nudge (inside footprint) ──
    size = npc.size
    px, pz = session.cur_x, session.cur_z
    collision = server.npc_world.collision
    if bounds_collide(px, pz, npc.cur_x, npc.cur_z, 1, 1, size, size):
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if collision is None or can_travel(
                    collision, session.cur_level, px, pz, dx, dz):
                # set_route with plain-walk defaults (§60: KEEP the
                # nudge; #24: route its write through the API). Also
                # closes a live stale-shape window: the old target-only
                # write could inherit shape -2 + NPC dims from a prior
                # _reroute (the in-range stop below cleared target
                # only), making the step-off BFS treat the adjacent
                # tile as a phantom NPC footprint — source-pop
                # reached() fired and the nudge never moved.
                set_route(session, px + dx, pz + dz)
                if interaction is not None:
                    interaction.set_ap_range(_ap)   # still approaching
                return
        if interaction is not None:
            interaction.set_ap_range(_ap)
        return

    # ── Reach check ──
    # The interaction processor confirmed ap or op distance, but
    # melee has an additional reach-rectangle + collision gate.
    if mode == "melee":
        if not melee_reached(collision, session.cur_level, px, pz, 1,
                             npc.cur_x, npc.cur_z, size):
            # rsmod: apRange(-1) — decline, keep walking to op range.
            # This is the branch that was silently ending the cycle:
            # without it the processor skipped both the re-route and the
            # post-movement fire.
            if interaction is not None:
                interaction.set_ap_range(-1)
            return
    else:
        nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
        nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
        if max(abs(px - nx), abs(pz - nz)) > attack_range:
            # rsmod: apRange(attackRange) — inside the engine's default
            # ap range (10) but outside this weapon's range. Declining
            # here is what lets step 2 re-route onto a moving target and
            # step 4 fire the instant we enter range.
            if interaction is not None:
                interaction.set_ap_range(attack_range)
            return

    # ── In range: the player stops and acts ──
    # rsmod keeps the combat loop alive by re-issuing opnpc2 after every
    # swing (PlayerAttackManager.continueCombat); keep_alive is the
    # port's equivalent — it survives the cycle WITHOUT requesting
    # further approach.
    if interaction is not None:
        interaction.keep_alive(_ap)

    # ── Stop walking (in range) ──
    # clear_route also resets the route_* strategy fields (the old
    # target-only clear leaked them — the nudge window above) and
    # clears the minimap flag, which previously lingered after an
    # early in-range stop. Guard stays: one clear per stop, not one
    # clear_map_flag packet per swing tick.
    if session.target_x >= 0:
        clear_route(session)

    # ── Action delay (weapon speed) ──
    # rsmod PvNCombat.attackMelee/attackMagicSpell: when
    # isAttackDelayed, continueCombat() re-engages and returns — the
    # interaction survives, the player does not approach. keep_alive
    # above is that call.
    if st.action_delay > tick:
        return

    # ── Face the target at swing time ──
    # The first-fire face (above) covers the attack-click path because
    # the interaction fires at arrival; the manual-cast path skips
    # first-fire (target pre-set to preserve cast_spell) and its
    # click-time face doesn't survive the approach walk. Facing HERE
    # means every path — click, retaliate, manual cast — turns on the
    # tick it actually attacks. Requires set_face_entity's diff-tracker
    # invalidation (face_entity_resend_patch_v1) so a same-value
    # re-face still encodes.
    session.player_info_state.set_face_entity(npc.index)

    # ── Special attack check ──
    # OpenRune PvNCombat.kt: specialAttackType check runs AFTER
    # setNextAttackDelay but BEFORE weaponsReg dispatch. The attack
    # delay is set inside try_spec_attack (same as OpenRune — delay
    # applies even if the spec fails a condition check).
    ok = None
    if session.varps.get_varp(301) and (weapon is None or weapon[0] not in zoryas_tome.TOME_IDS):
        from content.combat.spec_attacks import try_spec_attack
        spec_result = try_spec_attack(
            server, equipment, npc_combat, session, st, npc, mode, tick)
        if spec_result is not None:
            ok = spec_result

    # ── Normal swing (only if spec didn't handle) ──
    if ok is None:
        if mode == "magic":
            ok = magic_attack(server, equipment, session, st, npc, tick)
            if ok is None:
                logger.warning("attack: magic layer unavailable — stopping")
                ok = False
        elif mode == "ranged":
            # Registry check first: a registered RangedWeapon overrides
            # the default swing (OpenRune PvNCombat.attackRanged:
            # weaponsReg.getRanged).
            weapon = session.worn[WEARPOS_RIGHTHAND]
            specialized = server.weapon_registry.get_ranged(weapon)
            if specialized is not None:
                ok = _registry_weapon_attack(equipment, session, st, npc,
                                             weapon, specialized, tick,
                                             ranged=True)
            else:
                combat_system = getattr(server, "combat_system", None)
                equip_ctx = getattr(combat_system, "equip_ctx", None)
                ok = swing_ranged(equipment, npc_combat, session, st, npc,
                                  tick, equip_ctx=equip_ctx, burns=getattr(combat_system, "burns", None))
        else:
            # Registry check first: a registered MeleeWeapon overrides
            # the default swing (OpenRune PvNCombat.attackMelee:
            # weaponsReg.getMelee).
            weapon = session.worn[WEARPOS_RIGHTHAND]
            specialized = server.weapon_registry.get_melee(weapon)
            if specialized is not None:
                ok = _registry_weapon_attack(equipment, session, st, npc,
                                             weapon, specialized, tick,
                                             ranged=False)
            else:
                combat_system = getattr(server, "combat_system", None)
                equip_ctx = getattr(combat_system, "equip_ctx", None)
                ok = _swing(equipment, npc_combat, session, st, npc, tick, equip_ctx=equip_ctx)

    if not ok:
        # Stop combat (R6 stop: manual cast one-shot, rune-out, or a
        # genuinely failed swing) WITHOUT cancel() — its FACE_RESET
        # would land in this same tick's encode and wipe the face the
        # swing just set (the log signature: "FACE encoded: idx=-1" on
        # the cast tick). In OSRS you remain facing the last target
        # when combat stops; face resets belong to walk-clicks and
        # teleports, which still use cancel().
        st.cast_spell = None
        st.target_index = None
        if interaction is not None:
            # rsmod stopCombat -> clearPendingAction. Both keep-alive
            # flags must drop or the interaction outlives the combat it
            # belonged to (keep_alive ran just above, in range).
            interaction.ap_range_called = False
            interaction.persist = False


# ------------------------------------------------------------------
# OPNPCT: spell component targeted at an NPC (Session C rev3;
# moved verbatim from combat_magic_ops at S4 — OpenRune
# PvNCombatScript.attemptCombatSpell lives beside attemptCombatOp)
# ------------------------------------------------------------------

def handle_cast_click(npc_combat, session, info, tick=0, bus=None,
                      spell=None, **_):
    """A magic_spellbook spell component targeted at an NPC. Level
    gate up front; the rune gate happens at each cast (so running
    out mid-fight cancels cleanly). Selecting a spell targets the
    NPC exactly like an Attack click, with cast_spell set.
    OpenRune PvNCombatScript.attemptCombatSpell: canCastSpell
    checks (spell resolve + level) run BEFORE canAttack (single-
    combat checks).

    `spell` is the MagicSpell from the registry, captured in the
    combat_plugin closure — mirrors OpenRune's onApNpcT(spell)."""
    st = session.combat
    if st.dying_ticks >= 0:
        return
    if spell is None:
        child = info["component"] & 0xFFFF
        logger.info(f"[{session.username}] OPNPCT unhandled spell "
                    f"component {info['component'] >> 16}:{child}")
        return
    if session.stats[STAT_MAGIC][0] < spell.level_req:
        _msg(session, MSG_LOW_MAGIC)
        return
    npc = info["npc"]
    if getattr(npc, "dead", False):
        return
    # ── Single-combat gate (OpenRune canAttack, after canCastSpell) ──
    from api.combat.combat_commons import COMBAT_ACTIVECOMBAT_DELAY
    from api.areas.multiway import in_multiway
    _multi = in_multiway(session)
    in_pvn_combat = (st.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick)
    if in_pvn_combat and not _multi:
        if (st.aggressive_npc_index >= 0
                and st.aggressive_npc_index != npc.index):
            _msg(session, "I'm already under attack.")
            return
    if npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick and not _multi:
        if (npc.aggressive_player >= 0
                and npc.aggressive_player != session.player_index):
            _msg(session, "Someone else is fighting that.")
            return
    child = info["component"] & 0xFFFF
    _ensure_npc_hp(npc_combat, npc)
    st.cast_spell = child
    st.target_index = npc.index
    session.player_info_state.set_face_entity(npc.index)
    logger.info(f"[{session.username}] cast-select {spell.name} "
                f"-> {npc.name} (slot {npc.index}, "
                f"hp {npc.hp}/{npc.max_hp})")
    # Create the combat interaction (attack_loop retired — selection
    # alone no longer chases or casts): the interaction processor
    # fires handle_attack_click each tick; with cast_spell set it
    # takes magic mode, holds spell range, and magic_attack's
    # manual-cast one-shot clears cast_spell after the hit (combat
    # then continues with weapon/autocast — OpenRune
    # continueCombatIfAutocast). First-fire setup in
    # handle_attack_click is skipped (target already set), which
    # deliberately preserves cast_spell.
    from engine.interact.interaction_ops import start_npc_attack
    if not start_npc_attack(session, npc, bus):
        st.cast_spell = None
        st.target_index = None
        logger.info(f"[{session.username}]   ↳ cast: no Attack handler "
                    f"for {npc.name} (npc {npc.type_id}) — cancelled")


# ------------------------------------------------------------------
# attack mode
# ------------------------------------------------------------------

def _player_attack_mode(equipment, autocast_slot_to_child, session, st):
    """('melee'|'ranged'|'magic', attack_range). Spell range is the
    strikes' param_2268 = 10. Ranged reach comes from the weapon's profile
    and selected style. Melee reach uses the exclusive rectangle."""
    # Manual spell selection (OPNPCT click) wins over autocast
    if st.cast_spell is not None:
        return ("magic", SPELL_ATTACK_RANGE)
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    if wid in ATLATL_DARTS and session.varps.get_varp(301):
        return ("magic", 1)
    if wid in zoryas_tome.TOME_IDS:
        return ("magic", zoryas_tome.ATTACK_RANGE + (2 if session.varps.get_varp(43) & 3 == 3 else 0))
    # Autocast: rsmod PlayerCommons.attackRange — autocastEnabled &&
    # autocastSpell > 0 -> MAGIC_ATTACK_RANGE. The old
    # `child in ELEMENTAL_SPELLS` filter predates the spell registry;
    # magic_attack's resolve_autocast_spell now validates/clears any
    # unresolvable autocast id itself.
    ac_slot = session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)
    if wid not in ATLATL_DARTS and wid not in ralos.RALOS_IDS \
            and ac_slot > 0 and session.varps.get_varbit(VARBIT_AUTOCAST_SET):
        return ("magic", SPELL_ATTACK_RANGE)
    fx = equipment.weapon_fx(wid)
    # Magic-typed weapon (powered staff) with no spell: attacks with
    # CombatAttack.Staff at the weapon's attackrange (PlayerCommons.
    # weaponAttackRange -> params.attackrange; vanilla param 13 —
    # empirically grounded: shortbow param_13=7, tumekens_shadow
    # param_13=8, matching their live ranges).
    from api.combat.combat_scripts.combat_attack_resolver import (
        get_attack_style, get_attack_type, weapon_attack_range,
    )
    atk_type = get_attack_type(session, equipment)
    if atk_type is not None and atk_type.is_magic:
        rng = equipment.param(wid, PARAM_ATTACKRANGE, 0) if wid else 0
        return ("magic", min(MAX_ATTACK_RANGE, max(1, rng)))
    if fx.category in RANGED_CATEGORIES:
        style = get_attack_style(session, equipment)
        return ("ranged", weapon_attack_range(session, equipment, style))
    return ("melee", NPC_ATTACK_RANGE)


# ------------------------------------------------------------------
# registry-weapon dispatch (Merge 2 Step B)
# ------------------------------------------------------------------

def _registry_weapon_attack(equipment, session, st, npc, weapon,
                            specialized, tick, ranged):
    """Run a registered MeleeWeapon/RangedWeapon impl in place of the
    default swing (OpenRune PvNCombat.attackMelee :92-98 /
    attackRanged :144-150: weaponsReg.getMelee/getRanged).

    Fidelity notes:
      - The weapon-speed attack delay is set BEFORE the impl runs
        (OpenRune setNextAttackDelay precedes the registry dispatch;
        rapid ranged fires one tick faster — WeaponSpeeds.actual).
        Impls may re-set it, exactly like Tumeken's rate-5 override
        on the magic path.
      - The typed CombatAttack is built lazily — only when a
        registered impl exists — so default swings pay no resolver
        overhead (audit note).
      - R6 adaptation (see weapon_registry.py): impls return the
        continue/stop bool; there is no fall-through to the default
        swing on True/False, unlike Kotlin's handled-bool. This
        matches the established get_magic dispatch convention.
    """
    from api.combat.combat_scripts.combat_attack_resolver import (
        combat_stance, get_attack_style, get_attack_type,
        resolve_combat_attack,
    )
    wid = weapon[0] if weapon is not None else None
    fx = equipment.weapon_fx(wid)
    com_mode = session.varps.get_varp(43)
    rapid = ranged and equipment.ranged_fight_style(wid, com_mode).name == "rapid"
    st.action_delay = tick + (max(1, fx.speed - 1) if rapid
                              else fx.speed)
    combat_attack = resolve_combat_attack(
        weapon, get_attack_type(session, equipment),
        get_attack_style(session, equipment), None,
        stance=combat_stance(session))
    return specialized.attack(session, npc, combat_attack, tick=tick)


# ------------------------------------------------------------------
# melee swing
# ------------------------------------------------------------------

def _swing(equipment, npc_combat, session, st, npc, tick, *, equip_ctx=None):
    """One melee swing — OpenRune PvNCombat.attackMelee transcription.

    Sequence (matching OpenRune exactly):
      1. Set next attack delay BEFORE the swing body (OpenRune
         setNextAttackDelay). A future aborted special will still
         consume this delay — documented OSRS behavior.
      2. Player attack anim + sound (playWeaponFx).
      3. Queue NPC retaliation (queueCombatRetaliate, delay 1).
      4. NPC defend anim NOW (combatPlayDefendAnim at swing time).
      5. Roll accuracy + damage.
      6. Grant combat XP on rolled damage capped to remaining HP
         (giveCombatXp at swing time, not at hit landing).
      7. Queue the hit (delay 1 — lands next tick).
    """
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    fx = equipment.weapon_fx(wid)
    com_mode = session.varps.get_varp(43)   # varp 43 com_mode: stance
    atype, style = equipment.stance_type_style(wid, com_mode)

    # 1. Set attack delay BEFORE the swing body (OpenRune
    #    PvNCombat.attackMelee: setNextAttackDelay runs first).
    attack_rate = fx.speed
    st.action_delay = tick + attack_rate

    # TSPS BladeOfSaeldor spends at attack-started, with the blade
    # still charged for the animation and hit roll.
    spent_blade = None
    if wid == blade_of_saeldor.BLADE.charged:
        spent_blade = blade_of_saeldor.start_swing(session, WEARPOS_RIGHTHAND, weapon)

    try:
        # 2. Player attack anim + sound (OpenRune playWeaponFx).
        sequence = equipment.weapon_attack_animation(wid, com_mode, atype, against_npc=True)
        _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
        _synth_sound(session, equipment.melee_attack_sound(wid, com_mode))

        queue_melee_swing(equipment, npc_combat, session, st, npc, tick, atype, style)
    finally:
        if spent_blade is not None:
            blade_of_saeldor.BLADE.finish_depletion(session, WEARPOS_RIGHTHAND, spent_blade, equip_ctx)
    return True


def queue_melee_swing(equipment, npc_combat, session, st, npc, tick, atype, style,
                      *, rolls=1, damage_percent=100):
    """Roll a melee hit and queue the target's normal defend and retaliation."""
    # 3. Queue NPC retaliation (OpenRune queueCombatRetaliate,
    #    delay=1 — fires the tick the hit lands).
    defs = npc_combat.get(npc.type_id)
    # R4 — OpenRune NpcExtensions.queueCombatRetaliate: queue on NPC entity
    npc.retaliate_queue.append((session.player_index, tick + 1))
    st.engaged_npcs.add(npc.index)  # ensure process_retaliates scans it
    # R3 — OpenRune NpcExtensions.queueCombatRetaliate vars
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)

    # 4. NPC defend anim NOW (OpenRune combatPlayDefendAnim at
    #    swing time — the splat appears when the hit lands, but
    #    the flinch plays immediately).
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND)

    # 5. Roll accuracy + damage.
    bonuses = worn_bonuses(equipment, session)
    att_bonus = bonuses[{"stab": PARAM_ATTACK_STAB,
                         "slash": PARAM_ATTACK_SLASH,
                         "crush": PARAM_ATTACK_CRUSH}[atype]]
    atk_roll = melee_attack_roll(
        session.stats[STAT_ATTACK][0], style, att_bonus,
        melee_attack_prayer_pct(session))
    from engine.game.npc_world import npc_effective_level
    def_roll = npc_defence_roll(
        npc_effective_level(npc, defs, "defence"),
        defs.defence_bonus(atype))
    max_hit = melee_max_hit(
        session.stats[STAT_STRENGTH][0], style,
        bonuses[PARAM_MELEE_STRENGTH],
        melee_strength_prayer_pct(session))

    chance = hit_chance(atk_roll, def_roll)
    damage = max(random.randint(0, max_hit) if random.random() < chance else 0
                 for _ in range(rolls)) * damage_percent // 100

    # 6. Grant combat XP (OpenRune giveCombatXp — at swing time,
    #    capped to the target's remaining HP).
    add_combat_xp(session, style, min(damage, npc.hp))

    # 7. Queue the hit (delay 1 — lands next tick).
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=1,
        hit_type=HitType.MELEE, source_index=session.player_index))

    logger.info(f"[{session.username}] swing ({atype}/{style}) vs {npc.name}: "
                f"atk={atk_roll} def={def_roll} "
                f"p={chance:.3f} "
                f"max={max_hit} dmg={damage} "
                f"next_swing=tick {st.action_delay}")


# ------------------------------------------------------------------
# magic attack dispatch (absorbed from pvn_combat.py at Merge 2 —
# Phase 5b of magic port; mirrors the magic branches of OpenRune
# PvNCombat.kt: attackMagicSpell / attackMagicStaff. Adaptation
# notes preserved from the source module:
#   - canAttack + isAttackDelayed happen upstream (the action_delay
#     gate and target checks run before mode dispatch).
#   - Special attacks (specialAttackType Weapon/Shield) are not yet
#     ported — the dispatch position is preserved.
#   - Legacy parity kept: an unresolvable spell stops combat (legacy
#     swing_magic R6 behavior).
# ------------------------------------------------------------------

def attack(server, session, st, npc, combat_attack, tick):
    """PvNCombat.attack dispatch. Returns the R6 continue/stop bool for
    Spell/Staff attacks, or None for Melee/Ranged (caller handles)."""
    if isinstance(combat_attack, CombatAttack.Spell):
        return attack_magic_spell(server, session, st, npc,
                                  combat_attack, tick)
    if isinstance(combat_attack, CombatAttack.Staff):
        return attack_magic_staff(server, session, st, npc,
                                  combat_attack, tick)
    return None


def attack_magic_spell(server, session, st, npc, combat_attack, tick):
    """OpenRune PvNCombat.attackMagicSpell: rate-5 delay first, then
    SpellAttackRegistry dispatch; unregistered spells stop combat with
    the official message."""
    st.action_delay = tick + MAGIC_SPELL_ATTACK_RATE
    impl = server.spell_attack_registry.get(combat_attack.spell.obj)
    if impl is not None:
        return impl.attack(session, npc, combat_attack, tick=tick)
    # All magic spell attacks must be registered in SpellAttackRegistry.
    cancel(session)
    _mes(session, MSG_SPELL_UNREGISTERED)
    return False


def attack_magic_staff(server, session, st, npc, combat_attack, tick):
    """OpenRune PvNCombat.attackMagicStaff: rate-4 delay first, then
    WeaponRegistry dispatch; powered staves without a registered
    MagicWeapon stop combat with the official message. (Special
    attack hooks land with the specials port.)"""
    impl = server.weapon_registry.get_magic(combat_attack.weapon)
    if impl is None or not impl.owns_attack_delay:
        st.action_delay = tick + MAGIC_STAFF_ATTACK_RATE
    if impl is not None:
        return impl.attack(session, npc, combat_attack, tick=tick)
    cancel(session)
    _mes(session, MSG_STAFF_UNREGISTERED)
    return False


def magic_attack(server, equipment, session, st, npc, tick):
    """attack_loop adapter for mode == "magic". Returns the R6 bool,
    or None when the attack layer is unavailable (caller stops combat;
    the legacy swing_magic fallback was retired at S4)."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if st.cast_spell is None and weapon and weapon[0] in zoryas_tome.TOME_IDS:
        from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
        from api.combat.combat_commons import MagicAttackStyle
        style = MagicAttackStyle.from_style(get_attack_style(session, equipment))
        attack = CombatAttack.Staff(weapon, style or MagicAttackStyle.Accurate)
        return attack_magic_staff(server, session, st, npc, attack, tick)

    registry = getattr(server, "magic_spell_registry", None)
    rune_manager = getattr(server, "magic_rune_manager", None)
    attack_registry = getattr(server, "spell_attack_registry", None)
    if registry is None or rune_manager is None or attack_registry is None:
        return None

    from api.combat.combat_scripts.combat_attack_resolver import (
        defensive_casting, resolve_autocast_spell, resolve_combat_attack,
    )
    from api.combat.combat_scripts.spells_fx_data import SPELLBOOK_INTERFACE

    # Resolve spell: manual OPNPCT selection wins, else autocast
    # (mirrors legacy swing_magic resolution order).
    spell_child = st.cast_spell
    is_autocast = spell_child is None
    if is_autocast:
        spell = resolve_autocast_spell(
            session, registry, rune_manager,
            autocast_weapons=getattr(server, "autocast_weapons", None))
        # resolve_autocast_spell clears autocast varbits on failure.
    else:
        spell = registry.get_by_component(
            (SPELLBOOK_INTERFACE << 16) | spell_child)
        if spell is None:
            logger.info("combat_pvn: unregistered manual spell "
                        "component 218:%s", spell_child)

    if spell is None:
        if not is_autocast:
            st.cast_spell = None        # revert to the weapon
            return False                # R6: stopCombat
        # No spell resolved — the weapon itself may attack with magic
        # (powered staff -> CombatAttack.Staff), mirroring OpenRune
        # PlayerCommons.resolveCombatAttack's `type?.isMagic == true`
        # branch. Only clear-and-stop when the weapon is not
        # magic-typed either.
        from api.combat.combat_scripts.combat_attack_resolver import (
            get_attack_style, get_attack_type,
        )
        weapon = session.worn[WEARPOS_RIGHTHAND]
        atk_type = get_attack_type(session, equipment)
        if weapon is not None and atk_type is not None \
                and atk_type.is_magic:
            combat_attack = resolve_combat_attack(
                weapon, atk_type, get_attack_style(session, equipment),
                None)
            return attack(server, session, st, npc, combat_attack, tick)
        session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
        session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
        return False                    # R6: stopCombat

    # OpenRune continueCombatIfAutocast semantics: manual casts stop
    # after one successful cast — clear the selection now so the next
    # tick's mode detection reverts to the weapon (legacy parity).
    if not is_autocast:
        st.cast_spell = None

    weapon = session.worn[WEARPOS_RIGHTHAND]
    combat_attack = resolve_combat_attack(
        weapon, None, None, spell,
        defensive=(is_autocast and defensive_casting(session)))
    return attack(server, session, st, npc, combat_attack, tick)


def _mes(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)

# ------------------------------------------------------------------
# ranged swing (absorbed from combat_ranged.py at Merge 2 — extracted
# from CombatSystem Phase 2b: _swing_ranged; the ammo gate/consumption
# now live in api/combat/combat_manager/ranged_ammo.py)
# ------------------------------------------------------------------

def swing_ranged(equipment, npc_combat, session, st, npc, tick, *, equip_ctx=None,
                 pipe_special=False, rapid_burst=None, burns=None, division=None):
    """One ranged swing — rsmod PvNCombat.attackRanged transcription:
    ammo gate (quiver item with a proj_travel), weapon anim + sound,
    launch spotanim on the shooter at height 96, projectile, ammo
    consumed (1-in-5 lands at the target's tile —
    RangedAmmoManager.useAmmo:141 randomBoolean(5), the ground drop
    spawned immediately rather than at arrival, documented), rolls
    vs the NPC's defence_ranged, XP at swing on capped damage
    (Accurate/Rapid ranged x4, Longrange ranged x2 + def x2, hp
    x1.33), the hit + retaliation queued at the flight delay
    (queueRangedHit: retaliationDelay defaults to hitDelay), and
    the target's defend anim at clientDelay."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if weapon is not None and weapon[0] == ralos.CHARGED:
        weapon = ralos.normalize_weapon(session, WEARPOS_RIGHTHAND, equip_ctx)
    wid = weapon[0] if weapon is not None else None
    ascension = wid == ASCENSION_CROSSBOWS
    atlatl = wid in ATLATL_DARTS
    ralos_shot = wid in ralos.RALOS_IDS
    charged_throw = wid == ralos.CHARGED
    fx = equipment.weapon_fx(wid)
    style = equipment.ranged_fight_style(wid, session.varps.get_varp(43))
    rstyle = style.name

    quiver = session.worn[WEARPOS_QUIVER]
    ranged_weapon = RANGED_WEAPONS.get(wid)
    quiver_pipe = ranged_weapon is not None and ranged_weapon.projectile_type == "blowpipe"
    thrown = fx.category == "Thrown" and not quiver_pipe
    weapon_slot_ammo = thrown or (ranged_weapon is not None and ranged_weapon.uses_weapon_slot_ammo(wid))
    ammo = weapon if weapon_slot_ammo else quiver
    # Validate compatibility before looking up projectile graphics.
    if not check_ammo(equipment, session, wid, ammo):
        return False
    pipe = PIPES.get(wid)
    profile = None
    launch_height = SPOT_LAUNCH_HEIGHT
    if pipe is not None:
        profile = registered_shot_profile(wid, "thrown")
        travel = DARTS[BlowpipeState.read(weapon).dart_id][1]
        launch = None
        cfg = profile.projectile
        if pipe_special:
            cfg = cfg._replace(start_height=160, end_height=140, delay=40)
    elif quiver_pipe:
        profile = registered_shot_profile(wid, "blowpipe")
        travel, launch = DART_AMMUNITION[ammo[0]].projectile_id, None
        cfg = profile.projectile
    else:
        travel, launch = (equipment.ammo_fx(ammo[0])
                          if ammo is not None else (None, None))
        cfg = PROJ_BY_NAME.get(fx.proj_anim)
        if ammo is None or ammo[1] <= 0 or travel is None or cfg is None:
            _msg(session, MSG_NO_AMMO)
            return False
        if ranged_weapon is not None:
            profile = registered_shot_profile(wid, ranged_weapon.projectile_type)
            cfg = profile.projectile
            launch_height = profile.launch_height
            if profile.travel_graphic is not None:
                travel = profile.travel_graphic
                launch = profile.launch_graphic

    # Set attack delay BEFORE the swing body (OpenRune
    # PvNCombat.attackRanged: setNextAttackDelay runs first).
    # Rapid fires one tick faster (OpenRune WeaponSpeeds.actual:
    # if RapidRanged max(1, baseSpeed - 1) else baseSpeed).
    attack_rate = max(1, fx.speed - 1) if rstyle == "rapid" \
        else fx.speed
    st.action_delay = tick + attack_rate
    sequence = equipment.weapon_attack_animation(wid, style.child, "range", against_npc=True)
    if pipe_special:
        sequence = 876
    elif ascension:
        sequence = shot_animation(st, sequence)
    _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
    double_shot = wid in _DOUBLE_SHOT_WEAPONS
    if double_shot:
        # Swap in the double_<ammo>_arrow_launch variant, as the spec
        # path does. Falls back to the single graphic if this ammo has
        # no double variant.
        from content.combat.spec_attack_registry import get_ammo_projectile
        _ap = get_ammo_projectile(ammo[0])
        if _ap is not None and _ap.double_id is not None:
            launch = _ap.double_id
    if launch is not None:
        _send_player_spotanim(session, launch,
                              height=launch_height, delay=0)

    size = npc.size
    nx = min(max(session.cur_x, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(session.cur_z, npc.cur_z), npc.cur_z + size - 1)
    dist = max(abs(session.cur_x - nx), abs(session.cur_z - nz))
    end_time = 60 if pipe_special else proj_end_time(cfg, dist)
    if profile is not None:
        # TSPS CombatFactory.hitProcessingDelay adds one tick for an NPC target.
        hit_distance = dist
        if ralos_shot:
            # The item method uses tile-to-tile timing for its hits.
            hit_distance = max(abs(session.cur_x - npc.cur_x), abs(session.cur_z - npc.cur_z))
        hit_delay = profile.hit_delay(hit_distance) + 1
        if profile.landing_offset is not None:
            end_time = profile.landing_offset + 30 * (hit_delay - 1)
    else:
        hit_delay = proj_hit_delay(end_time)
    projectile = ProjAnim.from_type(
        cfg,
        spotanim=travel,
        end_time=end_time,
        source_index=-(session.player_index + 1),
        target_index=npc.index + 1,
        start_coord=(npc.level, session.cur_x, session.cur_z),
        end_coord=(npc.level, npc.cur_x, npc.cur_z),
    )
    _broadcast_proj_anim(session, projectile)
    _synth_sound(session, style.launch_sound)
    if rapid_burst is not None:
        _play_player_anim(session, st, rapid_burst.seq_id, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, rapid_burst.player_spotanim_id)
    if division is not None:
        division_special.play_special(session, st, charged_throw)
    if pipe_special:
        _synth_sound(session, 800)
    ammo_slot = WEARPOS_RIGHTHAND if weapon_slot_ammo else WEARPOS_QUIVER
    defs = npc_combat.get(npc.type_id)

    # --- PvN ranged formula services (attribute pipeline) ---
    # When the services are available (constructed at boot), they
    # handle effective-level, base-roll, and ALL weapon-passive
    # modifiers (T-bow, DHC, crystal set, etc.).  INTERIM fallback:
    # bare formula functions (no weapon passives).
    #
    # Lifted into a closure so a double-shot weapon can roll each arrow
    # independently without duplicating the branch. Single-shot weapons
    # call it exactly once, as before.
    accuracy_multiplier = 2.0 if pipe_special else 1.0
    damage_multiplier = 1.5 if pipe_special else 1.0
    if rapid_burst is not None:
        accuracy_multiplier = rapid_burst.accuracy_mult
        damage_multiplier = rapid_burst.damage_mult
    if division is not None:
        accuracy_multiplier = division.accuracy_mult

    def _roll_shot(projected_defence=None):
        _acc = getattr(npc_combat, '_pvn_ranged_accuracy', None)
        _mhit = getattr(npc_combat, '_pvn_ranged_max_hit', None)
        if _acc is not None and _mhit is not None:
            strength = {"special_multiplier": damage_multiplier} if damage_multiplier != 1 else {}
            accuracy = {"special_multiplier": accuracy_multiplier} if accuracy_multiplier != 1 else {}
            if projected_defence is not None:
                accuracy["defence_level"] = projected_defence
            _max = _mhit.get_max_hit(session, npc, style.attack_type, rstyle, **strength)
            if ralos_shot:
                _max = _max * 3 // 4
            if _acc.roll_ranged_accuracy(session, npc, style.attack_type, rstyle, **accuracy):
                return _max, random.randint(0, _max), True
            return _max, 0, False
        # INTERIM — bare formulas, no weapon passives
        bonuses = worn_bonuses(equipment, session)
        atk_roll = player_ranged_attack_roll(
            session.stats[STAT_RANGED][0], rstyle,
            bonuses[PARAM_ATTACK_RANGED],
            ranged_attack_prayer_pct(session))
        from engine.game.npc_world import npc_effective_level
        defence = (npc_effective_level(npc, defs, "defence")
                   if projected_defence is None else projected_defence)
        def_roll = npc_defence_roll(defence, ranged_defence_bonus(defs, style.attack_type))
        _max = player_ranged_max_hit(
            session.stats[STAT_STRENGTH if atlatl else STAT_RANGED][0], rstyle,
            bonuses[PARAM_MELEE_STRENGTH if atlatl else PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session))
        atk_roll = int(atk_roll * accuracy_multiplier)
        _max = int(_max * damage_multiplier)
        if ralos_shot:
            _max = _max * 3 // 4
        if random.random() < hit_chance(atk_roll, def_roll):
            return _max, random.randint(0, _max), True
        return _max, 0, False

    max_hit, damage, accurate = _roll_shot()
    if rapid_burst is not None or ralos_shot:
        damage = min(damage, npc.hp)
    extra_splats = ()
    if charged_throw:
        defence = division_special.projected_defence(npc, defs, damage) if division else None
        _, second_damage, second_accurate = _roll_shot(defence)
        extra_splats = (min(second_damage, npc.hp - damage),)
        accurate = accurate or second_accurate
    on_land = None
    poison_severity = 0
    bind_hit_to_target = atlatl or ralos_shot
    bolt_chance = bolt_effect_chance_multiplier(wid, weapon_interface(wid))
    if bolt_chance and ammo_slot == WEARPOS_QUIVER:
        damage, on_land, poison_severity = roll_bolt_effect(
            equipment, npc_combat, session, npc, wid, ammo[0], max_hit, accurate, damage, bolt_chance)
        damage = min(damage, npc.hp)
        bind_hit_to_target = on_land is not None or poison_severity > 0
    if atlatl and accurate:
        on_land = atlatl_impact(session, burns)
    if pipe_special and accurate and damage >= 2:
        heal = damage // 2

        def on_land(session, _state, _npc, _applied, _tick):
            from content.consumables.consumables import _heal
            _heal(session, heal)
    add_ranged_xp(session, rstyle, min(damage, npc.hp) + sum(extra_splats))
    venom_target = ((npc, getattr(npc, "spawn_generation", 0))
                    if pipe is not None and pipe.venomous and accurate and damage > 0 else None)
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=hit_delay,
        hit_type=HitType.RANGED, source_index=session.player_index, on_land=on_land,
        venom_target=venom_target,
        target_life=(npc, npc.spawn_generation) if bind_hit_to_target else None,
        poison_severity=poison_severity,
        extra_splats=extra_splats,
        on_splats_land=division_special.impact_effect(npc_combat, accurate) if division else None))
    if rapid_burst is not None:
        # PendingHit reveals Rapid Burst's second roll one tick after the first.
        _, next_damage, _ = _roll_shot()
        next_damage = min(next_damage, npc.hp - damage)
        add_ranged_xp(session, rstyle, next_damage)
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=next_damage, delay=hit_delay + 1,
            hit_type=HitType.RANGED, source_index=session.player_index))
    # TSPS RangedCombatMethod.finished pays for the shot after rolling it.
    ready = True
    if pipe is not None:
        ready = spend_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx=equip_ctx)
    elif ralos_shot:
        ralos.spend_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx)
    elif wid in CROSSBOW_WEAPONS or wid == SCORCHING_BOW:
        # An empty quiver is reported when the next swing checks ammunition.
        spend_quiver_shot(session, npc, ammo_slot, tick + hit_delay)
    elif quiver_pipe or atlatl:
        spend_quiver_shot(session, npc, ammo_slot, tick + hit_delay)
        ready = check_ammo(equipment, session, wid, session.worn[ammo_slot])
    elif ranged_weapon is None or ranged_weapon.spends_ammo:
        consume_ammo(session, npc, ammo_slot, equip_ctx=equip_ctx)

    # Second arrow. Same delay as the first, so both splats land on one
    # tick and stack (npc.hitsplats is a list; npc_info writes limit=4).
    # The projectile is offset a few client cycles purely so the two
    # arrows are visibly distinct in flight.
    if double_shot and session.worn[
            WEARPOS_RIGHTHAND if thrown else WEARPOS_QUIVER] is not None:
        _cfg2 = (cfg[0], cfg[1], cfg[2] + _DOUBLE_SHOT_VISUAL_STAGGER) \
            + tuple(cfg[3:])
        projectile = ProjAnim.from_type(
            _cfg2,
            spotanim=travel,
            end_time=proj_end_time(_cfg2, dist),
            source_index=-(session.player_index + 1),
            target_index=npc.index + 1,
            start_coord=(npc.level, session.cur_x, session.cur_z),
            end_coord=(npc.level, npc.cur_x, npc.cur_z),
        )
        _broadcast_proj_anim(session, projectile)
        _max2, damage2, _accurate2 = _roll_shot()
        add_ranged_xp(session, rstyle, min(damage2, npc.hp))
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage2, delay=hit_delay,
            hit_type=HitType.RANGED, source_index=session.player_index))
        consume_ammo(session, npc, ammo_slot)
        logger.info(f"[{session.username}]   2nd arrow: dmg={damage2}")
    # R4 — OpenRune NpcExtensions.queueCombatRetaliate: queue on NPC entity
    npc.retaliate_queue.append((session.player_index, tick + hit_delay))
    st.engaged_npcs.add(npc.index)  # ensure process_retaliates scans it
    # R3 — OpenRune NpcExtensions.queueCombatRetaliate vars
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND,
                        delay=end_time)
    logger.info(f"[{session.username}] shoot "
                f"{equipment.name(wid)} ({rstyle}) vs "
                f"{npc.name}: dist={dist} hitDelay={hit_delay}t "
                f"max={max_hit} dmg={damage}")
    if wid == BOW_OF_FAERDHINEN:
        return bow_of_faerdhinen.finish_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx)
    return ready

_swing_ranged = swing_ranged


# Weapons that fire twice on a NORMAL attack (not just the spec). The
# dark bow is the only one in OSRS — hence the darkbow_doublefire synth
# and the double_<ammo>_arrow_launch spotanim family (1104-1114).
# Two arrows consumed, two independent rolls, both landing on the same
# tick so the hitsplats stack.
_DOUBLE_SHOT_WEAPONS = frozenset((
    11235,   # darkbow
    12765,   # darkbow_green
    12766,   # darkbow_blue
    12767,   # darkbow_yellow
    12768,   # darkbow_white
    27853,   # bh_darkbow_imbue
))

# Client cycles between the two arrows leaving the bow. Cosmetic only —
# the hits land together regardless. Matches the spec path's
# _DBOW_VISUAL_STAGGER.
_DOUBLE_SHOT_VISUAL_STAGGER = 6
