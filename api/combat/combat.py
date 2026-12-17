import logging
import os
from pathlib import Path

from config import DATA_DIR, RUNELITE_HOME
from api.config.refs import components, varbits

from api.combat.combat_weapon.special_attack_energy import add_special_energy
from api.combat.combat_commons import (
    COMBAT_ACTIVECOMBAT_DELAY, CombatState, NPC_AGGRESSION_RANGE,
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
    outside_leash, process_retaliates,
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


def process_aggression(server, npc_combat, session, st, tick):
    from api.areas.multiway import in_multiway

    if st.dying_ticks >= 0 or not npc_combat.file_cards:
        return
    multi = in_multiway(session)
    if not multi and (st.target_index is not None or st.engaged_npcs
                      or st.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick):
        return

    player_level = session.player_info_state.combat_level or combat_level(session.stats)
    world = server.npc_world
    for npc in world.npcs_in_range(session.cur_x, session.cur_z, session.cur_level, NPC_AGGRESSION_RANGE):
        if npc.dead or npc.target_index is not None or npc.escaping:
            continue
        card = npc_combat.file_cards.get(npc.type_id)
        if not card or card.get("aggressive") is not True:
            continue
        if not npc.defn or npc.defn.vislevel <= 0 or player_level > npc.defn.vislevel * 2:
            continue
        if not multi and npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            continue
        defs = npc_combat.get(npc.type_id)
        if outside_leash(npc, session, defs):
            continue
        _npc_engage(npc_combat, session, st, npc, defs, tick)
        if not multi:
            return


class CombatSystem:
    """Server-level combat: data loading + handler install + tick logic.

    Created once in GameServer.__init__ (after entity_defs/dumps_loader/
    npc_world exist). All per-player state lives on the session
    (session.stats/worn/hp/combat) via init_session().
    """

    def __init__(self, server):
        self.server = server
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

    def process_npc_main(self, sessions, tick, finished_deaths):
        """Finish due NPC queues before any NPC can chase or swing."""
        process_deaths(self.server, self.npc_combat, sessions, finished_deaths)
        try:
            self.burns.process(self.server, self.npc_combat, self.seq_durations, sessions, tick)
        except Exception:
            logger.exception("NPC burn phase failed")

        ready = []
        for session in sessions:
            st = getattr(session, "combat", None)
            if st is None or not getattr(session, "logged_in", True):
                continue
            try:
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
