"""
combat.py — melee combat (Session A: equipment + player-vs-NPC;
Session B: NPC retaliation; Session C: regen, real player death,
size>1 NPCs, ranged/magic NPC attacks).

Scope:
  * Equipment (A): Wield/Wear from the inventory, Remove from the worn
    tab, UPDATE_INV_FULL for inv 93 (inventory) + inv 94 (worn),
    appearance worn-item rendering, bonus aggregation, combat-tab weapon
    category, live equipment-stats numbers.
  * Player attack loop (A): OPNPC Attack -> chase -> swing on a
    weapon-speed timer -> accuracy/max-hit rolls -> 1-tick-delayed hit
    -> NPC hitsplat + health bar + block anim -> combat XP + levels.
  * NPC death (A): death anim, delay by the anim's tick length, despawn,
    param_46 drop, respawn.
  * NPC retaliation (B, rsmod NvPCombat): hit NPCs queue a 1-tick
    retaliate op, chase with the naive step factory, swing every
    attackrate ticks (first swing attackrate/2 after retaliating),
    accuracy/max-hit vs the player's defence, 1-tick-delayed hit ->
    player hitsplat + health bar + defend anim/sound + HP tracking.
  * Facing (B): FACE_PATHINGENTITY both ways — the player face-locks
    the target at the Attack click, the NPC face-locks the player when
    it retaliates.
  * Spawn leash (B, rsmod NpcExtensions.retaliate + PlayerEscape mode):
    a player farther than maxRange+attackRange (8) from the NPC's SPAWN
    makes it retreat instead of fight; the retreat stays inside the
    spawn +/- maxRange box and gives up when the player leaves range 25.
  * Player death (C, rsmod PlayerDeath.kt): 0 hp starts the real death
    sequence — input lock, anim 836 at +2 ticks, at +6 ticks the combat
    queues clear, death jingle 90 plays, "Oh dear, you are dead!",
    telejump to Lumbridge (3221, 3218), anim reset, statRestoreAll.
    No item drops (upstream-faithful: rsmod's own TODO).
  * Regen (C): NPC hp +1 toward max on the rsmod NpcRegenProcessor
    clock (npc_world.py); player hp +1 toward max every 100 ticks
    (StatRegenScript healthRegen).
  * Size>1 NPCs (C): rsmod StepValidator size parameter, exclusive-
    rectangle melee reach both ways (ReachStrategy/RectangularBounds —
    diagonal-only contact is NOT reach), size-aware chase/escape with
    player-overlap avoidance.
  * Ranged/magic NPCs (C, build-past-rsmod): attack-style routing,
    rsmod NvP ranged/magic accuracy + max-hit formulas,
    PROJANIM_SPECIFIC_V4 projectiles, cast/impact spotanims,
    distance-delayed hits (1 + endTime // 30), per-NPC attack_range
    gating instead of melee reach.
  * Combat DB primary (C rev2): npc_combat_data.json (the
    npc_combat_scraper.py merge of cache params + OSRS Wiki + rsmod
    toml overrides — 4,363 NPCs, 91.9% anims, 98.1% wiki data) is the
    primary source for anims/sounds, attack styles+types, attack
    speeds, respawns, stat/bonus gap-fill, and wiki drop tables
    (Always rows + one weighted roll per kill). The toml/seq-prefix
    machinery survives as the fallback chain for DB-less NPCs.

Ground truth (every formula/wire fact below was verified against these
sources — cite them when extending):
  rsmod   /tmp/rsmod    api/combat/combat-scripts/PvNCombat.kt + NvPCombat.kt
                          + scripts/NpcRetaliateScript.kt,
                        api/combat/combat-manager/PlayerAttackManager.kt
                          (queueMeleeHit: retaliate queued + target defend
                          anim played at SWING time),
                        api/combat/combat-commons/npc/NpcExtensions.kt
                          (canRetaliate, combatDefaultRetaliateOp:
                          actionDelay = clock + attackRate/2, leash) +
                          player/PlayerExtensions.kt (resolveDefendAnim),
                        api/combat-accuracy/*, api/combat-maxhit/*,
                        api/combat/combat-formulas/accuracy/AccuracyOperations.kt
                          + accuracy/melee/NvPMeleeAccuracy.kt
                          + maxhit/melee/NvPMeleeMaxHit.kt,
                        api/npc/hit/processor/StandardNpcHitProcessor.kt
                          (defend SOUND at hit-landing time),
                        api/player/hit/processor/StandardPlayerHitProcessor.kt
                          (hit invalidated if the source NPC died;
                          hit/block sounds; headbar),
                        api/game-process/npc/mode/NpcPlayerEscapeModeProcessor.kt,
                        api/npc/headbar/InternalNpcHeadbars.kt,
                        api/death/NpcDeath.kt,
                        api/player/worn/HeldEquipOp.kt + WornUnequipOp.kt,
                        api/inv-plugin/{HeldOpScript,WornOpScript,InvOpenScript}.kt,
                        api/combat/combat-weapon/{types,styles}/configs/*.kt,
                        engine/game/type/seq/SeqType.kt (tickDuration)
  rsprot  /tmp/rsprot   protocol/osrs-239 (SynthSoundEncoder, hit/headbar
                        encoders, PlayerFacingEncoder + NpcFaceEncoder +
                        internal Face.kt — the encoders themselves live in
                        npc_info.py / protocol_defs_r239.py patches)
  data    dump.npc / dump.obj / dump.seq / symbols/*.sym (osrs-dumps)
          rsmod_npcs.toml (rsmod cache-enricher NPC data,
          delivered as combat_data_v1.zip -> D:\\rsprox-py\\data\\)

Wire-up (see combat_patch_v1.md):
    GameServer.__init__ : self.combat_system = CombatSystem(self)
    add_player          : combat_system.init_session(session)   (before
                          send_login_packets — stats must exist)
    _process_tick       : combat_system.process_tick(session, tick)
                          (after movement + interaction processing)
"""

