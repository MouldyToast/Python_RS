"""
combat_nvp.py — NPC-vs-player combat loop.

Methods extracted from CombatSystem Phase 2b: _process_retaliates,
_process_player_retaliate, _npc_engage, _npc_disengage,
_npc_start_escape, _npc_combat_tick, _npc_chase_step,
_npc_escape_step, _npc_swing, _npc_swing_projectile,
_player_block_anim.

Player hit landing, player death, and regen moved out at the combat
decomposition (2026-08-07): api/combat/hit/player_hit_processor.py,
api/combat/death/player_death.py, api/stats/player_regen.py.

`self` is dropped; each function takes the instance attrs it needs
(server, equipment, npc_combat) as explicit parameters.
"""

__all__ = [
    "_npc_chase_step",
    "_npc_combat_tick",
    "_npc_disengage",
    "_npc_engage",
    "_npc_escape_step",
    "_npc_start_escape",
    "_npc_swing",
    "_npc_swing_projectile",
    "_player_block_anim",
    "_process_player_retaliate",
    "_process_retaliates",
    "process_retaliates",
    "process_player_retaliate",
    "npc_combat_tick",
]

import logging
import random

from engine.game.step_factory import validated_step
from engine.game.npc_world import is_npc_frozen

from api.bosses.runtime.encounter_registry import encounter_registry

