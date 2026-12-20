__all__ = [
    "_player_attack_mode",
    "_swing",
    "_swing_ranged",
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
from engine.interact.interaction_ops import start_npc_attack

from api.areas.multiway import in_multiway

from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, COMBAT_ACTIVECOMBAT_DELAY, CombatAttack,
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
from api.combat.ranged.ranged_data import (
    CRYSTAL_BOWS, DART_AMMUNITION, EMPTY_CRYSTAL_BOW_COPIES, RANGED_WEAPONS,
)
from api.combat.combat_position import edge_distance
from api.combat.method.impl.melee_combat_method import melee_rolls
from api.combat.method.impl.ranged_combat_method import ranged_launches, start_graphic
from api.combat.weapon_profile import bolt_effect_chance_multiplier, ranged_profile
from api.config import refs
from api.combat.combat_weapon.special_attack_registry import equipped_effects, registry_for
from api.player_output.output import (
    _msg, _play_npc_anim, _play_player_anim, _send_player_spotanim,
    _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import (
    STAT_RANGED, STAT_STRENGTH,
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
from api.combat.combat_scripts.spells_fx_data import SPELLBOOK_INTERFACE, SPELL_ATTACK_RANGE
from api.combat.attack_manager import (
    MAGIC_SPELL_ATTACK_RATE, MAGIC_STAFF_ATTACK_RATE,
)

logger = logging.getLogger("rsprox.combat")

MSG_SPELL_UNREGISTERED = ("You attempt to cast the spell, but nothing "
                          "happens.")
MSG_STAFF_UNREGISTERED = "Your staff fails to respond."


def _select_target(npc_combat, session, npc, tick, spell=None):
    combat = session.combat
    if not in_multiway(session):
        if (combat.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick
                and combat.aggressive_npc_index >= 0 and combat.aggressive_npc_index != npc.index):
            _msg(session, "I'm already under attack.")
            return False
        if (npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick
                and npc.aggressive_player >= 0 and npc.aggressive_player != session.player_index):
            _msg(session, "Someone else is fighting that.")
            return False
    _ensure_npc_hp(npc_combat, npc)
    combat.cast_spell = spell.component & 0xFFFF if spell else None
    combat.target_index = npc.index
    session.player_info_state.set_face_entity(npc.index)
    logger.info("[%s] %s -> %s (slot %s, hp %s/%s)", session.username, spell.name if spell else "attack",
                npc.name, npc.index, npc.hp, npc.max_hp)
    return True


def handle_attack_click(npc_combat, equipment, autocast_slot_to_child,
                        seq_durations, server, session, info, tick=0,
                        interaction=None, **_):
    npc = info["npc"]
    st = session.combat
    if getattr(npc, "dead", False) or st.dying_ticks >= 0:
        return
    if st.target_index != npc.index and not _select_target(npc_combat, session, npc, tick):
        return

    npc.last_targeted_tick = tick  # freezes wander
    weapon = session.worn[WEARPOS_RIGHTHAND]
    normalize = equipped_effects(equipment, session).normalize
    if normalize:
        equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
        normalize(session, WEARPOS_RIGHTHAND, equip_ctx)

    mode, attack_range = _player_attack_mode(
        equipment, autocast_slot_to_child, session, st, getattr(server, "weapon_registry", None))

    adjacent_melee = mode == "melee" and attack_range == 1
    approach_range = -1 if adjacent_melee else attack_range
    if interaction is not None:
        interaction.ap_range = approach_range

    size = npc.size
    px, pz = session.cur_x, session.cur_z
    collision = server.npc_world.collision
    if bounds_collide(px, pz, npc.cur_x, npc.cur_z, 1, 1, size, size):
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if collision is None or can_travel(
                    collision, session.cur_level, px, pz, dx, dz):
                set_route(session, px + dx, pz + dz)
                break
        if interaction is not None:
            interaction.set_ap_range(approach_range)
        return

    if adjacent_melee:
        if not melee_reached(collision, session.cur_level, px, pz, 1,
                             npc.cur_x, npc.cur_z, size):
            if interaction is not None:
                interaction.set_ap_range(-1)
            return
    else:
        nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
        nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
        out_of_range = max(abs(px - nx), abs(pz - nz)) > attack_range
        if out_of_range or (mode == "melee" and collision is not None and not has_line_of_sight(
                collision, session.cur_level, px, pz, npc.cur_x, npc.cur_z, 1, 1, size, size)):
            if interaction is not None:
                interaction.set_ap_range(attack_range)
            return

    if interaction is not None:
        interaction.keep_alive(approach_range)

    if session.target_x >= 0:
        clear_route(session)

    if st.action_delay > tick:
        return

    session.player_info_state.set_face_entity(npc.index)

    ok = None
    if session.varps.get_varp(301) and not equipped_effects(equipment, session).owns_special:
        ok = registry_for(server).dispatch(
            server, equipment, npc_combat, session, st, npc, mode, tick)

    if ok is None:
        if mode == "magic":
            ok = magic_attack(server, equipment, session, st, npc, tick)
            if ok is None:
                logger.warning("attack: magic layer unavailable — stopping")
                ok = False
        elif mode == "ranged":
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
        st.cast_spell = None
        st.target_index = None
        if interaction is not None:
            interaction.ap_range_called = False
            interaction.persist = False


def handle_cast_click(npc_combat, session, npc, spell, runes, world, bus, tick):
    if session.combat.dying_ticks >= 0 or session.hp <= 0 or npc.dead or npc.level != session.cur_level:
        return
    if not runes.can_cast_spell(session, spell):
        return
    if not _select_target(npc_combat, session, npc, tick, spell):
        return
    if not start_npc_attack(session, npc, world, bus):
        cancel(session)


def _player_attack_mode(equipment, autocast_slot_to_child, session, st, weapon_registry=None):
    if st.cast_spell is not None:
        return ("magic", SPELL_ATTACK_RANGE)
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    get_magic = getattr(weapon_registry, "get_magic", None)
    staff = get_magic(weapon) if get_magic is not None else None
    if staff is not None and staff.attack_range is not None:
        return ("magic", staff.attack_range + (2 if session.varps.get_varp(43) & 3 == 3 else 0))
    effects = registry_for(equipment).effects(wid)
    if effects.staff_range is not None:
        return ("magic", effects.staff_range + (2 if session.varps.get_varp(43) & 3 == 3 else 0))
    attack_distance = registry_for(equipment).hooks(wid).special_range
    if attack_distance and session.varps.get_varp(refs.varps.sa_attack):
        return "magic", attack_distance(session, equipment, wid)
    ac_slot = session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)
    if not effects.suppress_autocast \
            and ac_slot > 0 and session.varps.get_varbit(VARBIT_AUTOCAST_SET):
        return ("magic", SPELL_ATTACK_RANGE)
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

    effects = registry_for(equipment).effects(wid)
    spent = effects.start_swing(session, WEARPOS_RIGHTHAND, weapon) if effects.start_swing else None

    try:
        # 2. Player attack anim + sound (OpenRune playWeaponFx).
        sequence = equipment.weapon_attack_animation(wid, com_mode, atype, against_npc=True)
        _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
        _synth_sound(session, equipment.melee_attack_sound(wid, com_mode))

        queue_melee_swing(equipment, npc_combat, session, st, npc, tick, atype, style)
    finally:
        if spent is not None and effects.finish_swing:
            effects.finish_swing(session, WEARPOS_RIGHTHAND, spent, equip_ctx)
    return True


def queue_melee_swing(equipment, npc_combat, session, st, npc, tick, atype, style,
                      *, rolls=1, damage_percent=100, special_state=None, bind_target=False):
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
    weapon = session.worn[WEARPOS_RIGHTHAND]
    hooks = registry_for(equipment).hooks(weapon[0] if weapon else None)
    strength_percent_bonus = (hooks.strength_bonus(session, special_state is not None)
                              if hooks.strength_bonus else 0)
    atk_roll, def_roll, max_hit = melee_rolls(
        equipment, session, npc, defs, atype, style, strength_percent_bonus=strength_percent_bonus,
    )

    chance = hit_chance(atk_roll, def_roll)
    damage = None
    if hooks.melee_damage:
        damage = hooks.melee_damage(equipment, session, tick, atype, atk_roll, def_roll, max_hit, special_state)
    if damage is not None:
        bind_target = True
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
        target_life=(npc, npc.spawn_generation) if bind_target else None))

    logger.info(f"[{session.username}] swing ({atype}/{style}) vs {npc.name}: "
                f"atk={atk_roll} def={def_roll} "
                f"base_p={chance:.3f} "
                f"max={max_hit} dmg={damage} "
                f"next_swing=tick {st.action_delay}")


