__all__ = ["MilkChurningPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_loc, resolve_sym
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_has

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


SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass
class _Task:
    count: int
    target: int
    anchor: tuple = None
    source: int | None = None
    cycle: int = 0
    t: int = 0
    done: int = 0


class MilkChurningPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, bus, server):
        self.server = server
        production_task.register("churn_task")
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

        self._ids = [resolve_sym("obj", c.sym) for c in LADDER]
        self._bucket_id = resolve_sym("obj", BUCKET_SYM)
        self._names = [self._obj_name(server, c.sym) for c in LADDER]
        for loc_sym in CHURN_LOCS:
            on_op_loc(bus, 1, resolve_sym("loc", loc_sym),
                      self._on_churn_op)
        bus.subscribe_unbound("player_tick", self._production_tick)
        logger.info(f"MilkChurningPlugin: {len(CHURN_LOCS)} churn "
                    f"loc(s)")

    def _obj_name(self, server, sym):
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"MilkChurningPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        return defn.name

    def _on_churn_op(self, session=None, dispatcher=None, info=None,
                     **_):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        session.pending_churn_menu = None
        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "churnmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        entries = list(range(1, len(LADDER)))
        names = "|".join(["What would you like to make?"]
                         + [self._names[i] for i in entries])
        objs = [self._ids[i] for i in entries]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        for i in range(len(entries)):
            if_set_events(session,
                          refs.SKILLMULTI_ITEMS[i],
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_churn_menu = entries

    def _claim_pausebutton(self):
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        if getattr(session, "pending_churn_menu", None) is not None:
            self._churn_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False
    def _churn_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_churn_menu", None)
        session.pending_churn_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "churnmenu")
        if pending is None:
            return
        slot = refs.SKILLMULTI_ITEM_INDEX.get(child, -1)
        if not (0 <= slot < len(pending)):
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._begin(session, pending[slot], qty)

    def _begin(self, session, target, count):
        tgt = LADDER[target]
        if session.stats[self.STAT][0] < tgt.level:
            mes(session, LEVEL_MSG.format(level=tgt.level,
                                          name=tgt.name))
            return
        if self._quickest(session, target) is None:
            mes(session, NEED_MILK_MSG.format(name=tgt.name))
            return
        production_task.cancel_others(session, keep="churn_task")
        task = _Task(count=count, target=target)
        task.anchor = (session.cur_x, session.cur_z)
        session.churn_task = task

    def _quickest(self, session, target):
        inv = _get_inv(session)
        for i in range(target - 1, -1, -1):
            if inv_has(inv, self._ids[i]):
                return i
        return None

    def _production_tick(self, session=None, tick=None, **_):
        task = getattr(session, "churn_task", None)
        if task is None:
            return
        if (session.cur_x, session.cur_z) != task.anchor:
            session.churn_task = None
            return

        task.t += 1
        if task.t == 1:
            src = self._quickest(session, task.target)
            if src is None:
                session.churn_task = None
                return
            task.source = src
            dist = LADDER[task.target - src]
            task.cycle = dist.delay + (2 if task.done else 0)
            _play_player_anim(session, session.combat, dist.anim,
                              prio=0)

        if task.t >= task.cycle:
            ok = False
            try:
                ok = self._churn_step(session, task.source, task.target)
            except Exception:
                logger.exception(
                    f"[{session.username}] churn step failed")
            task.done += 1
            if not ok or task.done >= task.count:
                session.churn_task = None
            else:
                task.t = 0

    def _churn_step(self, session, src, target):
        if not inv_has(_get_inv(session), self._ids[src]):
            return False
        tgt = LADDER[target]
        if session.stats[self.STAT][0] < tgt.level:
            mes(session, LEVEL_MSG.format(level=tgt.level, name=tgt.name))
            return False
        outputs = [(self._ids[target], 1)]
        if src == 0:
            outputs.append((self._bucket_id, 1))
        if not inv_exchange(session, self.server, [(self._ids[src], 1)], outputs):
            mes(session, FULL_MSG)
            return False
        stat_advance(session, self.STAT, tgt.xp - LADDER[src].xp)
        mes(session, CHURN_MSG.format(source=LADDER[src].name, name=tgt.name))
        return True