import logging
import os
from pathlib import Path

from config import DATA_DIR, RUNELITE_HOME
from api.config.refs import components, varbits

# step_factory/step_validator used by combat_pvn and combat_nvp

from api.combat.combat_commons import (
    COMBAT_ACTIVECOMBAT_DELAY, CombatState, NPC_AGGRESSION_RANGE,
    NPC_MAX_RANGE, PLAYER_HEALTH_REGEN_INTERVAL,
)
from engine.game.inv import INV_WORN, get_inv
from api.stats.stats import init_stats
from api.combat.combat_formulas.combat_formulas import combat_level
from api.stats.stats import STAT_HITPOINTS
from api.combat.combat_weapon.combat_equipment import (
    EquipmentDefs, EQUIPMENT_STATS_ENUM_ID,
    EQUIPMENT_STATS_SLOT_COMPONENTS_FALLBACK,
    WORN_ENUM_ID, WORN_SLOT_COMPONENTS_FALLBACK,
    inventory_events_mask,
)
from api.npc.combat_npc_defs import NpcCombatDefs, SeqDurations
from api.inv_plugin.combat_equipment_ops import EquipCtx
from api.combat.combat_scripts.combat_nvp import (
    _npc_engage, npc_combat_tick, process_player_retaliate,
    process_retaliates,
)
from api.combat.death.npc_death import process_deaths
from api.combat.death.player_death import process_dying
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.combat.hit.player_hit_processor import apply_incoming_hits
from api.stats.player_regen import player_regen

from api.mechanics.toxins.player_poison import process_poison

logger = logging.getLogger("rsprox.combat")

# ── Special attack energy regeneration ─────────────────────────────────
# OpenRune Constants.spec_regen_interval = 50 ticks (30 seconds).
# Every interval, +100 energy (10%) up to 1000 (100%).
_SPEC_REGEN_INTERVAL = 50
_SPEC_MAX_ENERGY = 1000
_SPEC_REGEN_AMOUNT = 100
_VARP_SA_ENERGY = 300