def attack_magic_spell(server, session, st, npc, combat_attack, tick):
    st.action_delay = tick + MAGIC_SPELL_ATTACK_RATE
    impl = server.spell_attack_registry.get(combat_attack.spell.obj)
    if impl is not None:
        finish = equipped_effects(server, session).finish_cast
        try:
            return impl.attack(session, npc, combat_attack, tick=tick)
        finally:
            if finish:
                finish(session)
    cancel(session)
    _msg(session, MSG_SPELL_UNREGISTERED)
    return False


def attack_magic_staff(server, session, st, npc, combat_attack, tick):
    impl = server.weapon_registry.get_magic(combat_attack.weapon)
    if impl is None or not impl.owns_attack_delay:
        st.action_delay = tick + MAGIC_STAFF_ATTACK_RATE
    if impl is not None:
        return impl.attack(session, npc, combat_attack, tick=tick)
    cancel(session)
    _msg(session, MSG_STAFF_UNREGISTERED)
    return False


def magic_attack(server, equipment, session, st, npc, tick):
    from api.combat.combat_scripts.combat_attack_resolver import (
        defensive_casting, get_attack_style, get_attack_type, resolve_autocast_spell, resolve_combat_attack,
    )

    weapon = session.worn[WEARPOS_RIGHTHAND]
    weapon_registry = getattr(server, "weapon_registry", None)
    get_magic = getattr(weapon_registry, "get_magic", None)
    staff = get_magic(weapon) if get_magic is not None else None
    if st.cast_spell is None and weapon and (
            staff is not None or registry_for(equipment).effects(weapon[0]).staff_range is not None):
        from api.combat.combat_commons import MagicAttackStyle
        style = MagicAttackStyle.from_style(get_attack_style(session, equipment))
        staff_attack = CombatAttack.Staff(weapon, style or MagicAttackStyle.Accurate)
        return attack_magic_staff(server, session, st, npc, staff_attack, tick)

    registry = getattr(server, "magic_spell_registry", None)
    rune_manager = getattr(server, "magic_rune_manager", None)
    attack_registry = getattr(server, "spell_attack_registry", None)
    if registry is None or rune_manager is None or attack_registry is None:
        return None

    manual = st.cast_spell is not None
    if manual:
        spell = registry.get_by_component((SPELLBOOK_INTERFACE << 16) | st.cast_spell)
        st.cast_spell = None
        if spell is None:
            return False
    else:
        spell = resolve_autocast_spell(
            session, registry, rune_manager,
            autocast_weapons=getattr(server, "autocast_weapons", None))

    if spell is not None:
        combat_attack = resolve_combat_attack(
            weapon, None, None, spell, defensive=not manual and defensive_casting(session))
        return attack_magic_spell(server, session, st, npc, combat_attack, tick)

    attack_type = get_attack_type(session, equipment)
    if weapon and attack_type is not None and attack_type.is_magic:
        combat_attack = resolve_combat_attack(weapon, attack_type, get_attack_style(session, equipment), None)
        return attack_magic_staff(server, session, st, npc, combat_attack, tick)
    session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
    session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
    return False


