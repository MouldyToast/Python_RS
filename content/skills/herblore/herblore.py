"""
content/skills/herblore/herblore.py — Herblore, fully standalone.

Auto-discovered by load_plugins("content", ...) like Cooking, Mining,
Smithing. Two files (this + herblore_defs.py), no api/skills additions.

  HERB CLEANING — held_op1 (click grimy herb). Instant clean, no menu,
      no animation. Auto-repeats every 2 ticks if the inventory still
      holds the same grimy herb.

  PESTLE GRINDING — held_u (item on pestle_and_mortar 233). Instant
      first grind, repeats every 3 ticks. Grinding anim 364.
      Chocolate bar alternative: also accepts knife (946), using
      cutting anim 1989 + sound 2605 + special message.

  UNFINISHED POTIONS — held_u (clean herb on vial of water / blood /
      coconut milk). Opens skillmulti menu (iface 270, mode 22 "Make")
      listing all unf potions the player has materials + level for.
      4-tick production cycle, mixing anim 363. Fourth lazy claimant
      of interface 270 (after Smithing, Cooking, CookingCombo), same
      chain + reentrancy guard pattern.

All subsystems drive production off "player_tick" unbound bus event.
Movement cancels. A new click replaces the running task.

  FINISHED POTIONS — held_u (unf + secondary). Opens skillmulti menu
      showing all makeable potions. 4-tick cycle.

  COMPLEX POTIONS — held_u (multi-input recipes: super combat, super
      antifire, forgotten brew). Same menu + production loop.

  HERB TAR — held_u (herb on swamp tar with pestle in inventory).
      Produces 15 tar per make, consuming 1 herb + 15 swamp tar.
      4-tick cycle.

All subsystems drive production off "player_tick" unbound bus event.
Movement cancels. A new click replaces the running task.

DEFERRED: Stamina potions, divine potions, barbarian mixes, Guthix
balance, Sanfew serum, weapon poison application, amulet of chemistry.

Reference: OpenRune content/skills/herblore/ for flow and timings;
Zenyte zip herblore/ for data coverage; rev-239 osrs-dumps for every
id (see herblore_defs).
"""

__all__ = ["HerblorePlugin"]

import logging
import random
from dataclasses import dataclass

from api.config import refs
from api.combat.combat_weapon.combat_equipment import WEARPOS_FRONT
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN
from api.player_output.output import (_flush_varps, _play_player_anim,
                                     _synth_sound)
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held, on_op_held_u
from api.skills.skill_xp import stat_advance
from api.skills import production_task
from api.stats.stats import STAT_HERBLORE
from api.inv_plugin.inventory_api import inv_exchange
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)
from content.skills.herblore.herblore_defs import (
    ANIM_MIX, ANIM_GRIND, ANIM_CUT, SOUND_CUT,
    CYCLE_CLEAN, CYCLE_GRIND, CYCLE_MIX,
    PESTLE_ID, KNIFE_ID, VIAL_WATER_ID,
    CLEANING_HERBS, CLEAN_BY_GRIMY,
    GRINDING_RECIPES, GRIND_BY_ITEM,
    UNF_POTIONS, UNF_BY_HERB, HERB_IDS, SPECIAL_BASE_IDS,
    FINISHED_POTIONS, FINISHED_BY_ITEM, FINISHED_EXCLUDE,
    COMPLEX_POTIONS,
    HERB_TARS, SWAMP_TAR_ID, TAR_QTY,
    BARBARIAN_MIXES, BarbarianMix,
    SKILLMULTI_IFACE,
    CS2_SKILLMULTI_SETUP, MODE_MAKE, MENU_CAP,
)

logger = logging.getLogger("rsprox.skills")


# ════════════════════════════════════════════════════════════════
# Production task — shared shape for all herblore subsystems.
# Cooking's _Task pattern: step(session) -> bool does ONE action,
# the loop owns anim/cadence/anchor.
# ════════════════════════════════════════════════════════════════

@dataclass
class _Task:
    """One queued herblore run.

        t == 0  first tick: execute immediately (1-tick delay was the
                queue-start from the interaction; the task starts on
                the NEXT player_tick after creation).
        t > 0   subsequent: count up, fire step() when t >= cycle.

    first_done tracks whether the first action has fired. OpenRune
    fires the first action at weakQueue delay=1 (next tick), then
    subsequent at the cycle interval.
    """
    step: object        # callable(session) -> bool
    anim: int           # anim to play each cycle (0 = none)
    sound: int = 0      # synth to play each cycle (0 = none)
    cycle: int = 2      # repeat interval (ticks between 2nd+ actions)
    count: int = 0      # 0 = unlimited (repeat until step returns False)
    anchor: tuple = None    # (x, z) at start — movement cancels
    t: int = 0
    done: int = 0
    first_done: bool = False
    guard: object = None         # callable(session)->bool; checked before anim