def _spec_energy_regen(session):
    """OpenRune SpecialEnergyScript.specRegen: every 50 ticks, restore
    10% special attack energy (varp 300), capped at 1000."""
    clock = getattr(session, "spec_regen_clock", None)
    if clock is None:
        return
    session.spec_regen_clock = clock - 1
    if session.spec_regen_clock > 0:
        return
    session.spec_regen_clock = _SPEC_REGEN_INTERVAL
    current = session.varps.get_varp(_VARP_SA_ENERGY)
    if current < _SPEC_MAX_ENERGY:
        new = min(_SPEC_MAX_ENERGY, current + _SPEC_REGEN_AMOUNT)
        session.varps.set_varp(_VARP_SA_ENERGY, new)


# ── Unprovoked NPC aggression ──────────────────────────────────────────
# Sitting E (master_plan_v2 §4). Merged in from the former
# api/combat/combat_scripts/npc_aggression.py — one function, one caller,
# and an rsmod port rather than an OpenRune file, so no file-to-file
# mapping is lost.
#
# Engine reference: rsmod NpcPlayerHuntProcessor.kt (playerhunt) +
# HuntBuilds.kt — the checks ported here, in their order:
#
#   * npc is a valid target (not dead) and not already interacting
#     (target_index / escaping) — rsmod isValidTarget + hasInteraction
#   * hunt enabled — proxy: the per-NPC file card carries
#     `aggressive = True` (wiki), loaded onto NpcCombatDefs.file_cards
#     by npc_content_loader duty (a). REQUIRES Sitting D.
#   * not-too-strong (HuntCheckNotTooStrong.OutsideWilderness):
#     player.combat_level > npc.vislevel * 2 -> skip. NOTE: this is the
#     rsmod engine rule, verified in NpcPlayerHuntProcessor.kt — NOT
#     the "2x + 1" folk formula; the wilderness exemption is deferred
#     exactly like rsmod's own `isInWilderness() = false` stub.
#   * checkNotCombat (varp.lastcombat): player recently in combat ->
#     skip. st.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick, the same
#     constant rsmod uses (combat_activecombat_delay = 8). Singles
#     behavior: also skip while the player is actively attacking
#     (st.target_index) or has engaged NPCs.
#   * checkNotCombatSelf (varn.lastcombat): NPC recently hit -> skip.
#     npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick.
#
# Deliberate deviations from rsmod (all noted, all inert or deferred):
#   * hunt range: NPC_AGGRESSION_RANGE for every NPC — we don't carry
#     per-NPC cache huntrange. The scan is player-centric through the
#     zone index (geometrically identical for a symmetric chebyshev
#     range, and one query per player instead of one per NPC).
#   * checkVis LineOfSight — no LoS query yet; the spawn-leash
#     pre-check (the same box process_retaliates enforces) keeps
#     edge-of-range engagements from instantly escaping instead.
#   * tolerance (10-minute area timer) — DEFERRED, carried inert
#     (master_plan_v2 §4.3). Ship radius + level rule first.
#   * multi-combat / random target selection among candidates —
#     single-player server; first eligible NPC engages, one per tick.
#
# Engagement reuses the retaliate machinery verbatim: set
# attacking_player + action_delay (combatDefaultRetaliate), then
# _npc_engage (opPlayer2) — the engaged NPC flows through the existing
# npc_combat_tick chase/swing loop with zero new combat code.
#
# Called from CombatSystem.process_tick, immediately before
# process_retaliates.

