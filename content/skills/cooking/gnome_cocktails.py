__all__ = ["GnomeCocktailPlugin"]

import logging
from dataclasses import dataclass

from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.dialogs import skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, resolve_sym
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
        for c in COCKTAILS:
            rt = _Cocktail(
                cocktail=c,
                button_id=resolve_sym("obj", c.button),
                mixed_id=resolve_sym("obj", c.mixed),
                ingredient_ids=tuple(
                    (resolve_sym("obj", s), q)
                    for s, q in c.ingredients),
                poured_id=resolve_sym("obj", c.poured),
                garnish_ids=tuple(resolve_sym("obj", s)
                                  for s in c.garnish),
                garnish_names=tuple(self._garnish_name(server, s)
                                    for s in c.garnish))
            self._cocktails.append(rt)
            on_op_held(bus, 1, rt.mixed_id,
                       lambda session=None, _rt=rt, **kw:
                       self._pour(session, _rt))
        self._ingreds = []
        for step in ADD_INGREDS:
            rt = self._cocktails[step.cocktail]
            src = resolve_sym("obj", step.src)
            dst = resolve_sym("obj", step.dst)
            self._ingreds.append((src, dst, rt))
            on_op_held(bus, 1, src,
                       lambda session=None, _s=src, _d=dst, _rt=rt,
                              **kw:
                       self._add_ingreds(session, _s, _d, _rt))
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
        skill_menu(session, "What would you like to mix?", MODE_MAKE,
                   [(c.button_id, c.cocktail.name, c) for c in self._cocktails],
                   lambda player, cocktail, qty: self._mix(player, cocktail))

    def _mix(self, session, rt):
        c = rt.cocktail
        costs = [*rt.ingredient_ids, (self._shaker_id, 1)]
        if session.stats[self.STAT][0] < c.level or not inv_exchange(
                session, self.server, costs, [(rt.mixed_id, 1)]):
            mes(session, FAIL_MSG)
            return
        stat_advance(session, self.STAT, c.mix_xp)
        heat = ", (heat it)," if not c.garnish_at_pour else ""
        names = rt.garnish_names
        if len(names) == 1:
            query = names[0]
        else:
            query = ", ".join(names[:-1]) + ", and " + names[-1]
        mes(session, f"You just need to pour this into an empty "
                     f"cocktail glass{heat} and garnish it with "
                     f"{query} before serving.")

    def _pour(self, session, rt):
        inv = _get_inv(session)
        if not inv_has(inv, rt.mixed_id):
            return
        if not inv_has(inv, self._glass_id):
            mes(session, NEED_GLASS_MSG)
            return
        costs = [(rt.mixed_id, 1), (self._glass_id, 1)]
        if rt.cocktail.garnish_at_pour:
            self._garnish(session, rt, costs, [(self._shaker_id, 1), (rt.poured_id, 1)], POUR_GARNISH_MSG)
        elif inv_exchange(session, self.server, costs, [(rt.poured_id, 1)]):
            mes(session, POUR_MSG)

    def _add_ingreds(self, session, src_id, dst_id, rt):
        if inv_has(_get_inv(session), src_id):
            self._garnish(session, rt, [(src_id, 1)], [(dst_id, 1), (self._shaker_id, 1)], INGREDS_MSG)

    def _garnish(self, session, rt, costs, outputs, message):
        costs.extend((obj_id, 1) for obj_id in rt.garnish_ids)
        if not inv_exchange(session, self.server, costs, outputs):
            mes(session, NEED_GARNISH_MSG)
            return
        stat_advance(session, self.STAT, rt.cocktail.pour_xp)
        mes(session, message)