from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, COMBAT_ACTIVECOMBAT_DELAY,
    FACE_RESET, HitType, IncomingHit, NPC_AGGRESSION_RANGE,
    NPC_MAX_RANGE, SEQ_HUMAN_CASTSTRIKE, SYNTH_SPELLFAIL,
    SYNTH_WINDSTRIKE_CAST, SYNTH_WINDSTRIKE_HIT, UNARMED_BLOCK_ANIM,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_DEFENCE_CRUSH, PARAM_DEFENCE_MAGIC, PARAM_DEFENCE_RANGED,
    PARAM_DEFENCE_SLASH, PARAM_DEFENCE_STAB, WEARPOS_LEFTHAND,
    WEARPOS_RIGHTHAND, worn_bonuses,
)
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import (
    _play_npc_anim, _play_player_anim, _send_npc_spotanim,
    _send_player_spotanim, _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import STAT_DEFENCE, STAT_MAGIC
from engine.game.proj_types import (
    ProjAnim,
    PROJ_ARROW, PROJ_MAGIC_SPELL, SPOT_BRONZE_ARROW_TRAVEL,
    SPOT_CAST_HEIGHT, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT,
    SPOT_WINDSTRIKE_CAST, SPOT_WINDSTRIKE_IMPACT,
    SPOT_WINDSTRIKE_TRAVEL,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_attack_roll,
    npc_max_hit, player_defence_roll, player_magic_defence_roll,
)
from engine.routefinder.collision_flags import BLOCK_PLAYERS
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach_strategy import bounds_collide, melee_reached
from api.combat.combat_formulas.prayer_bonuses import (
    defence_prayer_pct, magic_attack_prayer_pct,
)

# --- Inlined from the dissolved api/npc/npc_death (Merge 1) —
# combat_nvp is the only consumer of these. ---

# NPC escape:
NPC_ESCAPE_VALID_DISTANCE = 25
NPC_ESCAPE_BLOCKED_RESET = 3

from engine.game.proj_types import proj_end_time, proj_hit_delay

logger = logging.getLogger("rsprox.combat")


# ------------------------------------------------------------------
# retaliate queues
# ------------------------------------------------------------------

def process_retaliates(server, npc_combat, session, st, tick):
    """R4 — OpenRune NpcRetaliateScript + combatDefaultRetaliate + retaliate.

    Scans NPCs with pending retaliate queues (moved from st.retaliate_queue
    to npc.retaliate_queue in R4). For each due entry:
      1. canRetaliate check (R3)
      2. Resolve target from npc.aggressive_player
      3. Set npc.attacking_player + action_delay (combatDefaultRetaliate)
      4. Retreat check: HP <= retreat_hp (retaliate)
      5. Leash check: player outside aggressionRange of spawn (retaliate)
      6. Engage (opPlayer2)
    """
    if st.dying_ticks >= 0:
        return
    # Scan engaged NPCs for pending retaliate queues.
    # (Single-player: only NPCs in st.engaged_npcs or recently hit can
    #  have entries. R4 uses engaged_npcs as the scan set; a broader
    #  scan is correct for multi-player but unnecessary here.)
    world = server.npc_world
    for npc_index in list(st.engaged_npcs):
        npc = world.get(npc_index)
        if npc is None or npc.dead:
            st.engaged_npcs.discard(npc_index)
            continue
        if not npc.retaliate_queue:
            continue
        due = [e for e in npc.retaliate_queue if e[1] <= tick]
        npc.retaliate_queue = [e for e in npc.retaliate_queue if e[1] > tick]
        for player_index, _ in due:
            if player_index != session.player_index:
                continue            # wrong player (multi-player future)
            # OpenRune NpcExtensions.canRetaliate():
            #   if actionDelay + ACTIVE_COMBAT_DELAY < mapClock: return true
            #   return mode != OpPlayer2 && mode != ApPlayer2 && mode != PlayerEscape
            combat_stale = (npc.action_delay + COMBAT_ACTIVECOMBAT_DELAY < tick)
            in_combat_mode = (npc.target_index is not None or npc.escaping)
            if not combat_stale and in_combat_mode:
                continue
            defs = npc_combat.get(npc.type_id)
            # R4 — combatDefaultRetaliate: set attacking_player + action_delay
            npc.attacking_player = session.player_index
            npc.action_delay = tick + defs.attackrate // 2
            # R4 — retaliate(): retreat check (HP <= param.retreat)
            if defs.retreat_hp > 0 and npc.hp <= defs.retreat_hp:
                _npc_start_escape(st, npc)
                continue
            # R4 — retaliate(): leash check. OpenRune aggressionRange =
            # visType.maxRange + attackRange. wanderRange > 0 gate matches
            # OpenRune (NPCs with wanderRange=0 don't leash-escape).
            aggro_range = NPC_MAX_RANGE + defs.attack_range
            if npc.wander_radius > 0:
                leashed = (max(abs(session.cur_x - npc.spawn_x),
                               abs(session.cur_z - npc.spawn_z))
                           > aggro_range)
                if leashed:
                    _npc_start_escape(st, npc)
                    continue
            # Engage — OpenRune opPlayer2
            _npc_engage(npc_combat, session, st, npc, defs, tick)

# alias for orchestrator dispatch (underscore-free)
_process_retaliates = process_retaliates


def process_player_retaliate(server, equipment, npc_combat,
                             session, st, tick):
    """Player auto-retaliate — OpenRune PlayerRetaliateScript +
    PlayerExtensions.combatRetaliate.

    When option_nodef is 0 (auto-retaliate ON) and the player isn't
    busy (no combat target), target the NPC that hit us.

    Flinch delay (OpenRune PlayerRetaliateScript.flinchDelay):
      base = weaponSpeed / 2
      if Rapid ranged: base -= 1
    Only applied when actionDelay < mapClock (not already delayed —
    OpenRune combatRetaliate: if actionDelay < mapClock then set it).
    """
    if st.dying_ticks >= 0:
        return
    if not st.player_retaliate_queue:
        return
    due = [e for e in st.player_retaliate_queue if e[1] <= tick]
    st.player_retaliate_queue = [
        e for e in st.player_retaliate_queue if e[1] > tick]
    if not due:
        return
    # OpenRune: autoRetaliateDisabled = varp option_nodef
    if session.varps.get_varp(172):  # option_nodef=1 → OFF
        return
    # OpenRune: isBusy2 — already in combat or has a pending interaction
    if st.target_index is not None:
        return
    if session.interaction is not None:
        return
    # Don't auto-retaliate if the player actively clicked to move or
    # interact with something — they chose to disengage.
    if session.target_x >= 0:
        return
    # strongQueue semantics: last queue entry wins.
    npc_index = due[-1][0]
    npc = server.npc_world.get(npc_index)
    if npc is None or npc.dead:
        return
    # Flinch delay — OpenRune PlayerRetaliateScript.flinchDelay:
    #   val attackRate = weaponSpeeds.base(player)
    #   return (attackRate / 2) - (if (attackStyle == RapidRanged) 1 else 0)
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    fx = equipment.weapon_fx(wid)
    com_mode = session.varps.get_varp(43)
    _, style = equipment.stance_type_style(wid, com_mode)
    flinch = fx.speed // 2
    if style == "rapid":
        flinch = max(0, flinch - 1)
    # OpenRune combatRetaliate: only set delay when NOT already
    # delayed (actionDelay < mapClock). If the player swung recently
    # and has an active delay, keep it.
    if st.action_delay < tick:
        st.action_delay = tick + flinch
    # OpenRune combatRetaliate → player.opNpc2(npc): create the SAME
    # Attack interaction a click creates; the interaction processor
    # fires handle_attack_click, which owns targeting (target_index),
    # validation, mode/range, and swinging. attack_loop is retired —
    # setting st.target_index alone no longer swings. Replaces any
    # current interaction (opNpc2 semantics); the earlier
    # target_index busy-gate above still stops retaliation from
    # re-targeting mid-fight.
    from engine.interact.interaction_ops import start_npc_attack
    if not start_npc_attack(session, npc, server.bus):
        logger.info(f"[{session.username}] auto-retaliate: no Attack "
                    f"handler for {npc.name} (npc {npc.type_id})")
        return
    _ensure_npc_hp(npc_combat, npc)
    session.player_info_state.set_face_entity(npc.index)
    logger.info(f"[{session.username}] auto-retaliate → {npc.name} "
                f"(slot {npc.index}, flinch {flinch}, "
                f"next_swing=tick {st.action_delay})")

_process_player_retaliate = process_player_retaliate


# ------------------------------------------------------------------
# engage / disengage / escape
# ------------------------------------------------------------------

def _npc_engage(npc_combat, session, st, npc, defs, tick):
    """R4 — OpenRune retaliate() opPlayer2 path: target the attacker,
    face-lock the player. action_delay and attacking_player are
    already set by process_retaliates (combatDefaultRetaliate) before
    this is called."""
    _ensure_npc_hp(npc_combat, npc)
    npc.target_index = session.player_index
    npc.escaping = False
    npc.blocked_ticks = 0
    # action_delay already set by process_retaliates (R4)
    if not npc.no_face_target:
        npc.face_index = session.player_index
    st.engaged_npcs.add(npc.index)
    logger.info(f"[{session.username}] {npc.name} (slot {npc.index}) "
                f"retaliates: first swing tick {npc.action_delay}, "
                f"rate {defs.attackrate}")


def npc_force_engage(npc_combat, session, npc, tick):
    """Immediate engagement for content-spawned NPCs (Fight Caves
    waves): engage as if retaliating, bypassing the ambient
    process_aggression scan (combat.py) — wave monsters must attack
    at spawn regardless of aggression cards, scan range, or the
    not-too-strong rule.
    Mirrors process_retaliates' field setup + _npc_engage."""
    st = getattr(session, "combat", None)
    if st is None or npc is None or npc.dead:
        return False
    defs = npc_combat.get(npc.type_id)
    if defs is None:
        logger.warning(f"npc_force_engage: no combat defs for "
                       f"npc {npc.type_id} — cannot aggro")
        return False
    npc.attacking_player = session.player_index
    npc.action_delay = tick + defs.attackrate // 2   # flinch-style
    _npc_engage(npc_combat, session, st, npc, defs, tick)
    return True


def _npc_disengage(st, npc, face_reset=True):
    """Drop an NPC out of combat/escape. face_reset=False when the
    avatar is about to despawn anyway (death removal clears the
    client-side lock with it)."""
    npc.target_index = None
    npc.escaping = False
    npc.blocked_ticks = 0
    if face_reset:
        npc.face_index = FACE_RESET
    st.engaged_npcs.discard(npc.index)


def disengage_on_logout(npc_world, session):
    """Target-loss cleanup for a departing player. Called by
    PlayerLogoutProcess at the queue_logout drain, while
    session.combat and player_index are still intact.

    Engaged NPCs get the full _npc_disengage — including FACE_RESET,
    so observers' clients drop the face-lock on the despawned avatar.
    ALL NPCs are then swept for the departing player_index in
    attacking_player, aggressive_player, and retaliate_queue:
    hit-but-not-yet-retaliating NPCs hold queue entries WITHOUT being
    in engaged_npcs, and a stale entry can fire at a NEW player if the
    slot is reused (the process_retaliates guard compares raw
    indexes). aggressive_player (v3 addition over the v2 draft): set
    by the departing player's own swings, a stale value blocks other
    players with "Someone else is fighting that" until last_combat
    ages out, and misattributes the fight on slot reuse. Lives here so
    the knowledge of which NPC fields reference players stays in the
    combat module; the logout process just reports the departure.
    Idempotent; safe when combat never initialized (combat is None)."""
    st = getattr(session, "combat", None)
    idx = session.player_index
    if st is not None:
        for npc_index in set(getattr(st, "engaged_npcs", None) or ()):
            npc = npc_world.get(npc_index)
            if npc is not None:
                _npc_disengage(st, npc)
    for npc in npc_world.npcs.values():
        if npc.attacking_player == idx:
            npc.attacking_player = -1
        if npc.aggressive_player == idx:
            npc.aggressive_player = -1
        if npc.retaliate_queue:
            npc.retaliate_queue = [e for e in npc.retaliate_queue
                                   if e[0] != idx]


def _npc_start_escape(st, npc):
    """rsmod playerEscape: stop attacking and retreat away from the
    player, clamped to the spawn +/- NPC_MAX_RANGE box."""
    npc.target_index = None
    npc.escaping = True
    npc.blocked_ticks = 0
    npc.face_index = FACE_RESET
    st.engaged_npcs.add(npc.index)


# ------------------------------------------------------------------
# NPC combat tick
# ------------------------------------------------------------------

def npc_combat_tick(server, equipment, npc_combat, session, st, tick):
    """Per-tick drive for every engaged NPC: escape steps, the
    spawn leash, chasing (rsmod StepFactory naive single steps),
    and swinging when adjacent with the timer expired."""
    if not st.engaged_npcs:
        return
    world = server.npc_world
    px, pz = session.cur_x, session.cur_z
    for idx in list(st.engaged_npcs):
        npc = world.get(idx)
        if npc is None or npc.dead:
            st.engaged_npcs.discard(idx)
            continue
        npc.last_targeted_tick = tick   # wander freeze while engaged
        if npc.escaping:
            _npc_escape_step(server, session, st, npc, tick)
            continue
        if npc.target_index is None:
            # No target YET is not the same as stale. An NPC hit by a
            # projectile sits here with a pending retaliate entry until
            # the arrow/spell lands (hit_delay 2-4 ticks for arrows,
            # 2-5 for spells; melee's tick+1 entry always fires at step
            # 3 before this sweep runs, which is why melee never showed
            # the bug). Discarding it drops the NPC out of the
            # process_retaliates scan set one tick before its own
            # retaliation comes due — the entry is orphaned and the NPC
            # never engages until a later swing re-adds it to the set.
            #
            # Invariant this relies on: every path that appends to
            # npc.retaliate_queue also does st.engaged_npcs.add(...)
            # (combat_pvn _swing/swing_ranged, attack_manager
            # queue_magic_hit, spec_attacks). Keep them paired.
            if not npc.retaliate_queue:
                st.engaged_npcs.discard(idx)
            continue
        if npc.level != session.cur_level:
            _npc_disengage(st, npc)
            continue
        defs = npc_combat.get(npc.type_id)
        # Continuous leash (rsmod re-applies it on every retaliate
        # re-queue; checking each tick keeps kiting bounded).
        # R4: per-NPC aggressionRange = maxRange + attackRange
        # (OpenRune NpcExtensions.aggressionRange). wanderRange=0
        # NPCs don't leash-escape (OpenRune: wanderRange > 0 gate).
        aggro_range = NPC_MAX_RANGE + defs.attack_range
        if npc.wander_radius > 0:
            if (max(abs(px - npc.spawn_x), abs(pz - npc.spawn_z))
                    > aggro_range):
                _npc_start_escape(st, npc)
                continue
        # R3 — NPC-side single-combat (OpenRune NvPCombatScript.canAttack):
        # if the player is in PvN combat with a different NPC, this one
        # can't attack and should disengage.
        in_pvn = (st.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick)
        if in_pvn:
            # rsmod NvPCombatScript: npc.mapMultiway — the NPC's own
            # coords, not the player's.
            from api.areas.multiway import npc_in_multiway
            if (not npc_in_multiway(npc, session)
                    and st.aggressive_npc_index >= 0
                    and st.aggressive_npc_index != npc.index):
                _npc_disengage(st, npc)
                continue
        # Reach — the NPC (size x size) attacking the size-1 player:
        # the mirror of the player-side reachExclusiveRectangle
        # check above (rsmod BoundValidator.touches with the roles
        # swapped).
        size = npc.size
        collision = server.npc_world.collision
        if bounds_collide(npc.cur_x, npc.cur_z, px, pz, size, size, 1, 1):
            if not npc.movement_locked:
                if not npc.under_player:
                    npc.under_player = True
                    continue
                _npc_step_away(server, npc, tick)
                continue
        npc.under_player = False
        if npc.movement_locked:
            pass  # stationary — skip range/reach, fall through to swing
        elif defs.attack_style in ("ranged", "magic"):
            # Ranged/magic NPCs swing from within attack_range
            # (chebyshev to the nearest footprint tile) instead of
            # melee reach, and don't chase to adjacency.
            nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
            nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
            if max(abs(px - nx), abs(pz - nz)) > defs.attack_range:
                _npc_chase_step(server, session, npc, tick)
                continue
            # Line of sight (move #21). rsmod
            # NpcInteractionProcessor.isValidApRange: distance first,
            # then the raycast — and npc line-of-sight is always
            # computed in REVERSE, i.e. the player is the ray's
            # source and the npc its destination. Failing it is
            # treated exactly like being out of range: chase.
            # collision None is boot-edge only (§60).
            if collision is not None and not has_line_of_sight(
                    collision, npc.level, px, pz,
                    npc.cur_x, npc.cur_z, 1, 1, size, size,
                    extra_flag=BLOCK_PLAYERS):
                _npc_chase_step(server, session, npc, tick)
                continue
        elif not melee_reached(collision, npc.level,
                               npc.cur_x, npc.cur_z, size, px, pz, 1):
            _npc_chase_step(server, session, npc, tick)
            continue
        if st.dying_ticks >= 0:
            continue    # no swings at a dying player (Session C)
        if tick >= npc.action_delay:
            _npc_swing(equipment, session, st, npc, defs, tick)

_npc_combat_tick = npc_combat_tick


# ------------------------------------------------------------------
# chase / escape steps
# ------------------------------------------------------------------

def _npc_chase_step(server, session, npc, tick):
    """One naive validated step toward the player (rsmod
    NpcMovementProcessor: stepFactory.validated per cycle —
    diagonal, then horizontal, then vertical). Session C: the size
    parameter flows into the swept-perimeter step validation, and
    `avoid` keeps the NPC footprint off the player's tile (rsmod
    parity: players carry BLOCK_NPCS occupancy — engine Player.kt:68
    — and NPC steps validate with extraFlag=BLOCK_NPCS, api/route
    StepFactory.kt:165; see step_factory.validated_step)."""
    if is_npc_frozen(npc, tick):
        return                  # held by magic — no chase steps
    collision = server.npc_world.collision
    if collision is None:
        return
    step = validated_step(collision, npc.level, npc.cur_x, npc.cur_z,
                          session.cur_x, session.cur_z,
                          size=npc.size,
                          avoid=(session.cur_x, session.cur_z, 1, 1))
    if step is not None:
        server.npc_world.step_npc(
            npc, step[0] - npc.cur_x, step[1] - npc.cur_z)


def _npc_step_away(server, npc, tick):
    """OpenRune NpcInteractionProcessor.stepAwayFromTarget: try one
    random cardinal step.  The movement itself is validated via
    can_travel; if the direction is blocked the NPC stays put and
    tries a different direction next tick."""
    if is_npc_frozen(npc, tick):
        return                  # held by magic — no step-away nudge
    dirs = [(0, -1), (0, 1), (-1, 0), (1, 0)]  # S, N, W, E
    dx, dz = random.choice(dirs)
    collision = server.npc_world.collision
    if collision is None:
        return
    from engine.game.step_validator import can_travel
    if can_travel(collision, npc.level, npc.cur_x, npc.cur_z,
                  dx, dz, size=npc.size):
        server.npc_world.step_npc(npc, dx, dz)


def _npc_escape_step(server, session, st, npc, tick):
    """rsmod NpcPlayerEscapeModeProcessor: retreat one validated
    step per tick in the quadrant direction away from the player,
    clamped to the spawn +/- NPC_MAX_RANGE box; stand at the box
    boundary; give up entirely when the player is beyond
    NPC_ESCAPE_VALID_DISTANCE or after NPC_ESCAPE_BLOCKED_RESET
    blocked ticks."""
    if is_npc_frozen(npc, tick):
        return                  # held by magic — no retreat steps
    px, pz = session.cur_x, session.cur_z
    far = max(abs(px - npc.cur_x), abs(pz - npc.cur_z))
    if far > NPC_ESCAPE_VALID_DISTANCE or npc.level != session.cur_level:
        _npc_disengage(st, npc)
        return
    # retreatDirection: the quadrant AWAY from the player
    dx = -1 if npc.cur_x <= px else 1
    dz = -1 if npc.cur_z <= pz else 1
    dest_x = min(max(npc.cur_x + dx, npc.spawn_x - NPC_MAX_RANGE),
                 npc.spawn_x + NPC_MAX_RANGE)
    dest_z = min(max(npc.cur_z + dz, npc.spawn_z - NPC_MAX_RANGE),
                 npc.spawn_z + NPC_MAX_RANGE)
    if (dest_x, dest_z) == (npc.cur_x, npc.cur_z):
        return                          # at the leash boundary — stand
    collision = server.npc_world.collision
    step = (validated_step(collision, npc.level, npc.cur_x, npc.cur_z,
                           dest_x, dest_z, size=npc.size,
                           avoid=(px, pz, 1, 1))
            if collision is not None else None)
    if step is not None:
        server.npc_world.step_npc(
            npc, step[0] - npc.cur_x, step[1] - npc.cur_z)
        npc.blocked_ticks = 0
    else:
        npc.blocked_ticks += 1
        if npc.blocked_ticks > NPC_ESCAPE_BLOCKED_RESET:
            _npc_disengage(st, npc)


# ------------------------------------------------------------------
# NPC melee swing
# ------------------------------------------------------------------

def _npc_swing(equipment, session, st, npc, defs, tick):
    """rsmod NvPCombat.attackMelee: reset the timer to attackRate,
    play the NPC attack anim + send the attack sound to the target,
    roll accuracy (npc attack vs the player's defence for the NPC's
    attack_type, with the player's OWN stance supplying the
    defensive style bonus), roll 0..maxHit, queue the 1-tick hit,
    and play the player's defend anim NOW (combatPlayDefendAnim at
    swing time — the splat follows when the hit lands)."""
    # Sitting 4 — registry-first hook (v3.1 deterministic routing):
    # an NPC type registered by the content loader ALWAYS swings
    # through the spec interpreter; everything upstream (engage,
    # chase, reach, the action_delay gate) stays legacy. Mirrors
    # OpenRune BossPluginScript.register -> encounterRegistry.
    entry = encounter_registry.lookup(npc.type_id)
    if entry is not None:
        from api.bosses.runtime.boss_combat import npc_swing_spec
        npc_swing_spec(equipment, session, st, npc, defs, tick, entry)
        return
    if defs.attack_style in ("ranged", "magic"):
        # Session C: non-melee styles route to the projectile swing
        # (the Session B crush-coercion log is gone — this IS the
        # routing it was a placeholder for).
        _npc_swing_projectile(equipment, session, st, npc, defs, tick)
        return
    npc.action_delay = tick + defs.attackrate
    _play_npc_anim(st, npc, defs.attack_anim, ANIM_PRIO_ATTACK)
    _synth_sound(session, defs.attack_sound)

    atype = defs.attack_type
    if atype not in ("stab", "slash", "crush"):
        atype = "crush"     # defensive only — toml values are
                            # Stab/Slash/Crush, default is crush
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    com_mode = session.varps.get_varp(43)
    _, style = equipment.stance_type_style(wid, com_mode)
    bonuses = worn_bonuses(equipment, session)
    def_bonus = bonuses[{"stab": PARAM_DEFENCE_STAB,
                         "slash": PARAM_DEFENCE_SLASH,
                         "crush": PARAM_DEFENCE_CRUSH}[atype]]

    from engine.game.npc_world import npc_effective_level
    atk_roll = npc_attack_roll(npc_effective_level(npc, defs, "attack"),
                               defs.attack_melee)
    def_roll = player_defence_roll(
        session.stats[STAT_DEFENCE][0], style, def_bonus,
        defence_prayer_pct(session))
    max_hit = npc_max_hit(npc_effective_level(npc, defs, "strength"),
                          defs.melee_strength)
    if random.random() < hit_chance(atk_roll, def_roll):
        damage = random.randint(0, max_hit)
    else:
        damage = 0
    # R3 — OpenRune NvPCombat.setAttackVars (before retaliate queue)
    npc.last_attack = tick
    npc.attacking_player = session.player_index
    st.last_combat = tick
    st.aggressive_npc_index = npc.index
    # rsmod NvPCombat: retaliation must be queued BEFORE the hit
    st.player_retaliate_queue.append([npc.index, tick + 1])
    st.incoming_hits.append(IncomingHit(
        source_index=npc.index, damage=damage, delay=1,
        hit_type=HitType.MELEE))
    _play_player_anim(session, st,
                           _player_block_anim(equipment, session),
                           ANIM_PRIO_DEFEND)
    logger.info(f"[{session.username}] {npc.name} swings ({atype}) "
                f"vs def/{style}: atk={atk_roll} def={def_roll} "
                f"p={hit_chance(atk_roll, def_roll):.3f} "
                f"max={max_hit} dmg={damage}")


# ------------------------------------------------------------------
# NPC ranged/magic swing (projectile)
# ------------------------------------------------------------------

def _npc_swing_projectile(equipment, session, st, npc, defs, tick):
    """Ranged/magic NPC swing (Session C, build-past-rsmod: formulas
    from rsmod NvPRangedAccuracy / NvPMagicAccuracy / NvPRangedMaxHit
    / NvPMagicMaxHit; FX choreography from ElementalSpells.kt +
    PlayerAttackManager.queueRangedHit). At the swing: cast anim +
    launch spotanim + cast sound, projectile packet, rolls, the hit
    queued with the DISTANCE-DELAYED tick count (1 + endTime // 30 —
    ProjAnim.kt:34), the player's defend anim scheduled at the
    projectile's arrival (queueMagicHit doc: clientDelay 'determines
    when the target's block animation should play'), and the impact
    (or failedspell splash) spotanim + hit sound at that same
    clientDelay."""
    npc.action_delay = tick + defs.attackrate
    magic = defs.attack_style == "magic"

    # Cast presentation. Hand-verified anims (rsmod-toml, whether
    # baked into the DB entry or read from the local toml) win;
    # otherwise magic casters use human_caststrike — both the
    # seq-prefix fallback AND the DB's keyword scoring resolve
    # punch-type anims for humanoid casters (the Wizard's DB match
    # is human_attack_salamander), wrong for a spell.
    cast_anim = defs.attack_anim
    if magic and defs.anim_source not in ("rsmod-toml", "npcs.toml"):
        cast_anim = SEQ_HUMAN_CASTSTRIKE
    _play_npc_anim(st, npc, cast_anim, ANIM_PRIO_ATTACK)
    if magic:
        _send_npc_spotanim(session, npc.index, SPOT_WINDSTRIKE_CAST,
                           height=SPOT_CAST_HEIGHT, delay=0)
        _synth_sound(session, SYNTH_WINDSTRIKE_CAST)
    else:
        _synth_sound(session, defs.attack_sound)

    # Flight time from the bounds distance (nearest footprint tile).
    size = npc.size
    px, pz = session.cur_x, session.cur_z
    nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
    dist = max(abs(px - nx), abs(pz - nz))
    cfg = PROJ_MAGIC_SPELL if magic else PROJ_ARROW
    travel = (SPOT_WINDSTRIKE_TRAVEL if magic
              else SPOT_BRONZE_ARROW_TRAVEL)
    end_time = proj_end_time(cfg, dist)
    hit_delay = proj_hit_delay(end_time)
    projectile = ProjAnim.from_type(
        cfg,
        spotanim=travel,
        end_time=end_time,
        source_index=npc.index + 1,
        target_index=-(session.player_index + 1),
        start_coord=(npc.level, npc.cur_x, npc.cur_z),
        end_coord=(npc.level, session.cur_x, session.cur_z),
    )
    _broadcast_proj_anim(session, projectile)

    # Rolls — same InternalNpcAccuracy / InternalNpcMaxHits shapes
    # as melee, with the style's level + bonus; the player's defence
    # differs per style (ranged: plain defence roll vs worn
    # defence_ranged; magic: the 70/30 blend vs worn defence_magic).
    weapon = session.worn[WEARPOS_RIGHTHAND]
    wid = weapon[0] if weapon is not None else None
    com_mode = session.varps.get_varp(43)
    _, style = equipment.stance_type_style(wid, com_mode)
    bonuses = worn_bonuses(equipment, session)
    if magic:
        from engine.game.npc_world import npc_effective_level
        atk_roll = npc_attack_roll(
            npc_effective_level(npc, defs, "magic"), defs.attack_magic)
        def_roll = player_magic_defence_roll(
            session.stats[STAT_MAGIC][0],
            session.stats[STAT_DEFENCE][0], style,
            bonuses[PARAM_DEFENCE_MAGIC],
            defence_prayer_pct(session),
            magic_attack_prayer_pct(session))
        max_hit = npc_max_hit(
            npc_effective_level(npc, defs, "magic"), defs.magic_strength)
    else:
        atk_roll = npc_attack_roll(
            npc_effective_level(npc, defs, "ranged"), defs.attack_ranged)
        def_roll = player_defence_roll(
            session.stats[STAT_DEFENCE][0], style,
            bonuses[PARAM_DEFENCE_RANGED],
            defence_prayer_pct(session))
        max_hit = npc_max_hit(
            npc_effective_level(npc, defs, "ranged"), defs.ranged_strength)
    if random.random() < hit_chance(atk_roll, def_roll):
        damage = random.randint(0, max_hit)
    else:
        damage = 0
    # R3 — OpenRune NvPCombat.setAttackVars (before retaliate queue)
    npc.last_attack = tick
    npc.attacking_player = session.player_index
    st.last_combat = tick
    st.aggressive_npc_index = npc.index
    # rsmod NvPCombat: retaliation queued BEFORE the hit (delay=1
    # for melee; for projectiles rsmod also uses delay=1 — the
    # retaliate fires next tick, not at hit landing).
    st.player_retaliate_queue.append([npc.index, tick + 1])
    hit_type = HitType.MAGIC if magic else HitType.RANGED
    st.incoming_hits.append(IncomingHit(
        source_index=npc.index, damage=damage, delay=hit_delay,
        hit_type=hit_type))

    # Arrival FX at clientDelay (= endTime): defend anim, impact or
    # splash spotanim, hit or spellfail sound.
    _play_player_anim(session, st,
                           _player_block_anim(equipment, session),
                           ANIM_PRIO_DEFEND, delay=end_time)
    if magic:
        if damage > 0:
            _send_player_spotanim(session, SPOT_WINDSTRIKE_IMPACT,
                                  height=SPOT_IMPACT_HEIGHT,
                                  delay=end_time)
            _synth_sound(session, SYNTH_WINDSTRIKE_HIT,
                         delay=end_time)
        else:
            _send_player_spotanim(session, SPOT_FAILEDSPELL_IMPACT,
                                  height=SPOT_IMPACT_HEIGHT,
                                  delay=end_time)
            _synth_sound(session, SYNTH_SPELLFAIL, delay=end_time)
    logger.info(f"[{session.username}] {npc.name} casts/shoots "
                f"({defs.attack_style}) dist={dist} "
                f"endTime={end_time}cc hitDelay={hit_delay}t: "
                f"atk={atk_roll} def={def_roll} "
                f"p={hit_chance(atk_roll, def_roll):.3f} "
                f"max={max_hit} dmg={damage}")


# ------------------------------------------------------------------
# player block anim
# ------------------------------------------------------------------

def _player_block_anim(equipment, session):
    """OpenRune PlayerExtensions.resolveDefendAnim:

    Priority (items.toml param.defend_anim):
      1. lefthand (shield) defend_anim, if != human_unarmedblock
      2. righthand (weapon) defend_anim
      3. fallback: human_unarmedblock (424)

    Uses the 692-item lookup from defend_anim_data (extracted from
    OpenRune server cache) instead of the partial rsmod_objs.toml
    block_anim field.
    """
    from api.combat.combat_commons.defend_anim_data import resolve_defend_anim
    weapon = session.worn[WEARPOS_RIGHTHAND]
    shield = session.worn[WEARPOS_LEFTHAND]
    wid = weapon[0] if weapon is not None else None
    sid = shield[0] if shield is not None else None
    return resolve_defend_anim(wid, sid)
