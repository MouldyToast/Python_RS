"""
content/skills/cooking/cooking_combo.py — item-on-item Cooking
assembly (roadmap Phase 2), fully standalone.

Auto-discovered by load_plugins("content", ...) like the rest of the
cooking pair. Two files (this + cooking_combo_defs.py); the chatbox
make-menu wire and the timed production loop are cooking.py's,
section-for-section — if the shared skillmulti pieces are ever lifted
into api/skills/, all three standalones' marked sections lift
together.

  USE ITEM ON ITEM — held_u, the applied IF_BUTTONT dispatcher
      contract (player_input_process._handle_held_u). One keyed
      subscription per unique unordered obj pair, derived from each
      combo's inputs: (primary, other-input alternative) and
      (primary, tool) — so chopping fires from tomato-on-bowl AND
      tomato-on-knife, the way the Zenyte reference registers both.
      The dispatcher tries both use orientations, so ONE registered
      ordering per pair suffices (essence_pouch precedent).

Pairs shared by several combos (the four doughs on flour+water,
slice-vs-chunks on fruit+knife) open the interface-270 skillmulti
menu listing every product; levels gate at selection (Zenyte
hasRequirements), not at menu build. A single-combo pair with one
possible make skips the menu (cooking.py's cookInstant shape);
otherwise the single-entry quantity menu opens. The reply starts a
_Task on "player_tick" — cooking.py's production loop with a
per-combo cycle (Zenyte CookingCombo delay: 3 default, 2 pizza,
1 slicing).

INTERFACE-270 SHARING — THREE claimants now (Smithing at startup,
CookingPlugin lazily, this plugin lazily). The lazy-claim-and-chain
protocol is cooking.py's, with one addition: a reentrancy guard on
the forward. Two lazy claimants alternating menu opens can end up
holding each other as their displaced handler (A.prior = B,
B.prior = A) — a stale resume with neither pending would then forward
forever. The guard (self._forwarding) makes the second visit in one
resume a no-op, so the worst case degrades to the already-documented
stale-menu residual instead of a recursion crash. cooking.py grows
the same guard in this phase's patch.

CONSUMPTION MODEL (defs module doc has the full story): one
alternative per input group per make, first-present wins; a non-None
return hands back the empty container; tools are checked, never
consumed. The space pre-check counts adds (product qty_out + returns)
against frees (consumed inputs) before touching the inventory, so a
full pack fails clean with the message, never half-applied.

Server-side trust: held_u's obj ids are slot-verified by the
dispatcher before we fire; every production step re-checks level,
tools and inputs before consuming; the pausebutton sub is clamped
1..28. Spoofed values can at most open the flow and stall.

Reference: roadmap tables (transcribing Zenyte's CookingCombination
enum) + OpenRune DoughMakingEvents/PieAssemblyEvents/
PizzaAssemblyEvents/StewEvents for flow; rev-239 osrs-dumps for every
id (see cooking_combo_defs); cooking.py for every structural
convention here.
"""

