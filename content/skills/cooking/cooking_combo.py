__all__ = ["CookingComboPlugin"]

import logging
from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_combo_defs import COMBOS
from engine.events.event_bus import PluginScript
from api.inv_plugin.inventory_api import inv_exchange
from engine.game.inv import _get_inv, inv_count, inv_has

logger = logging.getLogger("rsprox.skills")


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

        # Resolve sym names -> ids ONCE, here, loudly — a missing sym
        # is a startup error naming it (resolve_sym raises KeyError),
        # never a silent wrong item at click time.
        self._groups = {}           # {frozenset pair: [_Combo, ...]}
        for combo in COMBOS:
            recipe = self._resolve_combo(server, combo)
            for pair in self._trigger_pairs(recipe):
                self._groups.setdefault(pair, []).append(recipe)
        for pair, group in self._groups.items():
            first, second = tuple(pair) if len(pair) == 2 else (next(iter(pair)),) * 2
            on_op_held_u(bus, first, second,
                         lambda session, recipes=group, **_: self._on_pair(session, recipes))
        production_task.bind(bus, "cooking_combo_task")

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
    def _trigger_pairs(recipe):
        """Unordered (primary, X) pairs for one resolved combo:
        every primary alternative crossed with every other-input
        alternative and every tool. One held_u registration per
        unordered pair — the dispatcher tries both orientations."""
        pairs = set()
        primary = [in_id for in_id, _ in recipe.inputs[0]]
        others = [in_id for group in recipe.inputs[1:]
                  for in_id, _ in group]
        others += [tool_id for tool_id, _ in recipe.tool_ids]
        for p in primary:
            for o in others:
                pairs.add(frozenset((p, o)))
        return pairs

    # ── the trigger ─────────────────────────────────────────────

    def _on_pair(self, session, group):
        """A registered obj pair was used together. Menu or instant
        make, cooking.py's dispatch shape."""
        if len(group) == 1 and self._max_makes(session, group[0]) <= 1:
            self._begin_combination(session, group[0], 1)
            return
        self._open_make_menu(session, group)

    def _max_makes(self, session, recipe):
        """How many makes the inventory supports (alternatives in an
        input group pool together)."""
        inv = _get_inv(session)
        return min(sum(inv_count(inv, in_id) for in_id, _ in group)
                   for group in recipe.inputs)

    def _open_make_menu(self, session, entries):
        title = "How many would you like to make?" if len(entries) == 1 else "What would you like to make?"
        skill_menu(
            session,
            title=title,
            mode=entries[0].combo.mode,
            options=[
                SkillOption(item_id=item.product_id, label=item.name, recipe=item)
                for item in entries
            ],
            on_select=self._begin_combination,
        )

    # ── the make loop ───────────────────────────────────────────

    def _begin_combination(self, session, recipe, count):
        """Gate once, then queue the run. The per-make step re-gates,
        so mid-run drops/level changes are caught too."""
        if not self._gate(session, recipe):
            return
        # The step's missing-input stop is silent (natural end of a
        # run); the START of a run messages it — using tomato on a
        # knife with no bowl must say why nothing happened.
        if self._max_makes(session, recipe) < 1:
            mes(session, self.INGREDIENTS_MSG.format(
                name=recipe.name.lower()))
            return
        production_task.start(session, "cooking_combo_task",
            count=count, step=lambda player: self._make_step(player, recipe),
            anim=recipe.combo.anim, cycle=recipe.combo.delay,
            guard=lambda player: all(
                any(inv_has(_get_inv(player), obj) for obj, _ in group)
                for group in recipe.inputs))

    def _make_step(self, session, recipe):
        if not self._gate(session, recipe):
            return False
        inv = _get_inv(session)
        costs, outputs = [], []
        for group in recipe.inputs:
            for item, returned in group:
                if inv_has(inv, item):
                    costs.append((item, 1))
                    if returned is not None:
                        outputs.append((returned, 1))
                    break
            else:
                return False
        outputs.append((recipe.product_id, recipe.combo.qty_out))
        if not inv_exchange(session, self.server, costs, outputs):
            mes(session, self.FULL_MSG)
            return False
        stat_advance(session, self.STAT, recipe.combo.xp)
        mes(session, recipe.combo.msg)
        return True

    # ── gates ───────────────────────────────────────────────────

    def _gate(self, session, recipe):
        """Level + tools, with the reason mes'd. True = go."""
        if session.stats[self.STAT][0] < recipe.combo.level:
            mes(session, self.LEVEL_MSG.format(
                level=recipe.combo.level, name=recipe.name.lower()))
            return False
        inv = _get_inv(session)
        for tool_id, tool_name in recipe.tool_ids:
            if not inv_has(inv, tool_id):
                mes(session, self.TOOL_MSG.format(
                    tool=tool_name.lower()))
                return False
        return True
