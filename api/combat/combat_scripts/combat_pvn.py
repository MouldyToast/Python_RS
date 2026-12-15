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
    NPC_ATTACK_RANGE, PendingHit,
    VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL, cancel,
)
from api.combat.combat_weapon.ascension_crossbows import (
    ASCENSION_CROSSBOWS, shot_animation,
)
from api.combat.combat_weapon.weapon_attack_animations import weapon_interface
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_RANGED, PARAM_MELEE_STRENGTH,
    PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.npc.combat_npc_defs import _ensure_npc_hp, ranged_defence_bonus
from api.combat.combat_manager.ranged_ammo import (
    ETHER_BOWS, check_ammo, shot_ammo, spend_quiver_shot, spend_weapon_charge,
)
from api.combat.ranged.blowpipe import BlowpipeState, DARTS, PIPES, spend_shot
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN
from api.combat.ranged.ranged_data import (
    CRYSTAL_BOWS, DARK_BOW_WEAPONS, DART_AMMUNITION, EMPTY_CRYSTAL_BOW_COPIES, RANGED_WEAPONS,
)
from api.combat.combat_position import edge_distance
from api.combat.method.impl.melee_combat_method import melee_rolls
from api.combat.method.impl.ranged_combat_method import ranged_launches, start_graphic
from api.combat.weapon_profile import bolt_effect_chance_multiplier, ranged_profile
from content.combat.enchanted_bolts import roll_bolt_effect
from content.items.eclipse_atlatl import ATLATL_DARTS, impact_effect as atlatl_impact
from content.combat.effects import osmumtens_fang
from content.combat.specials import dark_bow, soulreaper_axe, toxic_blowpipe
from content.items import blade_of_saeldor, bow_of_faerdhinen
from content.items import tonalztics_of_ralos as ralos
from content.items import tumekens_shadow, zoryas_tome
from content.combat.specials import tonalztics_of_ralos as division_special
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim, _send_player_spotanim,
    _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import (
    STAT_MAGIC, STAT_RANGED, STAT_STRENGTH,
    add_combat_xp, add_ranged_xp,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance,
    npc_defence_roll, player_ranged_attack_roll, player_ranged_max_hit,
)
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach_strategy import bounds_collide, melee_reached
from engine.game.movement import clear_route, set_route
from api.combat.combat_formulas.prayer_bonuses import (
    ranged_attack_prayer_pct, ranged_strength_prayer_pct,
)
from api.combat.combat_weapon.combat_equipment import PARAM_ATTACKRANGE
from api.combat.combat_scripts.spells_fx_data import (
    MSG_LOW_MAGIC, SPELL_ATTACK_RANGE,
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
        equipment, autocast_slot_to_child, session, st, getattr(server, "weapon_registry", None))

    # ── Tell the interaction processor our range ──
    # Bare assignment, NOT set_ap_range: rsmod PvNCombatScript.
    # attemptCombatAp calls apRange() only on the paths that DECLINE to
    # attack. Calling it after acting makes the processor re-route the
    # player toward the target between swings.
    adjacent_melee = mode == "melee" and attack_range == 1
    _ap = -1 if adjacent_melee else attack_range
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
    if adjacent_melee:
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
        # CombatRange.reaches uses projectile clipping for extended melee.
        # Recheck here because an adjacent op can bypass the approach test.
        out_of_range = max(abs(px - nx), abs(pz - nz)) > attack_range
        if out_of_range or (mode == "melee" and collision is not None and not has_line_of_sight(
                collision, session.cur_level, px, pz, npc.cur_x, npc.cur_z, 1, 1, size, size)):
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

