__all__ = ["MilkChurningPlugin"]

import logging
from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.skills.recipe_definitions import item_name
from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_loc
from api.skills import production_task
from api.skills.skilling_products import award_skilling_product
from api.stats.stats import STAT_COOKING
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_has

logger = logging.getLogger("rsprox.skills")

CHURN_LOCS = ("dairy_churn", "dairy_churn_metal",
              "kr_sin_dairy_churn", "kr_sin_dairy_churn_north")

NEED_MILK_MSG = "You need some milk to churn {name}."
LEVEL_MSG = "You need a Cooking level of {level} to make {name}."
FULL_MSG = "You don't have enough inventory space."
CHURN_MSG = "You churn your {source} to make {name}."

BUCKET_SYM = "bucket_empty"


@dataclass(frozen=True)
class Churnable:
    sym: str
    name: str
    xp: int
    delay: int
    anim: int | None
    level: int = 1


LADDER = (
    Churnable("bucket_milk", "milk", 0, 0, None),
    Churnable("pot_of_cream", "cream", 18, 8, 2793,
              level=21),
    Churnable("pot_of_butter", "butter", 41, 16, 2794,
              level=38),
    Churnable("cheese", "cheese", 64, 25, 2795, level=48),
)


MODE_MAKE = 22


class MilkChurningPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, bus, server):
        self.server = server

        self._ids = [resolve_sym("obj", product.sym) for product in LADDER]
        self._bucket_id = resolve_sym("obj", BUCKET_SYM)
        self._names = [item_name(server, item) for item in self._ids]
        for loc_sym in CHURN_LOCS:
            on_op_loc(bus, 1, loc_sym, self._on_churn_op)
        production_task.bind(bus, "churn_task")
        logger.info(f"MilkChurningPlugin: {len(CHURN_LOCS)} churn "
                    f"loc(s)")

    def _available(self, inv, target):
        return sum(inv_count(inv, item) for item in self._ids[:target])

    def _on_churn_op(self, session, **_):
        inv = _get_inv(session)
        options = [
            SkillOption(item_id=item, label=self._names[target], recipe=target,
                        max_quantity=self._available(inv, target))
            for target, item in enumerate(self._ids[1:], start=1)
        ]
        skill_menu(session, title="What would you like to make?", mode=MODE_MAKE,
                   options=options, on_select=self._begin_churning)

    def _has_level(self, session, product):
        if session.stats[self.STAT][0] >= product.level:
            return True
        mes(session, LEVEL_MSG.format(level=product.level, name=product.name))
        return False

    def _begin_churning(self, session, target, count):
        product = LADDER[target]
        if not self._has_level(session, product):
            return
        available = self._available(_get_inv(session), target)
        if not available:
            mes(session, NEED_MILK_MSG.format(name=product.name))
            return

        source = None

        # Each cycle pays for the source that determined its duration.
        def churn_cycle(player, completed):
            nonlocal source
            source = self._quickest(player, target)
            if source is None:
                return None
            distance = LADDER[target - source]
            return distance.delay + (2 if completed else 0), distance.anim

        production_task.start(session, "churn_task",
            count=count, available=available, cycle=churn_cycle,
            step=lambda player: self._churn_step(player, source, target))

    def _quickest(self, session, target):
        inv = _get_inv(session)
        for index in range(target - 1, -1, -1):
            if inv_has(inv, self._ids[index]):
                return index
        return None

    def _churn_step(self, session, source, target):
        source_id = self._ids[source]
        product = LADDER[target]
        if not inv_has(_get_inv(session), source_id) or not self._has_level(session, product):
            return False

        ingredient = LADDER[source]
        outputs = [(self._ids[target], 1)]
        if source == 0:
            outputs.append((self._bucket_id, 1))
        if not award_skilling_product(session, self.server, self.STAT, product.xp - ingredient.xp,
                                      [(source_id, 1)], outputs):
            mes(session, FULL_MSG)
            return False
        mes(session, CHURN_MSG.format(source=ingredient.name, name=product.name))
        return True
