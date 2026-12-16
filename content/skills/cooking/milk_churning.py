"""
content/skills/cooking/milk_churning.py — the dairy churn (roadmap
Phase 4), fully standalone. Single file — three products don't earn a
defs module (roadmap 5c).

Source: the Zenyte MilkChurning.java in the reference archive, held
verbatim. The one mechanic worth spelling out is the ordinal trick,
ported exactly:

  The Churnable ladder is MILK -> CREAM -> BUTTER -> CHEESE, and the
  DISTANCE between the target and the quickest available ingredient
  indexes back into the ladder to pick the anim and delay for that
  step. Cheese from butter = distance 1 = CREAM's entry (8 ticks,
  anim 2793); cheese from cream = distance 2 = BUTTER's (16, 2794);
  cheese from milk = distance 3 = CHEESE's (25, 2795). rev-239
  seq.sym confirms the design: 2793/2794/2795 are
  player_churns_milk_short / _medium / _long — the anims ARE the
  distances. First make waits the entry's delay; every subsequent
  make waits delay + 2 (Zenyte's `churn.delay + 2` re-arm).

  The churn is PROGRESSIVE: selecting cheese with only milk in the
  pack runs milk->cheese as one long step per cheese (not three
  visible hops), awarding the xp DIFFERENTIAL target.xp -
  ingredient.xp (cheese from milk 64, from cream 46, from butter
  23). Quickest ingredient wins: butter beats cream beats milk. The
  empty bucket comes back only when milk itself is consumed.

  Message, Zenyte's format: "You churn your milk to make cheese."

Deviations, both flagged:
  * LEVELS — the Zenyte file has NO level gates; live requires 21
    Cooking for cream, 38 for butter, 48 for cheese (wiki — neither
    reference covers churning levels). The gates are in, wiki-
    sourced, easy to zero out if the gateless reference is preferred.
  * FULL PACK — Zenyte drops the returned bucket on the floor when
    the inventory is full mid-churn; this port pre-checks the slot
    and stops with the standard full-inventory message instead
    (cooking.py's cake-tin convention — no half-applied makes).

SURFACES: every rev-239 loc named "Dairy churn" carrying op1=Churn —
dairy_churn (11695), dairy_churn_metal (11696), kr_sin_dairy_churn
(25720), kr_sin_dairy_churn_north (35937). Registered as keyed
loc_op1 handlers (training_dummy precedent); no verb text is bound
for "Churn" anywhere, so the id route is the whole route.

The 3-item menu is the interface-270 skillmulti wire (cream / butter
/ cheese buttons, Make mode) — fifth claimant, same lazy chained
claim with the _forwarding reentrancy guard as the other cooking
standalones (cooking_combo.py module note).

EXCLUSIVITY: starting a churn clears cooking_task / smithing_task /
cooking_combo_task / wine_task; the reverse edges rely on the
movement-anchor cancel, as with wine_creation.py.
"""

__all__ = ["MilkChurningPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import _flush_varps, _play_player_anim
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_loc, resolve_sym
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_has, inv_remove,
                             inv_send)

logger = logging.getLogger("rsprox.skills")

CHURN_LOCS = ("dairy_churn", "dairy_churn_metal",
              "kr_sin_dairy_churn", "kr_sin_dairy_churn_north")

NEED_MILK_MSG = "You need some milk to churn {name}."
LEVEL_MSG = "You need a Cooking level of {level} to make {name}."
FULL_MSG = "You don't have enough inventory space."
CHURN_MSG = "You churn your {source} to make {name}."

BUCKET_SYM = "bucket_empty"                 # 1925


@dataclass(frozen=True)
class Churnable:
    """One rung of the ladder. delay/anim double as the DISTANCE
    entry (module doc). level: wiki-sourced gate, not in the Zenyte
    reference — see the module doc."""
    sym: str
    name: str           # message name ("milk", "cream", ...)
    xp: int             # cumulative-from-milk (differentials at use)
    delay: int          # ticks when this rung is the distance
    anim: int           # anim when this rung is the distance
    level: int = 1