class HerblorePlugin(PluginScript):
    STAT = STAT_HERBLORE

    # ── amulet of chemistry ────────────────────────────────────
    _AMULET_ID = 21163          # amulet_of_chemistry
    _AMULET_IMBUED_ID = 29988   # amulet_of_chemistry_imbued_uncharged
    _AMULET_IDS = frozenset((_AMULET_ID,))
    _CHEM_CHANCE = 20           # 1-in-20 = 5%
    _CHEM_MAX_CHARGES = 5
    _CHEM_VARBIT = 16173        # charges_alchemists_amulet_quantity

    _CAPE_IDS = frozenset((9774, 9775, MAX_CAPE, MAX_CAPE_WORN))

    def __init__(self):
        self.server = None
        self.rng = random.Random()
        # Interface-270 chained pausebutton handler (fourth lazy
        # claimant after Smithing, Cooking, CookingCombo).
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False    # reentrancy guard

    # ── registration ────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
        production_task.register("herblore_task")

        # ── Phase 1A: Herb cleaning ────────────────────────────
        # on_op_held(bus, 1, grimy_id, handler) — click grimy herb
        for herb in CLEANING_HERBS:
            on_op_held(bus, 1, herb.grimy,
                       lambda session=None, obj_id=None, slot=None,
                              _h=herb, **kw:
                       self._start_clean(session, _h))

        # ── Phase 1B: Pestle grinding ──────────────────────────
        # on_op_held_u(bus, item_id, pestle_id, handler)
        for recipe in GRINDING_RECIPES:
            on_op_held_u(bus, recipe.item, PESTLE_ID,
                         lambda session=None, _r=recipe, **kw:
                         self._start_grind(session, _r, use_knife=False))
            # Chocolate bar alternative: knife
            if recipe.knife_alt:
                on_op_held_u(bus, recipe.item, KNIFE_ID,
                             lambda session=None, _r=recipe, **kw:
                             self._start_grind(session, _r, use_knife=True))

        # ── Phase 2: Unfinished potions ───────────────────────────
        # on_op_held_u(bus, herb_id, base_id, handler)
        # Register one held_u per (herb, base) pair. The dispatcher
        # tries both orientations, so one registration suffices.
        # Collect all unique (herb, base) pairs.
        _unf_pairs = set()
        for unf in UNF_POTIONS:
            pair = (unf.herb, unf.base)
            if pair not in _unf_pairs:
                _unf_pairs.add(pair)
                on_op_held_u(bus, unf.herb, unf.base,
                             lambda session=None, _b=unf.base, **kw:
                             self._start_unf(session, _b))

        # ── Herblore cape perk: grimy herb + vial → auto-clean ─
        # Registers (grimy_id, vial_water) for all 14 standard herbs
        # that have an unf potion. Cape check happens in handler.
        for herb in CLEANING_HERBS:
            clean_id = herb.clean
            if clean_id in UNF_BY_HERB:
                on_op_held_u(bus, herb.grimy, VIAL_WATER_ID,
                             lambda session=None, _g=herb.grimy,
                                    _c=clean_id, **kw:
                             self._cape_unf(session, _g, _c))

        # ── Phase 3: Finished potions ──────────────────────────────
        # Register held_u for every unique (unf, secondary) pair.
        # Same pattern as cooking_combo: one registration per
        # unordered pair, the dispatcher tries both orientations.
        _fin_pairs = set()
        for fp in FINISHED_POTIONS:
            pair = frozenset((fp.unf, fp.secondary))
            if pair not in _fin_pairs:
                _fin_pairs.add(pair)
                ids = tuple(pair)
                a, b = (ids[0], ids[1]) if len(ids) > 1 else (ids[0], ids[0])
                on_op_held_u(bus, a, b,
                             lambda session=None, **kw:
                             self._start_finished(session))

        # ── Phase 4A: Complex potions (multi-input) ──────────────
        _complex_pairs = set()
        for cp in COMPLEX_POTIONS:
            for a, b in cp.trigger_pairs:
                pair = frozenset((a, b))
                if pair not in _complex_pairs and pair not in _fin_pairs:
                    _complex_pairs.add(pair)
                    on_op_held_u(bus, a, b,
                                 lambda session=None, _cp=cp, **kw:
                                 self._start_complex(session, _cp))

        # ── Phase 4B: Herb tar ─────────────────────────────────
        for tar in HERB_TARS:
            on_op_held_u(bus, tar.herb, SWAMP_TAR_ID,
                         lambda session=None, _t=tar, **kw:
                         self._start_tar(session, _t))

        # ── Phase 6B: Barbarian mixes ─────────────────────────
        _barb_pairs = set()
        for bm in BARBARIAN_MIXES:
            pair = frozenset((bm.potion, bm.ingredient))
            if pair not in _barb_pairs:
                _barb_pairs.add(pair)
                on_op_held_u(bus, bm.potion, bm.ingredient,
                             lambda session=None, _bm=bm, **kw:
                             self._start_barb_mix(session, _bm))

        # ── production tick ────────────────────────────────────
        bus.subscribe_unbound("player_tick", self._production_tick)

        logger.info(f"HerblorePlugin: {len(CLEANING_HERBS)} herbs, "
                    f"{len(GRINDING_RECIPES)} grind recipes, "
                    f"{len(UNF_POTIONS)} unf potions, "
                    f"{len(FINISHED_POTIONS)} finished potions, "
                    f"{len(COMPLEX_POTIONS)} complex, "
                    f"{len(HERB_TARS)} tars, "
                    f"{len(BARBARIAN_MIXES)} barb mixes")

    # ── herb cleaning ───────────────────────────────────────────

    def _start_clean(self, session, herb):
        """Click on a grimy herb. Level gate, then immediate clean.
        Sets up a repeating task for remaining herbs."""
        if session.stats[self.STAT][0] < herb.level:
            mes(session,
                f"You need a Herblore level of {herb.level} "
                f"to clean this herb.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, herb.grimy):
            return
        # Cancel any running herblore task and start a new one.
        # The first clean fires immediately (no anim, no delay).
        self._set_task(session, _Task(
            step=lambda s, _h=herb: self._clean_step(s, _h),
            anim=0,         # no anim for cleaning
            cycle=CYCLE_CLEAN,
            guard=lambda s, _h=herb: inv_has(_get_inv(s), _h.grimy),
        ))
        # Fire the first clean NOW (OpenRune: weakQueue delay=1,
        # but the click-to-first-action is effectively instant
        # because cleaning has no animation lead-in).
        self._do_first(session)

    def _clean_step(self, session, herb):
        """One herb: remove grimy, add clean, award xp.
        Return False to stop the run."""
        inv = _get_inv(session)
        if not inv_has(inv, herb.grimy):
            return False
        if session.stats[self.STAT][0] < herb.level:
            mes(session,
                f"You need a Herblore level of {herb.level} "
                f"to clean this herb.")
            return False
        inv_remove(inv, herb.grimy, 1)
        inv_add(inv, self.server, herb.clean, 1)
        stat_advance(session, self.STAT, herb.xp)
        inv_send(session, inv)
        # No message on live for cleaning (OpenRune, Zenyte, wiki
        # all agree). FLAG: verify on live-capture.
        return True

    # ── pestle grinding ─────────────────────────────────────────

    def _start_grind(self, session, recipe, use_knife):
        """Use item on pestle (or knife). Level gate, then start
        the grinding task."""
        if recipe.level > 0 and session.stats[self.STAT][0] < recipe.level:
            mes(session,
                f"You need a Herblore level of {recipe.level} "
                f"to do that.")
            return
        inv = _get_inv(session)
        tool = KNIFE_ID if use_knife else PESTLE_ID
        if not inv_has(inv, recipe.item) or not inv_has(inv, tool):
            mes(session, "Nothing interesting happens.")
            return
        anim = ANIM_CUT if use_knife else ANIM_GRIND
        sound = SOUND_CUT if use_knife else 0
        self._set_task(session, _Task(
            step=lambda s, _r=recipe, _k=use_knife:
                self._grind_step(s, _r, _k),
            anim=anim,
            sound=sound,
            cycle=CYCLE_GRIND,
            guard=lambda s, _r=recipe: inv_has(
                _get_inv(s), _r.item),
        ))
        self._do_first(session)

    def _grind_step(self, session, recipe, use_knife):
        """One grind: remove input, add product, award xp, message.
        Return False to stop."""
        inv = _get_inv(session)
        tool = KNIFE_ID if use_knife else PESTLE_ID
        if not inv_has(inv, recipe.item) or not inv_has(inv, tool):
            return False
        if recipe.level > 0 and session.stats[self.STAT][0] < recipe.level:
            return False
        # Determine output quantity
        qty = recipe.qty
        if recipe.qty_max > 0:
            qty = self.rng.randint(recipe.qty, recipe.qty_max)
        costs = [(recipe.item, 1)]
        if not inv_exchange(session, self.server, costs, [(recipe.product, qty)]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        if recipe.xp > 0:
            stat_advance(session, self.STAT, recipe.xp)
        # Message
        if use_knife:
            mes(session, "You cut the chocolate bar into tiny pieces.")
        else:
            name = self._item_name(recipe.item)
            mes(session, f"You crush the {name}.")
        return True

    # ── unfinished potions ──────────────────────────────────────

    def _start_unf(self, session, base_id):
        """Herb used on a vial. Find all unf potions the player can
        make with herbs + this base type currently in inventory,
        then open the skillmulti menu (or instant-make if only one
        option and one set of materials)."""
        inv = _get_inv(session)
        # Collect all valid candidates: player has BOTH the herb and
        # the base, and meets the level requirement.
        candidates = []
        for unf in UNF_POTIONS:
            if unf.base != base_id:
                continue
            if not inv_has(inv, unf.herb) or not inv_has(inv, unf.base):
                continue
            if session.stats[self.STAT][0] >= unf.level:
                candidates.append(unf)
        if not candidates:
            # Check if any candidate was blocked by level
            blocked = [u for u in UNF_POTIONS
                       if u.base == base_id
                       and inv_has(inv, u.herb)
                       and inv_has(inv, u.base)
                       and session.stats[self.STAT][0] < u.level]
            if blocked:
                best = min(blocked, key=lambda u: u.level)
                mes(session, f"You need a Herblore level of "
                    f"{best.level} to make this potion.")
            return
        # Single candidate with exactly 1 make possible → instant
        if (len(candidates) == 1
                and min(inv_count(inv, candidates[0].herb),
                        inv_count(inv, candidates[0].base)) == 1):
            self._begin_unf(session, candidates[0], 1)
            return
        # Otherwise open the skillmulti menu
        self._open_unf_menu(session, candidates[:MENU_CAP])

    def _open_unf_menu(self, session, candidates):
        """Open interface 270 with unfinished potion choices.
        Wire is identical to cooking.py's _open_cook_menu."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "herbmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = ("How many would you like to make?"
                 if len(candidates) == 1
                 else "What would you like to make?")
        names = "|".join([title] + [self._item_name(c.unf).title()
                                     for c in candidates])
        objs = [c.unf for c in candidates]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        for i in range(len(candidates)):
            if_set_events(session,
                          refs.SKILLMULTI_ITEMS[i],
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_herb_menu = list(candidates)

    # ── interface-270 chain (fourth lazy claimant) ──────────────

    def _claim_pausebutton(self):
        """Install (or re-install) the chained 270 route. Lazy — runs
        at every menu open — so it wins back the slot even when
        another skill's unconditional startup claim landed after ours.
        Same pattern as cooking.py / cooking_combo.py."""
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270 while chained:
        ours when a herb menu is pending, otherwise forwarded to the
        displaced handler. Reentrancy-guarded (cooking_combo.py's
        module note on two-lazy-claimant recursion)."""
        if getattr(session, "pending_herb_menu", None) is not None:
            self._menu_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _menu_resume(self, session, child, sub):
        """child identifies the product slot, sub = quantity chosen."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub
        from content.skills.herblore.herblore_defs import (
            UnfPotion, FinishedPotion, ComplexPotion, HerbTar)

        pending = getattr(session, "pending_herb_menu", None)
        session.pending_herb_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "herbmenu")
        if pending is None:
            return
        slot = refs.SKILLMULTI_ITEM_INDEX.get(child, -1)
        if not (0 <= slot < len(pending)):
            return
        qty = sub if 1 <= sub <= 28 else 1
        chosen = pending[slot]
        if isinstance(chosen, UnfPotion):
            self._begin_unf(session, chosen, qty)
        elif isinstance(chosen, FinishedPotion):
            self._begin_finished(session, chosen, qty)
        elif isinstance(chosen, ComplexPotion):
            self._begin_complex(session, chosen, qty)
        elif isinstance(chosen, HerbTar):
            self._begin_tar(session, chosen, qty)
        elif isinstance(chosen, tuple) and chosen[0] == "cape_unf":
            _, herb_info, unf = chosen
            self._begin_cape_unf(session, herb_info, unf, qty)
        else:
            logger.warning(f"[{session.username}] herblore menu "
                           f"resume: unknown type {type(chosen)}")

    def _begin_unf(self, session, unf, count):
        """Gate once, then queue the production run."""
        if session.stats[self.STAT][0] < unf.level:
            mes(session, f"You need a Herblore level of "
                f"{unf.level} to make this potion.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, unf.herb) or not inv_has(inv, unf.base):
            mes(session, "You don't have all the ingredients "
                "needed to make this potion.")
            return
        self._set_task(session, _Task(
            step=lambda s, _u=unf: self._unf_step(s, _u),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda s, _u=unf: inv_has(
                _get_inv(s), _u.herb),
        ))
        self._do_first(session)

    def _unf_step(self, session, unf):
        """One unfinished potion: remove herb + base, add unf, xp,
        message. Return False to stop."""
        inv = _get_inv(session)
        if not inv_has(inv, unf.herb) or not inv_has(inv, unf.base):
            return False
        if session.stats[self.STAT][0] < unf.level:
            return False
        inv_remove(inv, unf.herb, 1)
        inv_remove(inv, unf.base, 1)
        inv_add(inv, self.server, unf.unf, 1)
        if unf.xp > 0:
            stat_advance(session, self.STAT, unf.xp)
        herb_name = self._item_name(unf.herb)
        base_name = self._item_name(unf.base)
        mes(session, f"You put the {herb_name} into the {base_name}.")
        inv_send(session, inv)
        return True

    # ── finished potions ────────────────────────────────────────

    def _start_finished(self, session):
        """Two items used together that match a finished potion pair.
        Finds all candidates the player can make, then opens the
        skillmulti menu or instant-makes for single-option."""
        inv = _get_inv(session)
        # Scan ALL finished potions for any the player has both
        # ingredients for. We don't filter by which pair triggered —
        # the menu should show everything makeable (OpenRune does
        # this: findPotionCandidates returns ALL potions where EITHER
        # item appears, then filters by has-materials + level).
        candidates = []
        blocked_level = None
        for fp in FINISHED_POTIONS:
            if not inv_has(inv, fp.unf) or not inv_has(inv, fp.secondary):
                continue
            if session.stats[self.STAT][0] >= fp.level:
                candidates.append(fp)
            elif blocked_level is None or fp.level < blocked_level:
                blocked_level = fp.level
        if not candidates:
            if blocked_level is not None:
                mes(session, f"You need a Herblore level of "
                    f"{blocked_level} to make this potion.")
            return
        # Single candidate with exactly 1 make possible → instant
        if (len(candidates) == 1
                and min(inv_count(inv, candidates[0].unf),
                        inv_count(inv, candidates[0].secondary)) == 1):
            self._begin_finished(session, candidates[0], 1)
            return
        self._open_finished_menu(session, candidates[:MENU_CAP])

    def _open_finished_menu(self, session, candidates):
        """Open interface 270 for finished potion selection."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "herbmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = ("How many would you like to make?"
                 if len(candidates) == 1
                 else "What would you like to make?")
        names = "|".join([title] + [self._item_name(c.product).title()
                                     for c in candidates])
        objs = [c.product for c in candidates]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        for i in range(len(candidates)):
            if_set_events(session,
                          refs.SKILLMULTI_ITEMS[i],
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_herb_menu = list(candidates)

    def _begin_finished(self, session, fp, count):
        """Gate once, then queue the finished potion run."""
        if session.stats[self.STAT][0] < fp.level:
            mes(session, f"You need a Herblore level of "
                f"{fp.level} to make this potion.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, fp.unf) or not inv_has(inv, fp.secondary):
            mes(session, "You don't have all the ingredients "
                "needed to make this potion.")
            return
        self._set_task(session, _Task(
            step=lambda s, _fp=fp: self._finished_step(s, _fp),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda s, _fp=fp: inv_has(
                _get_inv(s), _fp.unf),
        ))
        self._do_first(session)

    def _finished_step(self, session, fp):
        """One finished potion: remove unf + secondary, add product,
        xp, message. Return False to stop."""
        inv = _get_inv(session)
        if not inv_has(inv, fp.unf) or not inv_has(inv, fp.secondary):
            return False
        if session.stats[self.STAT][0] < fp.level:
            return False
        inv_remove(inv, fp.unf, 1)
        inv_remove(inv, fp.secondary, 1)
        # Amulet of chemistry: 5% chance to produce 4-dose instead
        product = fp.product
        chem_proc = False
        if fp.four_dose > 0:
            amulet = session.worn[WEARPOS_FRONT]
            if (amulet is not None
                    and amulet[0] in self._AMULET_IDS):
                charges = session.varps.get_varbit(self._CHEM_VARBIT)
                if charges > 0 and self.rng.randint(1, self._CHEM_CHANCE) == 1:
                    product = fp.four_dose
                    chem_proc = True
                    charges -= 1
                    session.varps.set_varbit(self._CHEM_VARBIT, charges)
                    _flush_varps(session)
                    if charges <= 0:
                        # Amulet crumbles
                        session.worn[WEARPOS_FRONT] = None
                        inv_send(session, session.worn)
                        mes(session, "Your amulet of chemistry "
                            "crumbles away.")
        inv_add(inv, self.server, product, 1)
        if fp.xp > 0:
            stat_advance(session, self.STAT, fp.xp)
        # Message: "You mix the <secondary> into your potion."
        sec_name = self._item_name(fp.secondary)
        mes(session, f"You mix the {sec_name} into your potion.")
        if chem_proc and not (fp.four_dose > 0
                and session.worn[WEARPOS_FRONT] is None):
            mes(session, "Your amulet of chemistry helps you "
                "create a 4-dose potion.")
        inv_send(session, inv)
        return True

    # ── complex potions (multi-input) ───────────────────────────

    def _start_complex(self, session, cp):
        """Multi-input potion. Check all inputs are present, then
        instant start (no menu — complex potions are always a single
        product)."""
        if session.stats[self.STAT][0] < cp.level:
            mes(session, f"You need a Herblore level of "
                f"{cp.level} to make this potion.")
            return
        inv = _get_inv(session)
        for obj_id, qty in cp.inputs:
            if inv_count(inv, obj_id) < qty:
                mes(session, "You don't have all the ingredients "
                    "needed to make this potion.")
                return
        # Calculate max makes
        max_makes = min(inv_count(inv, obj_id) // qty
                        for obj_id, qty in cp.inputs)
        if max_makes <= 0:
            return
        if max_makes == 1:
            self._begin_complex(session, cp, 1)
            return
        # Open menu for quantity selection
        self._open_complex_menu(session, cp, max_makes)

    def _open_complex_menu(self, session, cp, max_makes):
        """Open interface 270 for complex potion quantity selection."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "herbmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        name = self._item_name(cp.product).title()
        names = "|".join(["How many would you like to make?", name])
        objs = [cp.product] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        if_set_events(session,
                      refs.SKILLMULTI_ITEMS[0],
                      start=0, end=28, mask=EV_PAUSEBUTTON)

        # Store as a single-element list so _menu_resume can
        # dispatch it — ComplexPotion is handled there too.
        session.pending_herb_menu = [cp]

    def _begin_complex(self, session, cp, count):
        """Gate once, then queue the complex potion run."""
        if session.stats[self.STAT][0] < cp.level:
            mes(session, f"You need a Herblore level of "
                f"{cp.level} to make this potion.")
            return
        inv = _get_inv(session)
        for obj_id, qty in cp.inputs:
            if inv_count(inv, obj_id) < qty:
                mes(session, "You don't have all the ingredients "
                    "needed to make this potion.")
                return
        self._set_task(session, _Task(
            step=lambda s, _cp=cp: self._complex_step(s, _cp),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda s, _cp=cp: all(
                inv_count(_get_inv(s), o) >= q
                for o, q in _cp.inputs),
        ))
        self._do_first(session)

    def _complex_step(self, session, cp):
        """One complex potion make: remove all inputs, add product,
        xp, message. Return False to stop."""
        inv = _get_inv(session)
        for obj_id, qty in cp.inputs:
            if inv_count(inv, obj_id) < qty:
                return False
        if session.stats[self.STAT][0] < cp.level:
            return False
        for obj_id, qty in cp.inputs:
            inv_remove(inv, obj_id, qty)
        inv_add(inv, self.server, cp.product, 1)
        if cp.xp > 0:
            stat_advance(session, self.STAT, cp.xp)
        # Message uses the first input name (unf or primary)
        first_name = self._item_name(cp.inputs[0][0])
        mes(session, f"You mix the {first_name} into your potion.")
        inv_send(session, inv)
        return True

    # ── herb tar ────────────────────────────────────────────────

    def _start_tar(self, session, tar):
        """Herb on swamp tar (with pestle in inventory).
        Produces 15 tar per make, consuming 1 herb + 15 swamp tar."""
        if session.stats[self.STAT][0] < tar.level:
            mes(session, f"You need a Herblore level of "
                f"{tar.level} to make this.")
            return
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            mes(session, "You don't have all the ingredients "
                "needed to make this.")
            return
        # Max makes
        max_makes = min(
            inv_count(inv, tar.herb),
            inv_count(inv, SWAMP_TAR_ID) // TAR_QTY,
        )
        if max_makes <= 0:
            return
        if max_makes == 1:
            self._begin_tar(session, tar, 1)
            return
        self._open_tar_menu(session, tar, max_makes)

    def _open_tar_menu(self, session, tar, max_makes):
        """Open interface 270 for tar quantity selection."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "herbmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        name = self._item_name(tar.product).title()
        names = "|".join(["How many would you like to make?", name])
        objs = [tar.product] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)

        if_set_events(session,
                      refs.SKILLMULTI_ITEMS[0],
                      start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_herb_menu = [tar]

    def _begin_tar(self, session, tar, count):
        """Gate once, then queue the tar run."""
        if session.stats[self.STAT][0] < tar.level:
            mes(session, f"You need a Herblore level of "
                f"{tar.level} to make this.")
            return
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            mes(session, "You don't have all the ingredients "
                "needed to make this.")
            return
        self._set_task(session, _Task(
            step=lambda s, _t=tar: self._tar_step(s, _t),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda s, _t=tar: inv_has(
                _get_inv(s), _t.herb),
        ))
        self._do_first(session)

    def _tar_step(self, session, tar):
        """One tar make: remove 1 herb + 15 swamp tar, add 15 tar
        product, xp, message. Pestle required but not consumed."""
        inv = _get_inv(session)
        if (not inv_has(inv, tar.herb)
                or inv_count(inv, SWAMP_TAR_ID) < TAR_QTY
                or not inv_has(inv, PESTLE_ID)):
            return False
        if session.stats[self.STAT][0] < tar.level:
            return False
        costs = [(tar.herb, 1), (SWAMP_TAR_ID, TAR_QTY)]
        if not inv_exchange(session, self.server, costs, [(tar.product, TAR_QTY)]):
            mes(session, "You need some more free inventory space to do this.")
            return False
        if tar.xp > 0:
            stat_advance(session, self.STAT, tar.xp)
        name = self._item_name(tar.product)
        mes(session, f"You mix the {name}.")
        return True

    # ── barbarian mixes ─────────────────────────────────────────

    def _start_barb_mix(self, session, bm):
        """2-dose potion + roe/caviar → barbarian mix. Instant make,
        no menu (Zenyte pattern: one product per pair, 2-tick delay).
        OpenRune uses a skillmulti menu — but the wiki doesn't show
        one. Using Zenyte's instant approach."""
        if session.stats[self.STAT][0] < bm.level:
            mes(session, f"You need a Herblore level of at least "
                f"{bm.level} to combine the potion with the fish eggs.")
            return
        inv = _get_inv(session)
        if not inv_has(inv, bm.potion) or not inv_has(inv, bm.ingredient):
            return
        # Instant make — no production loop
        inv_remove(inv, bm.potion, 1)
        inv_remove(inv, bm.ingredient, 1)
        inv_add(inv, self.server, bm.product, 1)
        if bm.xp > 0:
            stat_advance(session, self.STAT, bm.xp)
        _play_player_anim(session, session.combat, ANIM_MIX, prio=0)
        mes(session, "You combine your potion with the fish eggs.")
        inv_send(session, inv)

    # ── herblore cape perk ──────────────────────────────────────

    def _cape_unf(self, session, grimy_id, clean_id):
        """Grimy herb on vial of water while wearing herblore cape.
        Auto-clean then make unfinished potion in one step."""
        worn = getattr(session, "worn", None) or []
        has_cape = any(w is not None and w[0] in self._CAPE_IDS
                       for w in worn)
        if not has_cape:
            mes(session, "You need to clean this herb first.")
            return
        herb_info = CLEAN_BY_GRIMY.get(grimy_id)
        if herb_info is None:
            return
        if session.stats[self.STAT][0] < herb_info.level:
            mes(session, f"You need a Herblore level of "
                f"{herb_info.level} to clean this herb.")
            return
        # Find the unf recipe for this clean herb + vial of water
        unf_list = UNF_BY_HERB.get(clean_id)
        if not unf_list:
            return
        # Filter to vial-of-water recipes only (cape perk is
        # standard herbs, not coconut milk or blood vial)
        vial_recipes = [u for u in unf_list
                        if u.base == VIAL_WATER_ID]
        if not vial_recipes:
            return
        unf = vial_recipes[0]
        inv = _get_inv(session)
        if not inv_has(inv, grimy_id) or not inv_has(inv, VIAL_WATER_ID):
            return
        # Single candidate — start make run directly
        max_makes = min(inv_count(inv, grimy_id),
                        inv_count(inv, VIAL_WATER_ID))
        if max_makes <= 1:
            self._begin_cape_unf(session, herb_info, unf, 1)
            return
        self._open_cape_unf_menu(session, herb_info, unf, max_makes)

    def _open_cape_unf_menu(self, session, herb_info, unf, max_makes):
        """Quantity menu for cape perk auto-clean-and-make."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()
        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)
        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "herbmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)
        name = self._item_name(unf.unf).title()
        names = "|".join(["How many would you like to make?", name])
        objs = [unf.unf] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        if_set_events(session,
                      refs.SKILLMULTI_ITEMS[0],
                      start=0, end=28, mask=EV_PAUSEBUTTON)
        # Wrap in a tuple so _menu_resume can dispatch it
        session.pending_herb_menu = [("cape_unf", herb_info, unf)]

    def _begin_cape_unf(self, session, herb_info, unf, count):
        """Start a cape-perk auto-clean-and-make run."""
        self._set_task(session, _Task(
            step=lambda s, _h=herb_info, _u=unf:
                self._cape_unf_step(s, _h, _u),
            anim=ANIM_MIX,
            cycle=CYCLE_MIX,
            count=count,
            guard=lambda s, _h=herb_info: inv_has(
                _get_inv(s), _h.grimy),
        ))
        self._do_first(session)

    def _cape_unf_step(self, session, herb_info, unf):
        """One cape-perk step: clean grimy, add to vial, award
        cleaning xp + unfinished potion xp (if any)."""
        inv = _get_inv(session)
        if (not inv_has(inv, herb_info.grimy)
                or not inv_has(inv, VIAL_WATER_ID)):
            return False
        if session.stats[self.STAT][0] < herb_info.level:
            return False
        # Verify cape is still worn
        worn = getattr(session, "worn", None) or []
        if not any(w is not None and w[0] in self._CAPE_IDS
                   for w in worn):
            mes(session, "You need to clean this herb first.")
            return False
        inv_remove(inv, herb_info.grimy, 1)
        inv_remove(inv, VIAL_WATER_ID, 1)
        inv_add(inv, self.server, unf.unf, 1)
        stat_advance(session, self.STAT, herb_info.xp)
        if unf.xp > 0:
            stat_advance(session, self.STAT, unf.xp)
        herb_name = self._item_name(herb_info.clean)
        mes(session, f"You put the {herb_name} into the vial of water.")
        inv_send(session, inv)
        return True

    # ── production loop ─────────────────────────────────────────
    # Same shape as cooking.py's _production_tick: anchor-tile
    # check, t counter, step() call, re-arm or clear.

    def _set_task(self, session, task):
        """Begin (or replace) this session's herblore task.
        Uses the centralized production_task mutual-exclusion API."""
        task.anchor = (session.cur_x, session.cur_z)
        production_task.cancel_others(session, keep="herblore_task")
        session.herblore_task = task

    def _do_first(self, session):
        """Execute the first step immediately. Called right after
        _set_task for instant-first actions (cleaning, grinding,
        unfinished potions)."""
        task = getattr(session, "herblore_task", None)
        if task is None:
            return
        # Play anim for first action (if any)
        if task.anim:
            _play_player_anim(session, session.combat, task.anim,
                              prio=0)
        if task.sound:
            _synth_sound(session, task.sound)
        ok = False
        try:
            ok = task.step(session)
        except Exception:
            logger.exception(
                f"[{session.username}] herblore step failed")
        if ok:
            task.first_done = True
            task.done += 1
            # count=0 means unlimited; count>0 is a finite run
            if task.count > 0 and task.done >= task.count:
                session.herblore_task = None
            else:
                task.t = 0  # start counting toward next cycle
        else:
            session.herblore_task = None

    def _production_tick(self, session=None, tick=None, **_):
        task = getattr(session, "herblore_task", None)
        if task is None:
            return
        if not task.first_done:
            # First action hasn't fired yet (shouldn't happen with
            # _do_first, but guard anyway)
            session.herblore_task = None
            return
        # Anchor check: movement cancels
        if (session.cur_x, session.cur_z) != task.anchor:
            session.herblore_task = None
            return
        task.t += 1
        if task.t >= task.cycle:
            if task.guard is not None and not task.guard(session):
                session.herblore_task = None
                return
            # Play anim at cycle start (if any)
            if task.anim:
                _play_player_anim(session, session.combat, task.anim,
                                  prio=0)
            if task.sound:
                _synth_sound(session, task.sound)
            ok = False
            try:
                ok = task.step(session)
            except Exception:
                logger.exception(
                    f"[{session.username}] herblore step failed")
            if ok:
                task.done += 1
                if task.count > 0 and task.done >= task.count:
                    session.herblore_task = None
                else:
                    task.t = 0      # re-arm for next cycle
            else:
                session.herblore_task = None

    # ── helpers ─────────────────────────────────────────────────

    def _item_name(self, obj_id):
        """Get the obj name from entity_defs, lowercased for messages."""
        defn = self.server.entity_defs.objs.get(obj_id)
        if defn and defn.name:
            return defn.name.lower()
        return "item"
