__all__ = ["WineCreationPlugin"]

import logging
import random
from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.skills.recipe_definitions import item_name, units_available
from api.player_output.dialogs import SkillOption, skill_menu
from api.inv_plugin.inventory_api import bank_exchange, inv_exchange
from api.obj_plugin.obj_take import take_ground_obj
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held_u, on_op_obj
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_count, inv_has
from engine.game.player_queue import set_timer

logger = logging.getLogger("rsprox.skills")

ANIM_MAKE_WINE = 7529
GFX_MAKE_WINE = 47
JUG_WATER_SYM = "jug_water"

FERMENT_TICKS = 20
WINE_XP = 200
ROLL_LOW, ROLL_HIGH = 50, 256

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
    no_fail_level: int


WINES = [
    WineDef("grapes", "jug_unfermented_wine",
            "jug_wine", "jug_bad_wine", level=35, no_fail_level=68),
    WineDef("zamorak_grapes",
            "jug_unfermented_zamorak_wine",
            "wine_of_zamorak", "jug_bad_wine", level=65, no_fail_level=75),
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
        for definition in WINES:
            unfermented_id = resolve_sym("obj", definition.unfermented)
            wine = _Wine(
                recipe=definition,
                grapes_id=resolve_sym("obj", definition.grapes),
                unfermented_id=unfermented_id,
                good_id=resolve_sym("obj", definition.good),
                bad_id=resolve_sym("obj", definition.bad),
                name=item_name(server, unfermented_id),
            )
            on_op_held_u(bus, wine.grapes_id, jug_id,
                         lambda session, wine=wine, **_: self._on_pair(session, wine))
            for op in range(1, 6):
                on_op_obj(bus, op, wine.unfermented_id,
                          lambda session, info, wine=wine, **_: self._on_take(session, info, wine))
        production_task.bind(bus, "wine_task")
        logger.info(f"WineCreationPlugin: {len(WINES)} wine(s)")

    def _on_pair(self, session, wine):
        inv = _get_inv(session)
        possible = units_available(inv, ((wine.grapes_id, 1), (self._jug_id, 1)))
        if possible <= 1:
            self._begin_winemaking(session, wine, 1)
            return
        self._open_wine_menu(session, wine)

    def _open_wine_menu(self, session, wine):
        skill_menu(
            session,
            title="How many wines would you like to ferment?",
            mode=MODE_MAKE,
            options=[SkillOption(item_id=wine.unfermented_id, label=wine.name, recipe=wine)],
            on_select=self._begin_winemaking,
        )

    def _begin_winemaking(self, session, wine, count):
        if session.stats[self.STAT][0] < wine.recipe.level:
            mes(session, LEVEL_MSG.format(level=wine.recipe.level))
            return

        def can_squeeze(player):
            inv = _get_inv(player)
            return inv_has(inv, self._jug_id) and inv_has(inv, wine.grapes_id)

        production_task.start(session, "wine_task",
            count=count, first_cycle=2, cycle=1, anim=ANIM_MAKE_WINE, gfx=GFX_MAKE_WINE,
            guard=can_squeeze, step=lambda player: self._squeeze(player, wine))

    def _squeeze(self, session, wine):
        if session.stats[self.STAT][0] < wine.recipe.level:
            mes(session, LEVEL_MSG.format(level=wine.recipe.level))
            return False
        costs = [(self._jug_id, 1), (wine.grapes_id, 1)]
        if not inv_exchange(session, self.server, costs, [(wine.unfermented_id, 1)]):
            return False
        mes(session, SQUEEZE_MSG)
        self._schedule_fermentation(session, wine)
        return True

    def _on_take(self, session, info, wine):
        if take_ground_obj(self.server, session, info.get("ground_obj")):
            self._schedule_fermentation(session, wine)

    def _schedule_fermentation(self, session, wine):
        set_timer(session, wine.recipe, FERMENT_TICKS, lambda player: self._ferment(player, wine))

    def _ferment(self, session, wine):
        guaranteed = session.stats[self.STAT][0] >= wine.recipe.no_fail_level
        successes = failures = 0
        # Each container can roll back independently. Round XP once across both.
        containers = ((_get_inv(session), inv_exchange), (get_inv(session, INV_BANK), bank_exchange))
        for inv, exchange in containers:
            count = inv_count(inv, wine.unfermented_id)
            if not count:
                continue
            good = count
            if not guaranteed:
                good = sum(stat_random(session, self.STAT, ROLL_LOW, ROLL_HIGH, self.rng)
                           for _ in range(count))
            bad = count - good
            outputs = []
            if good:
                outputs.append((wine.good_id, good))
            if bad:
                outputs.append((wine.bad_id, bad))
            if exchange(session, self.server, [(wine.unfermented_id, count)], outputs):
                successes += good
                failures += bad
        if successes:
            stat_advance(session, self.STAT, WINE_XP * successes)
        if failures:
            mes(session, "The wine has turned bad.")