def process_aggression(server, npc_combat, session, st, tick):
    """Per-tick unprovoked-aggression scan for one player. Cheap in
    steady state: any engagement or recent combat short-circuits
    before the zone query — EXCEPT in multiway, where rsmod skips the
    checkNotCombat / checkNotCombatSelf hunt filters entirely
    (NpcPlayerHuntProcessor.kt:84-100), so aggressive NPCs keep
    stacking onto an already-fighting player (GWD-style piling)."""
    if st.dying_ticks >= 0:
        return
    # rsmod gates BOTH not-combat filters on the PLAYER's multi state
    # (player.isInMulti). Live lookup rather than rsmod's cached
    # varbit: equivalent at this call point (aggression runs before
    # this tick's movement, so coords match the indicator computed at
    # the end of last tick) and consistent with the pvn/nvp gates.
    from api.areas.multiway import in_multiway
    _multi = in_multiway(session)
    # checkNotCombat + singles: actively fighting or engaged -> no
    # new aggressors. Skipped in multiway (rsmod hunt).
    if not _multi:
        if st.target_index is not None or st.engaged_npcs:
            return
        if st.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            return
    cards = npc_combat.file_cards
    if not cards:
        return                       # pre-sitting-D safety: no data
    player_cb = (session.player_info_state.combat_level
                 or combat_level(session.stats))
    world = server.npc_world
    px, pz = session.cur_x, session.cur_z
    for npc in world.npcs_in_range(px, pz, session.cur_level,
                                   NPC_AGGRESSION_RANGE):
        if npc.dead or npc.target_index is not None or npc.escaping:
            continue
        card = cards.get(npc.type_id)
        if card is None or card.get("aggressive") is not True:
            continue
        vislevel = npc.defn.vislevel if npc.defn is not None else -1
        if vislevel <= 0:
            continue                 # unattackable / level-less
        if player_cb > vislevel * 2:
            continue                 # not-too-strong (rsmod rule).
                                     # W1 adds the wilderness
                                     # exception (rsmod
                                     # OutsideWilderness): suspended
                                     # inside the wild.
        if not _multi and npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            continue                 # checkNotCombatSelf — skipped in
                                     # multiway (rsmod hunt)
        defs = npc_combat.get(npc.type_id)
        # Spawn-leash pre-check: same box process_retaliates enforces
        # (wanderRange > 0 gate matches OpenRune — pinned NPCs don't
        # leash), so we never engage an NPC that would escape on its
        # first combat tick.
        if npc.wander_radius > 0:
            aggro_range = NPC_MAX_RANGE + defs.attack_range
            if (max(abs(px - npc.spawn_x),
                    abs(pz - npc.spawn_z)) > aggro_range):
                continue
        # combatDefaultRetaliate-equivalent, then the shared engage
        # (opPlayer2). _npc_engage adds to st.engaged_npcs, so the
        # top-of-function gate suppresses further scans next tick.
        npc.attacking_player = session.player_index
        npc.action_delay = tick + defs.attackrate // 2
        logger.info(f"[{session.username}] {npc.name} (slot "
                    f"{npc.index}) aggro: player cb {player_cb} <= "
                    f"2x lvl {vislevel}")
        _npc_engage(npc_combat, session, st, npc, defs, tick)
        if not _multi:
            return                   # singles: one aggressor per tick
        # multiway: keep scanning — every eligible NPC in range
        # engages this same tick (rsmod hunts run per-npc).


