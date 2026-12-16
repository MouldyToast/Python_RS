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

from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from content.skills.skilling_menu import MENU_CAP, SkillMultiConfig, SkillMultiEntry, open_skill_multi
from api.player_output.output import _play_player_anim
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u, resolve_sym
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_combo_defs import COMBOS
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox make menu — interface 270 `skillmulti` wire constants.
# cooking.py's block verbatim (see its note on the rev-239
# component.sym authority); only the mode varies per combo group
# (enum_1809: 22 "Make", 12 "Cut").
# ════════════════════════════════════════════════════════════════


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

    def __init__(self, protected_access: ProtectedAccessLauncher):
        self.protected_access = protected_access

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server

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
        title = "How many would you like to make?" if len(entries) == 1 else "What would you like to make?"
        options = tuple(SkillMultiEntry(e.product_id, e.name, e, self._max_makes(session, e))
                        for e in entries)
        config = SkillMultiConfig(entries[0].combo.mode, title, options)
        open_skill_multi(self.protected_access, session, config,
                         lambda choice: self._begin(session, choice.entry.value, choice.amount))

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