def _player_attack_mode(equipment, autocast_slot_to_child, session, st, weapon_registry=None):
    """('melee'|'ranged'|'magic', attack_range). Spell range is the
    strikes' param_2268 = 10. Ranged reach comes from the weapon's profile
    and selected style. Extended melee checks projectile clipping."""
    # Manual spell selection (OPNPCT click) wins over autocast
    if st.cast_spell is not None:
        return ("magic", SPELL_ATTACK_RANGE)
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    if wid in ATLATL_DARTS and session.varps.get_varp(301):
        return ("magic", 1)
    get_magic = getattr(weapon_registry, "get_magic", None)
    staff = get_magic(weapon) if get_magic is not None else None
    if staff is not None and staff.attack_range is not None:
        return ("magic", staff.attack_range + (2 if session.varps.get_varp(43) & 3 == 3 else 0))
    if wid in zoryas_tome.TOME_IDS or wid in tumekens_shadow.WEAPON_IDS:
        powered_staff = zoryas_tome if wid in zoryas_tome.TOME_IDS else tumekens_shadow
        return ("magic", powered_staff.ATTACK_RANGE + (2 if session.varps.get_varp(43) & 3 == 3 else 0))
    from content.combat.specials.accursed_sceptre import is_armed, attack_distance
    if is_armed(session, wid):
        return "magic", attack_distance(session, equipment, wid)
    # Autocast: rsmod PlayerCommons.attackRange — autocastEnabled &&
    # autocastSpell > 0 -> MAGIC_ATTACK_RANGE. The old
    # `child in ELEMENTAL_SPELLS` filter predates the spell registry;
    # magic_attack's resolve_autocast_spell now validates/clears any
    # unresolvable autocast id itself.
    ac_slot = session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)
    if wid not in ATLATL_DARTS and wid not in ralos.RALOS_IDS \
            and ac_slot > 0 and session.varps.get_varbit(VARBIT_AUTOCAST_SET):
        return ("magic", SPELL_ATTACK_RANGE)
    # Magic-typed weapon (powered staff) with no spell: attacks with
    # CombatAttack.Staff at the weapon's attackrange (PlayerCommons.
    # weaponAttackRange -> params.attackrange; vanilla param 13 —
    # empirically grounded: shortbow param_13=7, tumekens_shadow
    # param_13=8, matching their live ranges).
    from api.combat.combat_scripts.combat_attack_resolver import (
        get_attack_style, get_attack_type, weapon_attack_range,
    )
    atk_type = get_attack_type(session, equipment)
    if weapon_interface(wid) == "POWERED_STAFF" or (atk_type is not None and atk_type.is_magic):
        rng = equipment.param(wid, PARAM_ATTACKRANGE, 0) if wid else 0
        return ("magic", min(MAX_ATTACK_RANGE, max(1, rng)))
    # A tab alone does not register a ranged combat method. Keep empty
    # variants on the ammo gate so their charge handlers can explain the failure.
    if wid in RANGED_WEAPONS or wid in PIPES or wid in EMPTY_CRYSTAL_BOW_COPIES:
        style = get_attack_style(session, equipment)
        return ("ranged", weapon_attack_range(session, equipment, style))
    if weapon_interface(wid) == "HALBERD":
        return ("melee", equipment.weapon_fx(wid).attack_range)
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
                      *, rolls=1, damage_percent=100, eviscerate=False, behead_stacks=None, bind_target=False):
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
    soulreaper = soulreaper_axe.wields_axe(session)
    strength_percent_bonus = (soulreaper_axe.strength_percent_bonus(session, behead_stacks is not None)
                              if soulreaper else 0)
    atk_roll, def_roll, max_hit = melee_rolls(
        equipment, session, npc, defs, atype, style, strength_percent_bonus=strength_percent_bonus,
    )

    chance = hit_chance(atk_roll, def_roll)
    fang = osmumtens_fang.fang_wielder(equipment, session)
    if fang:
        damage = osmumtens_fang.roll_damage(
            session, atype, atk_roll, def_roll, max_hit, eviscerate=eviscerate)
        damage = min(npc.hp, damage)
    elif soulreaper:
        damage = soulreaper_axe.roll_damage(atk_roll, def_roll, max_hit, behead_stacks)
        soulreaper_axe.after_hit_rolled(session, tick, behead_stacks is not None)
        damage = min(npc.hp, damage)
    else:
        damage = max(random.randint(0, max_hit) if random.random() < chance else 0
                     for _ in range(rolls)) * damage_percent // 100

    # 6. Grant combat XP (OpenRune giveCombatXp — at swing time,
    #    capped to the target's remaining HP).
    add_combat_xp(session, style, min(damage, npc.hp))

    # 7. Queue the hit (delay 1 — lands next tick).
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=1,
        hit_type=HitType.MELEE, source_index=session.player_index,
        target_life=(npc, npc.spawn_generation) if bind_target or fang or soulreaper else None))

    logger.info(f"[{session.username}] swing ({atype}/{style}) vs {npc.name}: "
                f"atk={atk_roll} def={def_roll} "
                f"base_p={chance:.3f} "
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
        from content.items.accursed_sceptre import finish_spell_cast
        try:
            return impl.attack(session, npc, combat_attack, tick=tick)
        finally:
            finish_spell_cast(session)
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
    weapon_registry = getattr(server, "weapon_registry", None)
    get_magic = getattr(weapon_registry, "get_magic", None)
    staff = get_magic(weapon) if get_magic is not None else None
    if st.cast_spell is None and weapon and (
            staff is not None or weapon[0] in zoryas_tome.TOME_IDS | tumekens_shadow.WEAPON_IDS):
        from api.combat.combat_scripts.combat_attack_resolver import get_attack_style
        from api.combat.combat_commons import MagicAttackStyle
        style = MagicAttackStyle.from_style(get_attack_style(session, equipment))
        staff_attack = CombatAttack.Staff(weapon, style or MagicAttackStyle.Accurate)
        return attack_magic_staff(server, session, st, npc, staff_attack, tick)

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
                 pipe_special=None, energy_after=None, rapid_burst=None,
                 burns=None, division=None, after_hits=None):
    """Validate ammo, launch the ranged attack, queue its hits, and pay for the shots."""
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

    ranged_weapon = RANGED_WEAPONS.get(wid)
    quiver_pipe = ranged_weapon is not None and ranged_weapon.projectile_type == "blowpipe"
    ammo_slot, ammo, ammo_id = shot_ammo(wid, session.worn)
    # Registered blowpipe methods already validated the fired stack in can_attack.
    if pipe_special is None and rapid_burst is None and not check_ammo(equipment, session, wid, ammo):
        return False
    pipe = PIPES.get(wid)
    interface = weapon_interface(wid)
    projectile_type = ranged_weapon.projectile_type if ranged_weapon is not None else None
    weapon_profile = ranged_profile(wid, interface, "thrown" if pipe is not None else projectile_type)
    if weapon_profile is None:
        return False
    shot_count = min(weapon_profile.ammo_required, ammo[1])
    profiles = weapon_profile.shots[:shot_count]
    profile = profiles[0]
    launch_height = profile.launch_height
    if pipe is not None:
        travel = DARTS[BlowpipeState.read(weapon).dart_id][1]
        launch = None
    elif quiver_pipe:
        travel, launch = DART_AMMUNITION[ammo[0]].projectile_id, None
    else:
        travel, launch = equipment.ammo_fx(ammo_id)
        if profile.travel_graphic is not None:
            travel, launch = profile.travel_graphic, profile.launch_graphic
        if weapon_profile.double_start_graphic and shot_count > 1:
            launch = start_graphic(ammo_id, launch)
        if travel is None:
            _msg(session, MSG_NO_AMMO)
            return False

    # Set attack delay BEFORE the swing body (OpenRune
    # PvNCombat.attackRanged: setNextAttackDelay runs first).
    # Rapid fires one tick faster (OpenRune WeaponSpeeds.actual:
    # if RapidRanged max(1, baseSpeed - 1) else baseSpeed).
    attack_rate = max(1, fx.speed - 1) if rstyle == "rapid" \
        else fx.speed
    st.action_delay = tick + attack_rate
    sequence = equipment.weapon_attack_animation(wid, style.child, "range", against_npc=True)
    if wid in DARK_BOW_WEAPONS:
        dark_bow.play_target_doublefire(session, npc, single=shot_count == 1)
    if pipe_special is not None:
        sequence = pipe_special.seq_id
    elif ascension:
        sequence = shot_animation(st, sequence)
    _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
    if launch is not None:
        _send_player_spotanim(session, launch, height=launch_height, delay=0)

    dist = edge_distance(session, npc)
    # Ralos uses tile-to-tile timing for its hits.
    hit_distance = max(abs(session.cur_x - npc.cur_x), abs(session.cur_z - npc.cur_z)) if ralos_shot else dist
    if pipe_special is not None:
        launches = ((toxic_blowpipe.dart_shot(session, npc, travel), profile.hit_delay(dist) + 1),)
    else:
        launches = tuple(ranged_launches(session, npc, profiles, travel, dist, hit_distance))
    for projectile, _ in launches:
        _broadcast_proj_anim(session, projectile, target=npc)
    first_projectile, hit_delay = launches[0]
    end_time = first_projectile.end_time
    if pipe_special is not None:
        toxic_blowpipe.play_sounds_and_drain(session, pipe_special, energy_after)
    else:
        sound = weapon_profile.single_fire_sound if shot_count == 1 else None
        _synth_sound(session, style.launch_sound if sound is None else sound)
    if rapid_burst is not None:
        _play_player_anim(session, st, rapid_burst.seq_id, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, rapid_burst.player_spotanim_id)
    if division is not None:
        division_special.play_special(session, st, charged_throw)
    defs = npc_combat.get(npc.type_id)

    # --- PvN ranged formula services (attribute pipeline) ---
    # When the services are available (constructed at boot), they
    # handle effective-level, base-roll, and ALL weapon-passive
    # modifiers (T-bow, DHC, crystal set, etc.).  INTERIM fallback:
    # bare formula functions (no weapon passives).
    #
    # Each arrow rolls with the ammunition still equipped.
    special = pipe_special or rapid_burst
    accuracy_multiplier = special.accuracy_mult if special else 1.0
    damage_multiplier = special.damage_mult if special else 1.0
    if division is not None:
        accuracy_multiplier = division.accuracy_mult

    def _roll_damage(maximum):
        damage = random.randint(0, maximum)
        # CombatFactory.rollHitDamage promotes accurate zeroes before defences.
        return max(1, damage) if special is not None and maximum > 0 else damage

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
                return _max, _roll_damage(_max), True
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
            return _max, _roll_damage(_max), True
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
    bind_hit_to_target = atlatl or ralos_shot or after_hits is not None or special is not None
    bolt_chance = bolt_effect_chance_multiplier(wid, interface)
    if bolt_chance and ammo_slot == WEARPOS_QUIVER:
        damage, on_land, poison_severity = roll_bolt_effect(
            equipment, npc_combat, session, npc, wid, ammo[0], max_hit, accurate, damage, bolt_chance)
        damage = min(damage, npc.hp)
        bind_hit_to_target = on_land is not None or poison_severity > 0
    if atlatl and accurate:
        on_land = atlatl_impact(session, burns)
    if pipe_special is not None and accurate:
        on_land = toxic_blowpipe.impact_effect(damage)
    add_ranged_xp(session, rstyle, min(damage, npc.hp) + sum(extra_splats))
    venom_target = ((npc, getattr(npc, "spawn_generation", 0))
                    if pipe is not None and pipe.venomous and accurate and damage > 0 else None)
    target_life = (npc, getattr(npc, "spawn_generation", 0)) if bind_hit_to_target else None
    st.pending_hits.append(PendingHit(
        target_index=npc.index, damage=damage, delay=hit_delay,
        hit_type=HitType.RANGED, source_index=session.player_index, on_land=on_land,
        venom_target=venom_target,
        target_life=target_life,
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
            hit_type=HitType.RANGED, source_index=session.player_index, target_life=target_life))
    for _, next_delay in launches[1:]:
        _, next_damage, _ = _roll_shot()
        add_ranged_xp(session, rstyle, min(next_damage, npc.hp))
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=next_damage, delay=next_delay,
            hit_type=HitType.RANGED, source_index=session.player_index))

    if after_hits is not None:
        after_hits(session, st, npc, style, tick, end_time, hit_delay)

    # TSPS RangedCombatMethod.finished pays for the shot after rolling it.
    ready = True
    if pipe is not None:
        ready = spend_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx=equip_ctx)
    elif ralos_shot:
        ralos.spend_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx)
    elif wid in CRYSTAL_BOWS or wid in ETHER_BOWS:
        spend_weapon_charge(session, ammo_slot, weapon, equip_ctx)
    elif ranged_weapon.spends_ammo:
        landing_tick = tick + max(delay for _, delay in launches)
        if ammo_slot == WEARPOS_RIGHTHAND:
            spend_quiver_shot(session, npc, ammo_slot, landing_tick, equip_ctx=equip_ctx)
        elif shot_count > 1:
            spend_quiver_shot(session, npc, ammo_slot, landing_tick, amount=shot_count)
        else:
            spend_quiver_shot(session, npc, ammo_slot, landing_tick)
        if quiver_pipe or atlatl:
            ready = check_ammo(equipment, session, wid, session.worn[ammo_slot])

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
