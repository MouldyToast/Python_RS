__all__ = ["WineCreationPlugin"]

import logging
import random
from dataclasses import dataclass

from api.config import refs
from api.inv_plugin.inventory_api import bank_exchange, inv_exchange
from api.obj_plugin.obj_take import take_ground_obj
from api.player_output.output import _flush_varps, _play_player_anim, _send_player_spotanim
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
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


SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass
class _Task:
    count: int
    wine: "_Wine"
    anchor: tuple = None
    cycle: int = 2
    t: int = 0
    done: int = 0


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
        production_task.register("wine_task")
        self.rng = random.Random()
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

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
        bus.subscribe_unbound("player_tick", self._squeeze_tick)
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
        session.pending_wine_menu = None
        inv = _get_inv(session)
        possible = min(inv_count(inv, rt.grapes_id),
                       inv_count(inv, self._jug_id))
        if possible <= 1:
            self._begin(session, rt, 1)
            return
        self._open_wine_menu(session, rt)

    def _open_wine_menu(self, session, rt):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "winemenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        names = "|".join(["How many wines would you like to ferment?",
                          rt.name])
        objs = [rt.unfermented_id] + [-1] * (MENU_CAP - 1)
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        if_set_events(session, refs.SKILLMULTI_ITEMS[0],
                      start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_wine_menu = rt

    def _claim_pausebutton(self):
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        if getattr(session, "pending_wine_menu", None) is not None:
            self._wine_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _wine_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        rt = getattr(session, "pending_wine_menu", None)
        session.pending_wine_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "winemenu")
        if rt is None or child != refs.SKILLMULTI_ITEMS[0].child:
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._begin(session, rt, qty)

    def _begin(self, session, rt, count):
        if session.stats[self.STAT][0] < rt.recipe.level:
            mes(session, LEVEL_MSG.format(level=rt.recipe.level))
            return

        production_task.cancel_others(session, keep="wine_task")
        task = _Task(count=count, wine=rt)
        task.anchor = (session.cur_x, session.cur_z)
        session.wine_task = task

    def _logout(self, session, **_):
        session.wine_task = None
        for recipe in WINES:
            clear_queue(session, key=recipe)

    def _squeeze_tick(self, session, **_):
        task = getattr(session, "wine_task", None)
        if task is None:
            return
        if (session.cur_x, session.cur_z) != task.anchor:
            session.wine_task = None
            return
        task.t += 1
        if task.t == 1:
            inv = _get_inv(session)
            if not (inv_has(inv, self._jug_id)
                    and inv_has(inv, task.wine.grapes_id)):
                session.wine_task = None
                return
            _play_player_anim(session, session.combat,
                              ANIM_MAKE_WINE, prio=0)
            _send_player_spotanim(session, GFX_MAKE_WINE)
        if task.t >= task.cycle:
            ok = False
            try:
                ok = self._squeeze(session, task.wine)
            except Exception:
                logger.exception(
                    f"[{session.username}] wine squeeze failed")
            task.done += 1
            if not ok or task.done >= task.count:
                session.wine_task = None
            else:
                task.t = 0
                task.cycle = 1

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