# Ordinal order is the mechanic — do not reorder.
LADDER = (
    Churnable("bucket_milk", "milk", 0, 0, None),           # 1927
    Churnable("pot_of_cream", "cream", 18, 8, 2793,         # 2130
              level=21),
    Churnable("pot_of_butter", "butter", 41, 16, 2794,      # 6697
              level=38),
    Churnable("cheese", "cheese", 64, 25, 2795, level=48),  # 1985
)

# ── skillmulti wire (cooking.py's block) ───────────────────────────
SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass
class _Task:
    """One churn-X run toward LADDER[target]. cycle is set per make
    from the distance entry (first make raw delay, then delay + 2)."""
    count: int
    target: int             # LADDER index (1..3)
    anchor: tuple = None
    cycle: int = 0
    t: int = 0
    done: int = 0


class MilkChurningPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

        # Resolve ONCE, loudly.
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

    # ── the Churn op: 3-item menu ───────────────────────────────

    def _on_churn_op(self, session=None, dispatcher=None, info=None,
                     **_):
        """op1 Churn on any dairy churn — open the cream / butter /
        cheese menu (Zenyte ChurnDialogue)."""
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

        entries = list(range(1, len(LADDER)))       # cream..cheese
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

    # ── the churn loop ──────────────────────────────────────────

    def _begin(self, session, target, count):
        tgt = LADDER[target]
        if session.stats[self.STAT][0] < tgt.level:
            mes(session, LEVEL_MSG.format(level=tgt.level,
                                          name=tgt.name))
            return
        if self._quickest(session, target) is None:
            # Zenyte start(): "You need some milk to churn cheese."
            mes(session, NEED_MILK_MSG.format(name=tgt.name))
            return
        for attr in ("cooking_task", "smithing_task",
                     "cooking_combo_task", "wine_task"):
            if getattr(session, attr, None) is not None:
                setattr(session, attr, None)
        task = _Task(count=count, target=target)
        task.anchor = (session.cur_x, session.cur_z)
        session.churn_task = task

    def _quickest(self, session, target):
        """LADDER index of the best ingredient for LADDER[target]:
        the rung nearest below the target that's in the inventory
        (Zenyte getQuickestIngredient), or None."""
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
            session.churn_task = None           # moved — run over
            return

        task.t += 1
        if task.t == 1:
            # Cycle start: the distance entry picks anim + delay
            # (module doc). Out of ingredients mid-run ends silently.
            src = self._quickest(session, task.target)
            if src is None:
                session.churn_task = None
                return
            dist = LADDER[task.target - src]
            task.cycle = dist.delay + (2 if task.done else 0)
            _play_player_anim(session, session.combat, dist.anim,
                              prio=0)

        if task.t >= task.cycle:
            ok = False
            try:
                ok = self._churn_step(session, task.target)
            except Exception:
                logger.exception(
                    f"[{session.username}] churn step failed")
            task.done += 1
            if not ok or task.done >= task.count:
                session.churn_task = None
            else:
                task.t = 0

    def _churn_step(self, session, target):
        """One make: consume the quickest ingredient, add the target,
        bucket back when milk was the source, DIFFERENTIAL xp,
        message. Zenyte processWithDelay, with the pre-checked full
        pack (module doc)."""
        src = self._quickest(session, target)
        if src is None:
            return False
        tgt = LADDER[target]
        if session.stats[self.STAT][0] < tgt.level:
            mes(session, LEVEL_MSG.format(level=tgt.level,
                                          name=tgt.name))
            return False
        inv = _get_inv(session)
        # Milk frees its slot to the product; the bucket needs one
        # more (pre-checked — no floor-dropped buckets here).
        if src == 0 and inv.free_space() < 1:
            mes(session, FULL_MSG)
            return False
        inv_remove(inv, self._ids[src], 1)
        inv_add(inv, self.server, self._ids[target], 1)
        if src == 0:
            inv_add(inv, self.server, self._bucket_id, 1)
        stat_advance(session, self.STAT, tgt.xp - LADDER[src].xp)
        mes(session, CHURN_MSG.format(source=LADDER[src].name,
                                      name=tgt.name))
        inv_send(session, inv)
        return True
