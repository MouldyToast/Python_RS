"""
content/skills/cooking/wine_creation.py — wine making + fermentation
(roadmap Phase 3), fully standalone.

Auto-discovered by load_plugins("content", ...) alongside the cooking
pair. Single file — three wines' worth of data doesn't earn a defs
module (the milk churn takes the same call, roadmap 5c).

Source: the Zenyte WineCreation.java in the reference archive, the
one Phase-2/3 source we actually hold verbatim. Mechanics ported
exactly where the file shows them, and flagged below where it
doesn't:

  SQUEEZING — grapes (or Zamorak's grapes) used on a jug of water
      opens the quantity menu ("How many wines would you like to
      ferment?", the Zenyte SkillDialogue question). The run plays
      anim 7529 + spotanim 47 (rev-239: human_make_wine /
      cooking_make_wine_spotanim) at every cycle start, first
      squeeze after 2 ticks, then 1 per tick — Zenyte's delay(2)
      start and `return 1` cadence. Each squeeze consumes the jug of
      water AND the grapes and adds the unfermented jug (the wine is
      IN the jug; no empty comes back), 0 xp, and (re)schedules the
      20-tick fermentation timer — a batch shares one timer and
      matures together, exactly as the reference's
      schedule(20, WINE_FERMENTATION) per squeeze implies.

  FERMENTING — a per-session 20-tick countdown on "player_tick"
      (roadmap 3d's suggested wiring; the project has no generic
      TickVariable system). At zero, every unfermented jug IN THE
      INVENTORY matures: at MATURE_LEVEL+ Cooking each becomes the
      good wine and awards 200 xp; below, each rolls stat_random
      individually and failures become the bad product. The
      transform is silent (live changes the jug with no chat line).

  FLOOR WINE — the reference OVERRIDES Take for the two unfermented
      ids: floor wine is inert (the timer firing while it lies there
      does nothing to it), and picking it up re-schedules the full
      20 ticks. That is the whole anti-drop-reset mechanic — you
      cannot dodge bad wine by dropping, because pickup restarts the
      clock. NOTE the roadmap's 3b line about floor wine
      "transforming in-place" describes behaviour the reference does
      not contain; the reschedule-on-pickup in its FloorItemPlugin
      only makes sense if floor wine does NOT ferment, so this port
      follows the code. The take override mirrors content/
      obj_take.py's flow step for step (verify -> space -> remove ->
      add -> pick2 synth), plus the schedule.

Approximations, flagged for a live capture to true up (the Zenyte
completion handler — the TickVariable expiry side — is NOT in the
archive; only the roadmap's 3b summary describes it):
  * The maturity roll below 68: 68+ never fails is enforced by an
    explicit cutoff (roadmap/wiki fact); beneath it one
    stat_random(50, 350) per jug approximates the wiki's
    "improves with level" curve. Both wines use the same model.
  * Zamorak wine: matures to wine_of_zamorak (245 — what Zamorak's
    grapes exist to make), fails to the plain jug_bad_wine, 200 xp,
    same cutoff. The reference names only the ids 20749/20752.
  * Bank-held wine does not ferment (roadmap scope: inventory +
    floor).

INTERFACE-270: fourth claimant, same lazy chained claim as
cooking.py/cooking_combo.py with the same _forwarding reentrancy
guard — the guard generalises: any forward cycle terminates at the
first revisited claimant. See cooking_combo.py's module note.

EXCLUSIVITY: starting a squeeze run clears cooking_task /
smithing_task / cooking_combo_task. The reverse edge (a fresh cook
displacing a wine run) is left to the movement-anchor cancel — the
walk to any surface breaks the wine run naturally; noted rather than
patched to keep this phase's patch surface at zero.

Server-side trust: held_u ids are slot-verified by the dispatcher;
every squeeze re-checks both inputs; the pausebutton sub is clamped
1..28; the take handler re-verifies the ground item exists.
"""

__all__ = ["WineCreationPlugin"]

import logging
import random
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import (_flush_varps, _msg,
                                      _play_player_anim,
                                      _send_player_spotanim,
                                      _synth_sound)
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held_u, on_op_obj, resolve_sym
from api.skills.skill_xp import stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_has_space, inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

# ── wine data (rev-239 syms; ids in comments are the Zenyte ones,
#    all matching this cache 1:1) ───────────────────────────────────

ANIM_MAKE_WINE = 7529       # seq.sym: human_make_wine
GFX_MAKE_WINE = 47          # spotanim.sym: cooking_make_wine_spotanim
JUG_WATER_SYM = "jug_water"             # 1937

FERMENT_TICKS = 20          # Zenyte schedule(20, WINE_FERMENTATION)
MATURE_LEVEL = 68           # never fails at 68+ (roadmap 3b)
WINE_XP = 200               # per successful jug
# Below MATURE_LEVEL: one roll per jug. Approximation — see the
# module doc; the Zenyte completion handler is not in the archive.
ROLL_LOW, ROLL_HIGH = 50, 350

SQUEEZE_MSG = ("You squeeze the grapes into the jug. The wine "
               "begins to ferment.")
LEVEL_MSG = ("You need a Cooking level of at least {level} to "
             "ferment this wine.")

# obj_take.py's constants, mirrored (the override must feel identical
# to the default Take it replaces).
SYNTH_PICK2 = 2582
MSG_TAKEN = "Too late - it's gone!"
MSG_INVSPACE = ("You don't have enough inventory space to hold "
                "that item.")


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

    def startup(self, context, server):
        bus = context.event_bus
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
            # Take override for fermenting floor wine (module doc).
            # Specific obj_op{n} handlers by id win over obj_take's
            # generic text handler; 1-5 mirrors obj_take's own span.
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
        """Mature every unfermented jug in the inventory. Silent —
        live changes the jug with no chat line. Per-jug roll below
        the cutoff (module doc)."""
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

    # ── the Take override for fermenting floor wine ─────────────

    def _on_take(self, session, info, **_):
        """obj_take.py's default Take flow, step for step, plus the
        20-tick reschedule when the jug actually lands in the
        inventory (Zenyte FermentingWineItemTakePlugin: floor wine is
        inert; pickup restarts the clock — the anti-drop-reset)."""
        x, z = info["x"], info["z"]
        level = session.cur_level
        reg = self.server.ground_objs
        gobj = info.get("ground_obj")
        if gobj is None or not reg.is_visible(gobj, level, session.username):
            _msg(session, MSG_TAKEN)
            return
        inv = _get_inv(session)
        if not inv_has_space(inv, self.server, gobj.obj_id,
                             gobj.count):
            _msg(session, MSG_INVSPACE)
            return
        if not reg.remove_and_send(session, gobj):
            _msg(session, MSG_TAKEN)
            return
        inv_add(inv, self.server, gobj.obj_id, gobj.count)
        inv_send(session, inv)
        _synth_sound(session, SYNTH_PICK2)
        session.wine_ferment_tick = FERMENT_TICKS
        logger.info(f"[{session.username}] took fermenting wine "
                    f"{gobj.obj_id} @ ({x},{z},{level}) — timer "
                    f"rescheduled")
