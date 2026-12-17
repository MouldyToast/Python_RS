__all__ = ["WineCreationPlugin"]

import logging
import random
from dataclasses import dataclass

from api.config import refs
from api.obj_plugin.obj_take import take_ground_obj
from api.player_output.output import _flush_varps, _play_player_anim, _send_player_spotanim
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held_u, on_op_obj, resolve_sym
from api.skills.skill_xp import stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from engine.events.event_bus import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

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
    WineDef("grapes", "jug_unfermented_wine",            # 1987/1995
            "jug_wine", "jug_bad_wine", 35),             # 1993/1991
    WineDef("zamorak_grapes",                            # 20749
            "jug_unfermented_zamorak_wine",              # 20752
            "wine_of_zamorak", "jug_bad_wine", 65),      # 245
]

# ── skillmulti wire (cooking.py's block, single-entry menus) ───────
SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22              # enum_1809 "Make"
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass
class _Task:
    """One squeeze-X run. Zenyte cadence: first squeeze after 2
    ticks, then 1 per tick, anim+gfx at every cycle start."""
    count: int
    wine: object            # resolved _Wine
    anchor: tuple = None
    cycle: int = 2          # first cycle; drops to 1 after
    t: int = 0
    done: int = 0


@dataclass(frozen=True)
class _Wine:
    wine: WineDef
    grapes_id: int
    unfermented_id: int
    good_id: int
    bad_id: int
    name: str               # unfermented obj name (menu button)


class WineCreationPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, bus, server):
        self.server = server
        self.rng = random.Random()
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

        # Resolve ONCE, loudly (resolve_sym raises on unknown syms).
        jug_id = self._jug_id = resolve_sym("obj", JUG_WATER_SYM)
        self._wines = {}            # {grapes_id: _Wine}
        self._by_unfermented = {}   # {unfermented_id: _Wine}
        for w in WINES:
            rt = _Wine(wine=w,
                       grapes_id=resolve_sym("obj", w.grapes),
                       unfermented_id=resolve_sym("obj", w.unfermented),
                       good_id=resolve_sym("obj", w.good),
                       bad_id=resolve_sym("obj", w.bad),
                       name=self._obj_name(server, w.unfermented))
            self._wines[rt.grapes_id] = rt
            self._by_unfermented[rt.unfermented_id] = rt
            # One orientation per pair — the dispatcher tries both.
            on_op_held_u(bus, rt.grapes_id, jug_id,
                         lambda session=None, _rt=rt, **kw:
                         self._on_pair(session, _rt))
            for op in range(1, 6):
                on_op_obj(bus, op, rt.unfermented_id, self._on_take)
        bus.subscribe_unbound("player_tick", self._on_tick)
        logger.info(f"WineCreationPlugin: {len(WINES)} wine(s)")

    def _obj_name(self, server, sym):
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"WineCreationPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        return defn.name

    # ── squeezing ───────────────────────────────────────────────

    def _on_pair(self, session, rt):
        """Grapes used on a jug of water (either orientation)."""
        session.pending_wine_menu = None
        inv = _get_inv(session)
        possible = min(inv_count(inv, rt.grapes_id),
                       inv_count(inv, self._jug_id))
        if possible <= 1:
            self._begin(session, rt, 1)
            return
        self._open_wine_menu(session, rt)

    def _open_wine_menu(self, session, rt):
        """Single-entry skillmulti quantity menu, the Zenyte
        SkillDialogue question as the title."""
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
        if session.stats[self.STAT][0] < rt.wine.level:
            mes(session, LEVEL_MSG.format(level=rt.wine.level))
            return
        # Production exclusivity (cooking.py convention).
        for attr in ("cooking_task", "smithing_task",
                     "cooking_combo_task"):
            if getattr(session, attr, None) is not None:
                setattr(session, attr, None)
        task = _Task(count=count, wine=rt)
        task.anchor = (session.cur_x, session.cur_z)
        session.wine_task = task

    # ── the tick: squeeze loop + fermentation countdown ─────────

    def _on_tick(self, session=None, tick=None, **_):
        self._squeeze_tick(session)
        self._ferment_tick(session)

    def _squeeze_tick(self, session):
        task = getattr(session, "wine_task", None)
        if task is None:
            return
        if (session.cur_x, session.cur_z) != task.anchor:
            session.wine_task = None            # moved — run over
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
                task.cycle = 1      # Zenyte: 2-tick start, then 1

    def _squeeze(self, session, rt):
        """One squeeze: consume jug of water + grapes, add the
        unfermented jug (net -1 slot, always fits), (re)start the
        shared 20-tick timer. Out of either input ends silently."""
        inv = _get_inv(session)
        if not (inv_has(inv, self._jug_id)
                and inv_has(inv, rt.grapes_id)):
            return False
        if session.stats[self.STAT][0] < rt.wine.level:
            mes(session, LEVEL_MSG.format(level=rt.wine.level))
            return False
        inv_remove(inv, self._jug_id, 1)
        inv_remove(inv, rt.grapes_id, 1)
        inv_add(inv, self.server, rt.unfermented_id, 1)
        inv_send(session, inv)
        mes(session, SQUEEZE_MSG)
        session.wine_ferment_tick = FERMENT_TICKS
        return True

    def _ferment_tick(self, session):
        t = getattr(session, "wine_ferment_tick", None)
        if t is None:
            return
        t -= 1
        if t > 0:
            session.wine_ferment_tick = t
            return
        session.wine_ferment_tick = None
        try:
            self._ferment(session)
        except Exception:
            logger.exception(f"[{session.username}] fermentation "
                             f"failed")

    def _ferment(self, session):
        inv = _get_inv(session)
        changed = False
        level = session.stats[self.STAT][0]
        for rt in self._by_unfermented.values():
            n = inv_count(inv, rt.unfermented_id)
            for _ in range(n):
                inv_remove(inv, rt.unfermented_id, 1)
                if level >= MATURE_LEVEL or stat_random(
                        session, self.STAT, ROLL_LOW, ROLL_HIGH,
                        self.rng):
                    inv_add(inv, self.server, rt.good_id, 1)
                    stat_advance(session, self.STAT, WINE_XP)
                else:
                    inv_add(inv, self.server, rt.bad_id, 1)
                changed = True
        if changed:
            inv_send(session, inv)

    def _on_take(self, session, info, **_):
        if take_ground_obj(self.server, session, info.get("ground_obj")):
            session.wine_ferment_tick = FERMENT_TICKS
