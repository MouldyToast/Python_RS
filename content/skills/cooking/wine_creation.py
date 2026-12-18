__all__ = ["WineCreationPlugin"]

import logging
import random
from dataclasses import dataclass

from api.player_output.dialogs import skill_menu
from api.inv_plugin.inventory_api import bank_exchange, inv_exchange
from api.obj_plugin.obj_take import take_ground_obj
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u, on_op_obj, resolve_sym
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_count, inv_has
from engine.game.player_queue import clear_queue, queue_action

logger = logging.getLogger("rsprox.skills")

ANIM_MAKE_WINE = 7529
GFX_MAKE_WINE = 47
JUG_WATER_SYM = "jug_water"

FERMENT_TICKS = 20
MATURE_LEVEL = 68
WINE_XP = 200
ROLL_LOW, ROLL_HIGH = 50, 350

SQUEEZE_MSG = ("You squeeze the grapes into the jug. The wine "
               "begins to ferment.")
LEVEL_MSG = ("You need a Cooking level of at least {level} to "
             "ferment this wine.")


@dataclass(frozen=True)
class WineDef:
    grapes: str
    unfermented: str
    good: str
    bad: str
    level: int


WINES = [
    WineDef("grapes", "jug_unfermented_wine",
            "jug_wine", "jug_bad_wine", 35),
    WineDef("zamorak_grapes",
            "jug_unfermented_zamorak_wine",
            "wine_of_zamorak", "jug_bad_wine", 65),
]


MODE_MAKE = 22


@dataclass(frozen=True)
class _Wine:
    recipe: WineDef
    grapes_id: int
    unfermented_id: int
    good_id: int
    bad_id: int
    name: str


class WineCreationPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, bus, server):
        self.server = server
        self.rng = random.Random()

        jug_id = self._jug_id = resolve_sym("obj", JUG_WATER_SYM)
        for w in WINES:
            rt = _Wine(recipe=w,
                       grapes_id=resolve_sym("obj", w.grapes),
                       unfermented_id=resolve_sym("obj", w.unfermented),
                       good_id=resolve_sym("obj", w.good),
                       bad_id=resolve_sym("obj", w.bad),
                       name=self._obj_name(server, w.unfermented))

            on_op_held_u(bus, rt.grapes_id, jug_id,
                         lambda session=None, _rt=rt, **kw:
                         self._on_pair(session, _rt))
            for op in range(1, 6):
                on_op_obj(bus, op, rt.unfermented_id,
                          lambda session, info, wine=rt, **_: self._on_take(session, info, wine))
        production_task.bind(bus, "wine_task")
        bus.subscribe_unbound("session_logout", self._logout)
        logger.info(f"WineCreationPlugin: {len(WINES)} wine(s)")

    def _obj_name(self, server, sym):
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"WineCreationPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        return defn.name

    def _on_pair(self, session, rt):
        inv = _get_inv(session)
        possible = min(inv_count(inv, rt.grapes_id),
                       inv_count(inv, self._jug_id))
        if possible <= 1:
            self._begin(session, rt, 1)
            return
        self._open_wine_menu(session, rt)

    def _open_wine_menu(self, session, rt):
        skill_menu(session, "How many wines would you like to ferment?", MODE_MAKE,
                   [(rt.unfermented_id, rt.name, rt)],
                   self._begin)

    def _begin(self, session, rt, count):
        if session.stats[self.STAT][0] < rt.recipe.level:
            mes(session, LEVEL_MSG.format(level=rt.recipe.level))
            return

        def can_squeeze(player):
            inv = _get_inv(player)
            return inv_has(inv, self._jug_id) and inv_has(inv, rt.grapes_id)

        production_task.start(session, "wine_task",
            count=count, first_cycle=2, cycle=1, anim=ANIM_MAKE_WINE, gfx=GFX_MAKE_WINE,
            guard=can_squeeze, step=lambda player: self._squeeze(player, rt))

    def _logout(self, session, **_):
        for recipe in WINES:
            clear_queue(session, key=recipe)

    def _squeeze(self, session, rt):
        if session.stats[self.STAT][0] < rt.recipe.level:
            mes(session, LEVEL_MSG.format(level=rt.recipe.level))
            return False
        costs = [(self._jug_id, 1), (rt.grapes_id, 1)]
        if not inv_exchange(session, self.server, costs, [(rt.unfermented_id, 1)]):
            return False
        mes(session, SQUEEZE_MSG)
        self._schedule_fermentation(session, rt)
        return True

    def _on_take(self, session, info, wine):
        if take_ground_obj(self.server, session, info.get("ground_obj")):
            self._schedule_fermentation(session, wine)

    def _schedule_fermentation(self, session, wine):
        queue_action(session, FERMENT_TICKS, lambda player: self._ferment(player, wine),
                     key=wine.recipe)

    def _ferment(self, session, wine):
        level = session.stats[self.STAT][0]
        successes = 0
        containers = ((_get_inv(session), inv_exchange), (get_inv(session, INV_BANK), bank_exchange))
        for inv, exchange in containers:
            count = inv_count(inv, wine.unfermented_id)
            if not count:
                continue
            good = count
            if level < MATURE_LEVEL:
                good = sum(stat_random(session, self.STAT, ROLL_LOW, ROLL_HIGH, self.rng)
                           for _ in range(count))
            outputs = []
            if good:
                outputs.append((wine.good_id, good))
            if good < count:
                outputs.append((wine.bad_id, count - good))
            if exchange(session, self.server, [(wine.unfermented_id, count)], outputs):
                successes += good
        if successes:
            stat_advance(session, self.STAT, WINE_XP * successes)