class CombatSystem:
    """Server-level combat: data loading + handler install + tick logic.

    Created once in GameServer.__init__ (after entity_defs/dumps_loader/
    npc_world exist). All per-player state lives on the session
    (session.stats/worn/hp/combat) via init_session().
    """

    def __init__(self, server):
        self.server = server
        self.defs = server.entity_defs
        loader = getattr(server, "dumps_loader", None)
        self.loader = loader
        dumps_path = Path(loader.path) if loader is not None else None

        # combat data dir: env override -> project DATA_DIR -> ~/.runelite-offline/data
        candidates = [
            os.environ.get("COMBAT_DATA_PATH"),
            DATA_DIR,
            RUNELITE_HOME / "data",
        ]
        data_dir = next((Path(p) for p in candidates
                         if p and Path(p).exists()),
                        DATA_DIR)
        logger.info(f"combat: data dir {data_dir}")

        from api.parsers.sym_resolve import load_sym_names
        seq_names = load_sym_names(dumps_path, "seq.sym")
        obj_names = load_sym_names(dumps_path, "obj.sym")
        self.equipment = EquipmentDefs(self.defs)
        self.npc_combat = NpcCombatDefs(
            self.defs, data_dir / "rsmod_npcs.toml", seq_names,
            obj_names)
        self.seq_durations = SeqDurations(dumps_path).load() \
            if dumps_path else SeqDurations(Path("."))

        # declared UI ids (api/config/refs.py)
        self.varbit_weapon_category = varbits.combat_weapon_category   # 357
        self.comp_combat_title = components.combat_interface_title
        self.comp_combat_category = components.combat_interface_category
        # worn slots stay cache-driven — enum 2775 is a bulk content
        # enum, the same split rsmod makes with EnumTypeMapResolver.
        self.worn_slot_comps = self._resolve_slot_comps(
            WORN_ENUM_ID, 387, WORN_SLOT_COMPONENTS_FALLBACK)
        # The equipment-stats screen (84) draws its OWN worn slots,
        # mapped by the parallel enum 2776. content/equipment_tab.py
        # registers the Remove/Examine handlers against these — the 387
        # registrations in content/combat_plugin.py never covered them,
        # which is why clicking a slot on that screen did nothing.
        self.equipment_slot_comps = self._resolve_slot_comps(
            EQUIPMENT_STATS_ENUM_ID, 84,
            EQUIPMENT_STATS_SLOT_COMPONENTS_FALLBACK)

        self._install_data()

    # ------------------------------------------------------------------
    # install-time resolution
    # ------------------------------------------------------------------
    # _load_sym moved to api/parsers/sym_resolve.load_sym_names
    # (batch 1, move #8).

    def _resolve_slot_comps(self, enum_id, iface, fallback):
        """wearpos -> (iface, child) from a cache wearpos->component
        enum; falls back to the verified literal table if the enum or
        its components are missing.

        Two callers, both bulk content enums — the same split rsmod
        makes with EnumTypeMapResolver:
          2775 equipment_tab_to_slots_map    -> wornitems (387)
          2776 equipment_stats_to_slots_map  -> equipment (84)
        """
        out = {}
        enum = (self.loader.enums.get(enum_id)
                if self.loader is not None else None)
        if enum:
            for wearpos, comp_name in enum.get("values", {}).items():
                comp = self.loader.component_ids.get(comp_name)
                if comp is not None:
                    try:
                        out[int(wearpos)] = comp
                    except (TypeError, ValueError):
                        pass
        if not out:
            logger.warning(f"combat: enum {enum_id} unresolved — using "
                           f"literal interface-{iface} slot table")
            out = {wp: (iface, child) for wp, child in fallback.items()}
        return out

    def _install_data(self):
        """COMPONENT_EVENTS + shared combat data builds ONLY. All
        click/op handler registrations moved to
        content/combat_plugin.py (Phase 3 of the event-bus
        migration) — the plugin reads self.equip_ctx, self.inv_comp,
        self.worn_slot_comps and self.npc_combat at startup."""
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.player_output.interfaces import IfEvent

        # inventory:items (149:0) — dynamic cc children need server
        # IF_SETEVENTS for subs 0..27 (rsmod InvOpenScript, exact mask).
        # IF_SETEVENTS data is orthogonal to click dispatch — it stays.
        inv_comp = components.inventory_items
        self.inv_comp = inv_comp        # read by content/combat_plugin.py
        COMPONENT_EVENTS[inv_comp] = (
            0, 27, inventory_events_mask(IfEvent))

        # Build the EquipCtx shared by all equipment-ops handlers.
        # The namedtuple stays: it is the first-positional-arg
        # convention of every combat_equipment_ops function.
        # content/combat_plugin.py captures it at plugin startup.
        self.equip_ctx = EquipCtx(
            equipment=self.equipment,
            server=self.server,
            varbit_weapon_category=self.varbit_weapon_category,
            comp_combat_title=self.comp_combat_title,
            comp_combat_category=self.comp_combat_category,
        )

        # Build autocast slot → spellbook component child mapping.
        # enum_1986 maps slot (1-58) → spell obj sym name.  The spell
        # obj's param_596 gives the component ref "magic_spellbook:X"
        # which resolves to interface 218, child N — the same key used
        # by ELEMENTAL_SPELLS.
        self._autocast_slot_to_child = {}
        if self.loader is not None:
            enum_1986 = self.loader.enums.get(1986, {}).get("values", {})
            for slot, obj_sym in enum_1986.items():
                # obj_sym is like "01_wind_strike" — find the obj by sym
                obj_entry = self.defs.objs_by_sym.get(obj_sym)
                if obj_entry is None:
                    continue
                # param_596 = "magic_spellbook:wind_strike" → child ID
                p596 = obj_entry.params.get("param_596", "")
                if ":" in p596:
                    # resolve "magic_spellbook:wind_strike" → (218, child)
                    comp = self.loader.component_ids.get(p596)
                    if comp is not None:
                        self._autocast_slot_to_child[slot] = comp[1]
        self.autocast_slot_to_child = self._autocast_slot_to_child
        logger.info(f"Autocast: mapped {len(self._autocast_slot_to_child)}"
                    f" spell slots → component children")

        logger.info(f"combat: data installed (inv={inv_comp}, "
                    f"{len(self.worn_slot_comps)} worn slots — click "
                    f"handlers live in content/combat_plugin.py)")

    # ------------------------------------------------------------------
    # per-session init (call BEFORE send_login_packets — the stat loop
    # there reads session.stats)
    # ------------------------------------------------------------------
    def init_session(self, session):
        session.stats = init_stats()
        # [rsmod InvMapInit.cacheCommons] — the container lives in
        # session.invs; session.worn is a cached reference to it.
        session.worn = get_inv(session, INV_WORN)
        session.max_hp = session.stats[STAT_HITPOINTS][0]
        session.hp = session.max_hp
        session.combat = CombatState()
        session.regen_clock = PLAYER_HEALTH_REGEN_INTERVAL
            # rsmod StatRegenScript.initRegenTimers: softTimer(...) set
            # at LOGIN, so the first fire is a full interval in.
        session.spec_regen_clock = _SPEC_REGEN_INTERVAL
            # OpenRune SpecialEnergyScript.initRegenTimer:
            # softTimer("timer.spec_regen", 50) — first fire is a full
            # interval (30 seconds) after login.
        session.player_info_state.combat_level = combat_level(session.stats)
        # A fresh session starts with an empty engaged set, so sweep any
        # NvP state a previous session left on the (persistent) NPCs.
        world = getattr(self.server, "npc_world", None)
        if world is not None:
            for npc in world.npcs.values():
                npc.target_index = None
                npc.escaping = False
                npc.blocked_ticks = 0

    # ------------------------------------------------------------------
    # equipment stats — thin wrapper for content/equipment_tab.py
    # ------------------------------------------------------------------
    def equipment_bonus_texts(self, session):
        """{component_name: text} for the equipment-stats interface (84)
        — thin wrapper delegating to combat_equipment_ops."""
        from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts as _ebt
        return _ebt(self.equip_ctx, session)

    # ------------------------------------------------------------------
    # Tick — called from GameServer._process_tick AFTER movement +
    # interaction processing, BEFORE build_tick_packets (same-tick ext-info
    # delivery: npc_world.clear_tick_state ran at the start of the
    # global tick, so hitsplats/anims set here encode this tick).
    # ------------------------------------------------------------------
    def process_tick(self, session, tick):
        st = getattr(session, "combat", None)
        if st is None:
            return
        # per-tick animation arbitration: reset moved to
        # player_post_tick_process (after ext-info is encoded and
        # clear_pending runs). Resetting here wipes priorities set
        # during process_interaction (player attack), allowing the
        # NPC's defend anim to overwrite the player's attack anim.
        # Player death countdown + regen (Session C). Dying runs first:
        # the countdown must advance even while every combat loop below
        # is guarded, and regen is suppressed during it (statRestoreAll
        # at the end of the sequence makes it moot anyway).
        if st.dying_ticks >= 0:
            process_dying(self.server, session, st)
        else:
            player_regen(session)
            _spec_energy_regen(session)
        # Poison cycle (api/mechanics/toxins/player_poison) — every
        # tick; self-arms from the persisted varp-102 severity after
        # login and cures on death internally.
        process_poison(session, st, tick)
        # process_deaths + apply_pending_hits moved to run_npc_combat
        # (combat_timing_audit_patch_v1). Landing player→NPC hits here
        # — AFTER process_interaction — decremented a delay-1 hit on
        # the same tick it was queued: 0-tick hits. OpenRune lands them
        # in npcMain.processQueues, one full tick after the swing and
        # BEFORE any NPC swings that tick; run_npc_combat is that phase.

        # attack_loop removed: the interaction processor fires the
        # combat handler (handle_attack_click) when in range.
        # Ongoing combat is kept alive by set_ap_range in the handler.

    def run_npc_combat(self, session, tick):
        """NPC queue + swing phase — runs BEFORE process_interaction
        in PlayerMainProcess (rsmod: npcMain before playerMain).

        Ordering (combat_timing_audit_patch_v1, mirrors OpenRune):
          1. process_deaths       — death countdowns (npc queue phase;
                                    ticks even while the player dies)
          2. process_aggression   — hunt runs before queues (rsmod
                                    NpcMainProcess: hunt → queues)
          3. process_retaliates   — NPC retaliate queue fires FIRST
                                    (OpenRune queues retaliate before
                                    the hit — queueMeleeHit comment)
          4. apply_pending_hits   — player→NPC hits LAND: exactly one
                                    tick after the swing (queued step 4
                                    last tick, decremented here), and
                                    before any NPC swings this tick
          5. process_player_retaliate + apply_incoming_hits — the
                                    player queue phase (playerMain
                                    queues run before its interaction)
          6. npc_combat_tick      — NPC attacks (npcMain interactions);
                                    the player's own attack follows in
                                    process_interaction, so its anim
                                    overwrites the defend anim set here
                                    — last write wins, as in rsmod.
        """
        st = getattr(session, "combat", None)
        if st is None:
            return
        # Queue phase — runs even while the player is dying (an NPC
        # killed just before the death must still finish its death
        # anim/drops; in-flight swings were cleared by _player_death,
        # so apply_pending_hits is a no-op then). process_deaths stays
        # BEFORE apply_pending_hits: a death started by a hit landing
        # this tick gets its first countdown decrement NEXT tick.
        process_deaths(self.server, self.npc_combat, session, st)
        # Sitting E — unprovoked aggression (rsmod playerhunt port).
        # Runs BEFORE retaliates: an aggro engagement this tick flows
        # into npc_combat_tick below like any retaliation would.
        # (Internally guarded for dying_ticks, as is process_retaliates
        # and process_player_retaliate.)
        process_aggression(self.server, self.npc_combat,
                           session, st, tick)
        process_retaliates(self.server, self.npc_combat,
                           session, st, tick)
        apply_pending_hits(self.server, self.npc_combat,
                           self.seq_durations, session, st, tick)
        process_player_retaliate(self.server, self.equipment,
                                self.npc_combat, session, st, tick)
        apply_incoming_hits(self.server, session, st, tick)
        if st.dying_ticks >= 0:
            return                  # no NPC swings at a dying player
        npc_combat_tick(self.server, self.equipment, self.npc_combat,
                        session, st, tick)