__all__ = ["CookingComboPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held_u, resolve_sym
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_combo_defs import COMBOS
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox make menu — interface 270 `skillmulti` wire constants.
# cooking.py's block verbatim (see its note on the rev-239
# component.sym authority); only the mode varies per combo group
# (enum_1809: 22 "Make", 12 "Cut").
# ════════════════════════════════════════════════════════════════
SKILLMULTI_IFACE = refs.interfaces.skillmulti          # symbols/interface.sym
_ITEM_CHILD_BASE = refs.components.skillmulti_a.child           # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MENU_CAP = 18                   # item slots a..r


@dataclass
class _Task:
    """One queued make-X run. step(session) -> bool does ONE make.
    The loop owns anim/cadence only (cooking.py's shape; the cycle
    is per-combo here)."""
    count: int
    step: object                 # callable(session) -> bool
    anim: int = None             # per-make anim (watermelon only)
    anchor: tuple = None         # (x, z) at start — movement cancels
    cycle: int = 3
    t: int = 0
    done: int = 0
    guard: object = None         # callable(session)->bool; checked before anim


@dataclass(frozen=True)
class _Combo:
    """A CookCombo with every sym turned into an id. Built once at
    registration; the click path only ever reads this."""
    combo: object
    product_id: int
    inputs: tuple       # ((( in_id, ret_id_or_None ), ...), ...)
    tool_ids: tuple     # ((tool_id, tool_name), ...)
    name: str           # product obj name, e.g. "Pastry dough"


class CookingComboPlugin(PluginScript):
    STAT = STAT_COOKING

    LEVEL_MSG = "You need a Cooking level of {level} to make {name}."
    TOOL_MSG = "You need a {tool} to do that."
    INGREDIENTS_MSG = ("You don't have everything you need to "
                       "make {name}.")
    FULL_MSG = "You don't have enough inventory space."

    # ── registration ────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
        # ONE stable bound-method object for the 270 chain
        # (cooking.py's identity-check convention).
        self._route_fn = self._menu_route
        self._prior_270 = None      # displaced 270 handler
        self._forwarding = False    # reentrancy guard (module doc)

        # Resolve sym names -> ids ONCE, here, loudly — a missing sym
        # is a startup error naming it (resolve_sym raises KeyError),
        # never a silent wrong item at click time.
        self._groups = {}           # {frozenset pair: [_Combo, ...]}
        for combo in COMBOS:
            rt = self._resolve_combo(server, combo)
            for pair in self._trigger_pairs(rt):
                self._groups.setdefault(pair, []).append(rt)
        for pair, group in self._groups.items():
            a, b = tuple(pair) if len(pair) == 2 else (next(iter(pair)),) * 2
            on_op_held_u(bus, a, b,
                         lambda session=None, first_obj=None,
                                first_slot=None, second_obj=None,
                                second_slot=None, _g=group, **kw:
                         self._on_pair(session, _g))
        bus.subscribe_unbound("player_tick", self._production_tick)

        from api.skills.production_task import register
        register("cooking_combo_task")

        logger.info(f"CookingComboPlugin: {len(COMBOS)} combos, "
                    f"{len(self._groups)} trigger pair(s)")

    def _resolve_combo(self, server, combo):
        inputs = tuple(
            tuple((resolve_sym("obj", sym),
                   resolve_sym("obj", ret) if ret else None)
                  for sym, ret in group)
            for group in combo.inputs)
        tools = tuple(
            (resolve_sym("obj", sym), self._obj_name(server, sym))
            for sym in combo.tools)
        product_id = resolve_sym("obj", combo.product)
        return _Combo(combo=combo, product_id=product_id,
                      inputs=inputs, tool_ids=tools,
                      name=self._obj_name(server, combo.product))

    def _obj_name(self, server, sym):
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"CookingComboPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        return defn.name

    @staticmethod
    def _trigger_pairs(rt):
        """Unordered (primary, X) pairs for one resolved combo:
        every primary alternative crossed with every other-input
        alternative and every tool. One held_u registration per
        unordered pair — the dispatcher tries both orientations."""
        pairs = set()
        primary = [in_id for in_id, _ in rt.inputs[0]]
        others = [in_id for group in rt.inputs[1:]
                  for in_id, _ in group]
        others += [tool_id for tool_id, _ in rt.tool_ids]
        for p in primary:
            for o in others:
                pairs.add(frozenset((p, o)))
        return pairs

    # ── the trigger ─────────────────────────────────────────────

    def _on_pair(self, session, group):
        """A registered obj pair was used together. Menu or instant
        make, cooking.py's dispatch shape."""
        session.pending_combo_menu = None       # fresh flow
        if len(group) == 1 and self._max_makes(session, group[0]) <= 1:
            self._begin(session, group[0], 1)
            return
        self._open_make_menu(session, group[:MENU_CAP])

    def _max_makes(self, session, rt):
        """How many makes the inventory supports (alternatives in an
        input group pool together)."""
        inv = _get_inv(session)
        return min(sum(inv_count(inv, in_id) for in_id, _ in grp)
                   for grp in rt.inputs)

    # ── the chatbox make menu (skillmulti wire) ─────────────────

    def _open_make_menu(self, session, entries):
        """Open interface 270 with `entries` (list of _Combo, <= 18).
        cooking.py's _open_cook_menu wire verbatim; the mode comes
        from the group (Make 22 / Cut 12) and the buttons draw the
        PRODUCT."""
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "makemenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = ("How many would you like to make?"
                 if len(entries) == 1
                 else "What would you like to make?")
        names = "|".join([title] + [e.name for e in entries])
        objs = [e.product_id for e in entries]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          entries[0].combo.mode, names, 28, *objs, 28)

        for i in range(len(entries)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_combo_menu = list(entries)

    def _claim_pausebutton(self):
        """cooking.py's lazy chained claim (see its module note); the
        forward is reentrancy-guarded here — module doc."""
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270 while chained:
        ours when a make menu is pending, otherwise forwarded once —
        the _forwarding guard stops a two-lazy-claimant cycle from
        recursing (module doc)."""
        if getattr(session, "pending_combo_menu", None) is not None:
            self._make_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _make_resume(self, session, child, sub):
        """child = 15+slot (which product), sub = quantity chosen
        client-side (0 arrives in no-quantity modes — treated as 1)."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_combo_menu", None)
        session.pending_combo_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "makemenu")
        if pending is None:
            return
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(pending)):
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._begin(session, pending[slot], qty)

    # ── the make loop ───────────────────────────────────────────

    def _begin(self, session, rt, count):
        """Gate once, then queue the run. The per-make step re-gates,
        so mid-run drops/level changes are caught too."""
        if not self._gate(session, rt):
            return
        # The step's missing-input stop is silent (natural end of a
        # run); the START of a run messages it — using tomato on a
        # knife with no bowl must say why nothing happened.
        if self._max_makes(session, rt) < 1:
            mes(session, self.INGREDIENTS_MSG.format(
                name=rt.name.lower()))
            return
        # Production runs are exclusive — a fresh assembly displaces
        from api.skills.production_task import cancel_others
        cancel_others(session, keep="cooking_combo_task")
        task = _Task(count=count,
                     step=lambda s, r=rt: self._make_step(s, r),
                     anim=rt.combo.anim,
                     cycle=rt.combo.delay,
                     guard=lambda s, r=rt: all(
                         any(inv_has(_get_inv(s), in_id)
                             for in_id, _ in grp)
                         for grp in r.inputs))
        task.anchor = (session.cur_x, session.cur_z)
        session.cooking_combo_task = task

    def _production_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "cooking_combo_task")

    def _make_step(self, session, rt):
        """One make: gates, alternative pick, space pre-check,
        consume, returns, product, xp, message. Return False to end
        the run (missing inputs end silently — the natural stop;
        gate failures message themselves)."""
        if not self._gate(session, rt):
            return False
        inv = _get_inv(session)
        # First-present alternative per input group; any group with
        # no alternative left = out of materials, natural stop.
        chosen = []
        for grp in rt.inputs:
            pick = next(((in_id, ret_id) for in_id, ret_id in grp
                         if inv_has(inv, in_id)), None)
            if pick is None:
                return False
            chosen.append(pick)
        # Space: adds (product slots + returned empties) must fit in
        # free slots plus the slots the consumed inputs free up.
        adds = rt.combo.qty_out + sum(1 for _, r in chosen
                                      if r is not None)
        need = adds - len(chosen)
        if need > 0 and inv.free_space() < need:
            mes(session, self.FULL_MSG)
            return False

        for in_id, _ in chosen:
            inv_remove(inv, in_id, 1)
        for _, ret_id in chosen:
            if ret_id is not None:
                inv_add(inv, self.server, ret_id, 1)
        inv_add(inv, self.server, rt.product_id, rt.combo.qty_out)
        stat_advance(session, self.STAT, rt.combo.xp)
        mes(session, rt.combo.msg)
        inv_send(session, inv)
        return True

    # ── gates ───────────────────────────────────────────────────

    def _gate(self, session, rt):
        """Level + tools, with the reason mes'd. True = go."""
        if session.stats[self.STAT][0] < rt.combo.level:
            mes(session, self.LEVEL_MSG.format(
                level=rt.combo.level, name=rt.name.lower()))
            return False
        inv = _get_inv(session)
        for tool_id, tool_name in rt.tool_ids:
            if not inv_has(inv, tool_id):
                mes(session, self.TOOL_MSG.format(
                    tool=tool_name.lower()))
                return False
        return True
