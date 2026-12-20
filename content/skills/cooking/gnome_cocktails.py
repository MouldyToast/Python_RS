__all__ = ["GnomeCocktailPlugin"]

import logging
from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from content.skills.cooking.gnome_cocktail_defs import (ADD_INGREDS,
                                                        COCKTAILS,
                                                        GLASS_SYM,
                                                        SHAKER_SYM)
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_has

logger = logging.getLogger("rsprox.skills")

FAIL_MSG = ("You either don't have all the ingredients, or the "
            "cooking level required (or both) to make this.")
NEED_GLASS_MSG = ("You need an empty cocktail glass to pour the "
                  "cocktail into.")
NEED_GARNISH_MSG = ("You don't have the ingredients needed to "
                    "garnish the cocktail.")
POUR_GARNISH_MSG = ("You pour the cocktail into the glass and add "
                    "the garnish.")
POUR_MSG = "You pour the cocktail into the glass."
INGREDS_MSG = "You add the finishing ingredients to the cocktail."

MODE_MAKE = 22


@dataclass(frozen=True)
class _Cocktail:
    cocktail: object
    button_id: int
    mixed_id: int
    ingredient_ids: tuple   # ((obj_id, qty), ...)
    poured_id: int
    garnish_ids: tuple
    garnish_names: tuple    # for the guidance line


class GnomeCocktailPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, bus, server):
        self.server = server

        # Resolve ONCE, loudly.
        self._shaker_id = resolve_sym("obj", SHAKER_SYM)
        self._glass_id = resolve_sym("obj", GLASS_SYM)
        self._cocktails = []
        for recipe in COCKTAILS:
            drink = _Cocktail(
                cocktail=recipe,
                button_id=resolve_sym("obj", recipe.button),
                mixed_id=resolve_sym("obj", recipe.mixed),
                ingredient_ids=tuple(
                    (resolve_sym("obj", symbol), amount)
                    for symbol, amount in recipe.ingredients),
                poured_id=resolve_sym("obj", recipe.poured),
                garnish_ids=tuple(resolve_sym("obj", symbol)
                                  for symbol in recipe.garnish),
                garnish_names=tuple(self._garnish_name(server, symbol)
                                    for symbol in recipe.garnish))
            self._cocktails.append(drink)
            on_op_held(bus, 1, drink.mixed_id,
                       lambda session=None, drink=drink, **kw:
                       self._pour(session, drink))
        self._ingreds = []
        for step in ADD_INGREDS:
            drink = self._cocktails[step.cocktail]
            source_id = resolve_sym("obj", step.src)
            result_id = resolve_sym("obj", step.dst)
            self._ingreds.append((source_id, result_id, drink))
            on_op_held(bus, 1, source_id,
                       lambda session=None, source_id=source_id, result_id=result_id, drink=drink,
                              **kw:
                       self._add_ingreds(session, source_id, result_id, drink))
        on_op_held(bus, 1, self._shaker_id, self._on_mix_op)
        logger.info(f"GnomeCocktailPlugin: {len(COCKTAILS)} "
                    f"cocktail(s)")

    def _garnish_name(self, server, sym):
        """Zenyte's guidance-line naming: obj name lowered, with the
        cream pot reading as plain 'cream'."""
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"GnomeCocktailPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        name = defn.name.lower()
        return "cream" if "pot" in name else name

    def _on_mix_op(self, session=None, slot=None, obj_id=None, **_):
        skill_menu(
            session,
            title="What would you like to mix?",
            mode=MODE_MAKE,
            options=[
                SkillOption(item_id=drink.button_id, label=drink.cocktail.name, recipe=drink)
                for drink in self._cocktails
            ],
            on_select=lambda player, cocktail, quantity: self._mix(player, cocktail),
        )

    def _mix(self, session, drink):
        recipe = drink.cocktail
        costs = [*drink.ingredient_ids, (self._shaker_id, 1)]
        if session.stats[self.STAT][0] < recipe.level or not inv_exchange(
                session, self.server, costs, [(drink.mixed_id, 1)]):
            mes(session, FAIL_MSG)
            return
        stat_advance(session, self.STAT, recipe.mix_xp)
        heat = ", (heat it)," if not recipe.garnish_at_pour else ""
        names = drink.garnish_names
        if len(names) == 1:
            query = names[0]
        else:
            query = ", ".join(names[:-1]) + ", and " + names[-1]
        mes(session, f"You just need to pour this into an empty "
                     f"cocktail glass{heat} and garnish it with "
                     f"{query} before serving.")

    def _pour(self, session, drink):
        inv = _get_inv(session)
        if not inv_has(inv, drink.mixed_id):
            return
        if not inv_has(inv, self._glass_id):
            mes(session, NEED_GLASS_MSG)
            return
        costs = [(drink.mixed_id, 1), (self._glass_id, 1)]
        if drink.cocktail.garnish_at_pour:
            self._garnish(session, drink, costs, [(self._shaker_id, 1), (drink.poured_id, 1)], POUR_GARNISH_MSG)
        elif inv_exchange(session, self.server, costs, [(drink.poured_id, 1)]):
            mes(session, POUR_MSG)

    def _add_ingreds(self, session, src_id, dst_id, drink):
        if inv_has(_get_inv(session), src_id):
            self._garnish(session, drink, [(src_id, 1)], [(dst_id, 1), (self._shaker_id, 1)], INGREDS_MSG)

    def _garnish(self, session, drink, costs, outputs, message):
        costs.extend((obj_id, 1) for obj_id in drink.garnish_ids)
        if not inv_exchange(session, self.server, costs, outputs):
            mes(session, NEED_GARNISH_MSG)
            return
        stat_advance(session, self.STAT, drink.cocktail.pour_xp)
        mes(session, message)