def swing_ranged(equipment, npc_combat, session, st, npc, tick, *, equip_ctx=None,
                 special=None, energy_after=None, burns=None, after_hits=None):
    """Validate ammo, launch the ranged attack, queue its hits, and pay for the shots."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    normalize = equipped_effects(equipment, session).normalize
    if normalize:
        weapon = normalize(session, WEARPOS_RIGHTHAND, equip_ctx)
    wid = weapon[0] if weapon is not None else None
    ascension = wid == ASCENSION_CROSSBOWS
    effects = registry_for(equipment).effects(wid)
    paired_hits = effects.paired_hits
    numerator, denominator = effects.damage_ratio
    fx = equipment.weapon_fx(wid)
    style = equipment.ranged_fight_style(wid, session.varps.get_varp(43))
    rstyle = style.name

    ranged_weapon = RANGED_WEAPONS.get(wid)
    quiver_pipe = ranged_weapon is not None and ranged_weapon.projectile_type == "blowpipe"
    ammo_slot, ammo, ammo_id = shot_ammo(wid, session.worn)
    registry = registry_for(equipment)
    hooks = registry.hooks(wid)
    entry = registry.get_for_weapon_id(wid) if special else None
    # Registered methods already validated the fired stack in can_attack.
    validated = entry is not None and entry.method is not None
    if not validated and not check_ammo(equipment, session, wid, ammo):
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
    if hooks.ranged_start:
        hooks.ranged_start(session, npc, single=shot_count == 1)
    if special and hooks.projectile:
        sequence = special.seq_id
    elif ascension:
        sequence = shot_animation(st, sequence)
    _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
    if launch is not None:
        _send_player_spotanim(session, launch, height=launch_height, delay=0)

    dist = edge_distance(session, npc)
    hit_distance = max(abs(session.cur_x - npc.cur_x), abs(session.cur_z - npc.cur_z)) if effects.use_tile_distance else dist
    if special and hooks.projectile:
        launches = ((hooks.projectile(session, npc, travel), profile.hit_delay(dist) + 1),)
    else:
        launches = tuple(ranged_launches(session, npc, profiles, travel, dist, hit_distance))
    for projectile, _ in launches:
        _broadcast_proj_anim(session, projectile, target=npc)
    first_projectile, hit_delay = launches[0]
    end_time = first_projectile.end_time
    if special and hooks.launch_sound:
        hooks.launch_sound(session, special, energy_after)
    else:
        sound = weapon_profile.single_fire_sound if shot_count == 1 else None
        _synth_sound(session, style.launch_sound if sound is None else sound)
    if special and special.player_spotanim_id is not None:
        _play_player_anim(session, st, special.seq_id, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, special.player_spotanim_id)
    if special and hooks.extra_animation:
        hooks.extra_animation(session, st, paired_hits)
    defs = npc_combat.get(npc.type_id)

    # --- PvN ranged formula services (attribute pipeline) ---
    # When the services are available (constructed at boot), they
    # handle effective-level, base-roll, and ALL weapon-passive
    # modifiers (T-bow, DHC, crystal set, etc.).  INTERIM fallback:
    # bare formula functions (no weapon passives).
    #
    # Each arrow rolls with the ammunition still equipped.
    accuracy_multiplier = special.accuracy_mult if special else 1.0
    damage_multiplier = (special.damage_mult or 1.0) if special else 1.0

    def _roll_damage(maximum):
        damage = random.randint(0, maximum)
        # CombatFactory.rollHitDamage promotes accurate zeroes before defences.
        return max(1, damage) if validated and maximum > 0 else damage

    def _roll_shot(projected_defence=None):
        _acc = getattr(npc_combat, '_pvn_ranged_accuracy', None)
        _mhit = getattr(npc_combat, '_pvn_ranged_max_hit', None)
        if _acc is not None and _mhit is not None:
            strength = {"special_multiplier": damage_multiplier} if damage_multiplier != 1 else {}
            accuracy = {"special_multiplier": accuracy_multiplier} if accuracy_multiplier != 1 else {}
            if projected_defence is not None:
                accuracy["defence_level"] = projected_defence
            _max = _mhit.get_max_hit(session, npc, style.attack_type, rstyle, **strength)
            _max = _max * numerator // denominator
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
            session.stats[STAT_STRENGTH if effects.melee_strength else STAT_RANGED][0], rstyle,
            bonuses[PARAM_MELEE_STRENGTH if effects.melee_strength else PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session))
        atk_roll = int(atk_roll * accuracy_multiplier)
        _max = int(_max * damage_multiplier)
        _max = _max * numerator // denominator
        if random.random() < hit_chance(atk_roll, def_roll):
            return _max, _roll_damage(_max), True
        return _max, 0, False

    max_hit, damage, accurate = _roll_shot()
    staggered = special is not None and special.hit_count > 1
    if staggered or effects.cap_to_hp:
        damage = min(damage, npc.hp)
    extra_splats = ()
    if paired_hits:
        defence = hooks.projected_defence(npc, defs, damage) if special and hooks.projected_defence else None
        _, second_damage, second_accurate = _roll_shot(defence)
        extra_splats = (min(second_damage, npc.hp - damage),)
        accurate = accurate or second_accurate
    on_land = None
    poison_severity = 0
    bind_hit_to_target = effects.ranged_impact is not None or effects.cap_to_hp or after_hits is not None or special is not None
    bolt_chance = bolt_effect_chance_multiplier(wid, interface)
    if bolt_chance and ammo_slot == WEARPOS_QUIVER:
        damage, on_land, poison_severity = registry.roll_bolt_effect(
            equipment, npc_combat, session, npc, wid, ammo[0], max_hit, accurate, damage, bolt_chance)
        damage = min(damage, npc.hp)
        bind_hit_to_target = on_land is not None or poison_severity > 0
    if effects.ranged_impact and accurate:
        on_land = effects.ranged_impact(session, burns)
    if special and accurate and hooks.ranged_impact:
        on_land = hooks.ranged_impact(damage)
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
        on_splats_land=hooks.splat_effect(npc_combat, accurate) if special and hooks.splat_effect else None))
    remaining_hp = npc.hp - damage
    for offset in range(1, special.hit_count if special else 1):
        _, next_damage, _ = _roll_shot()
        next_damage = min(next_damage, remaining_hp)
        remaining_hp -= next_damage
        add_ranged_xp(session, rstyle, next_damage)
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=next_damage, delay=hit_delay + offset,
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
    elif effects.finish_shot:
        ready = effects.finish_shot(session, WEARPOS_RIGHTHAND, weapon, equip_ctx) is not False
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
        if quiver_pipe or effects.recheck_ammo:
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
    return ready

_swing_ranged = swing_ranged
