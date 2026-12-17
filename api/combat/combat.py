import logging
import os
from pathlib import Path

from config import DATA_DIR, RUNELITE_HOME
from api.config.refs import components, varbits

from api.combat.combat_weapon.special_attack_energy import add_special_energy
from api.combat.combat_commons import (
    COMBAT_ACTIVECOMBAT_DELAY, CombatState, NPC_AGGRESSION_RANGE,
    NPC_MAX_RANGE,
)
from engine.game.inv import INV_WORN, get_inv
from api.combat.combat_formulas.combat_formulas import combat_level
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
from api.mechanics.toxins.npc_poison import NpcToxins
from api.mechanics.toxins.player_poison import process_poison
from api.mechanics.toxins.npc_burns import NpcBurns
from api.combat.hit.player_hit_processor import apply_incoming_hits
from api.stats.player_regen import regenerate_hitpoints
from api.stats.stats import STAT_HITPOINTS, init_stats

logger = logging.getLogger("rsprox.combat")

_SPEC_REGEN_INTERVAL = 50
_SPEC_REGEN_AMOUNT = 100


def _spec_energy_regen(session):
    clock = getattr(session, "spec_regen_clock", None)
    if clock is None:
        return
    session.spec_regen_clock = clock - 1
    if session.spec_regen_clock > 0:
        return
    session.spec_regen_clock = _SPEC_REGEN_INTERVAL
    add_special_energy(session, _SPEC_REGEN_AMOUNT)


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
# NPC main hunts before processing retaliation.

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
        self.offline_combat = CombatState()
        self.npc_toxins = NpcToxins()
        self.burns = NpcBurns()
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
        # mapped by the parallel enum 2776. content/interfaces/equipment_tab.py
        # registers the Remove/Examine handlers against these — the 387
        # default inventory/worn registrations never covered them,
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
        the API inventory and PvN combat plugins, which read self.equip_ctx,
        self.inv_comp, self.worn_slot_comps and self.npc_combat at startup."""
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.player_output.interfaces import IfEvent

        # inventory:items (149:0) — dynamic cc children need server
        # IF_SETEVENTS for subs 0..27 (rsmod InvOpenScript, exact mask).
        # IF_SETEVENTS data is orthogonal to click dispatch — it stays.
        inv_comp = components.inventory_items
        self.inv_comp = inv_comp        # read by HeldOpScript
        COMPONENT_EVENTS[inv_comp] = (
            0, 27, inventory_events_mask(IfEvent))

        # Build the EquipCtx shared by all equipment-ops handlers.
        # The namedtuple stays: it is the first-positional-arg
        # convention of every combat_equipment_ops function.
        # HeldOpScript and WornOpScript capture it at startup.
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
                    f"handlers live in the API plugins)")

    def init_session(self, session):
        session.stats = init_stats()
        session.worn = get_inv(session, INV_WORN)
        session.max_hp = session.stats[STAT_HITPOINTS][0]
        session.hp = session.max_hp
        session.combat = CombatState()
        session.spec_regen_clock = _SPEC_REGEN_INTERVAL
        session.player_info_state.combat_level = combat_level(session.stats)

    # ------------------------------------------------------------------
    # equipment stats — thin wrapper for content/interfaces/equipment_tab.py
    # ------------------------------------------------------------------
    def equipment_bonus_texts(self, session):
        """{component_name: text} for the equipment-stats interface (84)
        — thin wrapper delegating to combat_equipment_ops."""
        from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts as _ebt
        return _ebt(self.equip_ctx, session)

    def process_tick(self, session, tick):
        state = getattr(session, "combat", None)
        if state is None:
            return
        if state.dying_ticks >= 0:
            process_dying(self.server, session, state)
        else:
            regenerate_hitpoints(session)
            _spec_energy_regen(session)
        process_poison(session, state, tick)

    def process_npc_main(self, sessions, tick):
        """Finish due NPC queues before any NPC can chase or swing."""
        # TSPS World runs the burn task before the NPCs resolve ordinary hits.
        try:
            self.burns.process(self.server, self.npc_combat, self.seq_durations, sessions, tick)
        except Exception:
            logger.exception("NPC burn phase failed")

        if self.offline_combat.deaths:
            process_deaths(self.server, self.npc_combat, None, self.offline_combat)

        ready = []
        for session in sessions:
            st = getattr(session, "combat", None)
            if st is None or not getattr(session, "logged_in", True):
                continue
            try:
                # An NPC killed by a queued hit starts its death countdown next tick.
                process_deaths(self.server, self.npc_combat, session, st)
                process_aggression(self.server, self.npc_combat, session, st, tick)
                process_retaliates(self.server, self.npc_combat, session, st, tick)
                apply_pending_hits(self.server, self.npc_combat,
                                   self.seq_durations, session, st, tick, toxins=self.npc_toxins)
            except Exception:
                logger.exception("NPC combat queue failed for %s", session.username)
                continue
            ready.append((session, st))

        try:
            self.npc_toxins.process(self.server, self.npc_combat, self.seq_durations, sessions, tick)
        except Exception:
            logger.exception("NPC toxin phase failed")

        for session, st in ready:
            if st.dying_ticks >= 0 or not getattr(session, "logged_in", True):
                continue
            try:
                npc_combat_tick(self.server, self.equipment, self.npc_combat,
                                session, st, tick)
            except Exception:
                logger.exception("NPC combat turn failed for %s", session.username)

    def process_player_combat_queue(self, session, tick):
        """Run player retaliation and land incoming hits before interaction."""
        st = getattr(session, "combat", None)
        if st is None:
            return
        process_player_retaliate(self.server, self.equipment,
                                self.npc_combat, session, st, tick)
        apply_incoming_hits(self.server, session, st, tick)
