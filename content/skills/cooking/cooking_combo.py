__all__ = ["CookingComboPlugin"]

import logging
from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.skills.recipe_definitions import item_name, units_available
from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u
from api.skills import production_task
from api.skills.skilling_products import award_skilling_product
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_combo_defs import COMBOS, CookCombo
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_has

logger = logging.getLogger("rsprox.skills")


@dataclass(frozen=True)
class _Combo:
    """Resolved combination with ingredients in recipe preference order."""
    combo: CookCombo
    product_id: int
    inputs: tuple       # ((( in_id, ret_id_or_None ), ...), ...)
    tool_ids: tuple     # ((tool_id, tool_name), ...)
    name: str           # product obj name, e.g. "Pastry dough"

    def makes_available(self, inv):
        """Each make consumes one item from each group, regardless of yield."""
        if all(len(group) == 1 for group in self.inputs):
            return units_available(inv, ((group[0][0], 1) for group in self.inputs))
        return min(sum(inv_count(inv, item) for item, _ in group) for group in self.inputs)

    def batch(self, inv):
        """Choose each ingredient and its empty container together at payment."""
        costs, outputs = [], []
        for group in self.inputs:
            choice = next((pair for pair in group if inv_has(inv, pair[0])), None)
            if choice is None:
                return None
            item, returned = choice
            costs.append((item, 1))
            if returned is not None:
                outputs.append((returned, 1))
        outputs.append((self.product_id, self.combo.qty_out))
        return costs, outputs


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
        tool_ids = (resolve_sym("obj", sym) for sym in combo.tools)
        tools = tuple((item, item_name(server, item)) for item in tool_ids)
        product_id = resolve_sym("obj", combo.product)
        return _Combo(combo=combo, product_id=product_id,
                      inputs=inputs, tool_ids=tools,
                      name=item_name(server, product_id))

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

    def _on_pair(self, session, group):
        inv = _get_inv(session)
        options = [
            SkillOption(item_id=recipe.product_id, label=recipe.name, recipe=recipe,
                        max_quantity=recipe.makes_available(inv))
            for recipe in group
        ]
        if len(options) == 1 and options[0].max_quantity <= 1:
            # Also dispatch a missing ingredient so the player gets the refusal.
            self._begin_combination(session, group[0], 1)
            return
        title = "How many would you like to make?" if len(options) == 1 else "What would you like to make?"
        skill_menu(session, title=title, mode=group[0].combo.mode, options=options,
                   on_select=self._begin_combination)

    def _begin_combination(self, session, recipe, count):
        if not self._gate(session, recipe):
            return
        available = recipe.makes_available(_get_inv(session))
        if not count or not available:
            mes(session, self.INGREDIENTS_MSG.format(name=recipe.name.lower()))
            return
        production_task.start(
            session, "cooking_combo_task", count=count, available=available,
            step=lambda player: self._make_step(player, recipe),
            anim=recipe.combo.anim, cycle=recipe.combo.delay,
            guard=lambda player: recipe.makes_available(_get_inv(player)) > 0,
        )

    def _make_step(self, session, recipe):
        if not self._gate(session, recipe):
            return False
        batch = recipe.batch(_get_inv(session))
        if batch is None:
            return False
        costs, outputs = batch
        if not award_skilling_product(session, self.server, self.STAT, recipe.combo.xp,
                                      costs, outputs, full_message=self.FULL_MSG):
            return False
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
