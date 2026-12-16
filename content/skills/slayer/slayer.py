"""
content/skills/slayer/slayer.py — Slayer skill plugin (Phase 1).

Port of OpenRune/Zenyte content/skills/slayer/Slayer.java (state,
kill credit, xp, task generation, completion points/streaks) and the
SlayerMasterD dialogue flows, on this server's plugin infrastructure.

Wiring (all pre-existing hooks — zero engine patches):
  npc_death            engine/game/npc_death.py publishes
                       (npc=, killer_session=) exactly for this
                       subscriber (its docstring names slayer).
  OPNPC 1/3/4/5        masters: Talk-to / Assignment / Trade /
                       Rewards (dump.npc ops).
  OPHELD 2/4           enchanted gem 4155 Check / Log.
  player_login         varp refresh (394/395 + varbits 4067-4069,
                       5617) so the client HUD and helper_slayer_*
                       cs2 scripts see real state after VARP_RESET.
  persistence_registry "slayer" segment on the character save.

Behavior notes (reference = Zenyte, deviations flagged):
  - Slayer xp = the npc's max hitpoints (FIXED_XP overrides for
    Dusk / Alchemical Hydra / Jad / Zuk), awarded only while the kill
    matches the active assignment.
  - Streaks: Krystilia keeps her own wilderness streak (varbit 5617);
    everyone else shares the normal streak.  Zenyte increments the
    streak for Turael tasks too (real OSRS does not) — ported as-is.
  - Task points = master points x streak multiplier
    (10/50/100/250/1000 milestones).
  - Turael replaces a harder master's task (streak resets); taking a
    task he could have assigned himself just gets a reminder.
  - Cancel (30 pts) and block (100 pts, 6 slots) run through master
    dialogue — the rewards interface is a later sitting, as are
    unlocks/extensions (data is in slayer_defs, ``state.unlocks``
    is already honored), superiors, the slayer helm and bracelets.
  - Kills for Krystilia only count inside WILDERNESS_BOXES — replace
    with the real area system when the Wilderness sittings land.
"""

import random

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_npc, on_op_held, on_player_login
from api.player_output.ui_api import mes
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _flush_varps
from api.skills.skill_xp import stat_advance
from api.stats.stats import (
    STAT_ATTACK, STAT_DEFENCE, STAT_FIREMAKING, STAT_HITPOINTS,
    STAT_MAGIC, STAT_PRAYER, STAT_RANGED, STAT_SLAYER, STAT_STRENGTH,
    xp_for_level,
)
from api.account.character.persistence_registry import PersistenceSegment
from content.items.skillcapes import is_wearing_cape
from content.skills.slayer.slayer_defs import (
    BLOCK_COST, CANCEL_COST, DOUBLE_POINTS, FIXED_XP, GEM_OBJ,
    HALVED_QUANTITIES, MASTERS, POINT_CAP, STREAK_CAP,
    STREAK_MULTIPLIERS, TASKS, VARBIT_SLAYER_MASTER,
    VARBIT_SLAYER_POINTS, VARBIT_STREAK, VARBIT_WILDY_STREAK,
    VARP_TASK_AMOUNT, VARP_TASK_TARGET, WILDERNESS_BOXES,
)

MAX_BLOCKED = 6           # Zenyte: 5 quest-point slots + 1 diary slot
CAPE_REPEAT_CHANCE = 10   # slayer cape perk: 1-in-10 same task again


# ───────────────────────────────────────────────────────────────
# Per-player state
# ───────────────────────────────────────────────────────────────

class SlayerState:
    """Lazy per-session slayer state (``session.slayer``)."""

    __slots__ = ("task", "remaining", "initial", "master", "points",
                 "streak", "wildy_streak", "completed", "last_task",
                 "blocked", "unlocks", "check_combat")

    def __init__(self):
        self.task = None          # key into TASKS
        self.remaining = 0
        self.initial = 0
        self.master = None        # key into MASTERS (assigner)
        self.points = 0
        self.streak = 0
        self.wildy_streak = 0
        self.completed = 0        # lifetime tasks finished
        self.last_task = None     # key — excluded from the next roll
        self.blocked = []         # task keys
        self.unlocks = []         # reward-unlock names (future UI)
        self.check_combat = True  # master combat-level filtering


def _state(session) -> SlayerState:
    st = getattr(session, "slayer", None)
    if st is None:
        st = SlayerState()
        session.slayer = st
    return st


class SlayerPersistence(PersistenceSegment):
    key = "slayer"

    def save(self, session):
        st = _state(session)
        return {
            "task": st.task, "remaining": st.remaining,
            "initial": st.initial, "master": st.master,
            "points": st.points, "streak": st.streak,
            "wildy_streak": st.wildy_streak, "completed": st.completed,
            "last_task": st.last_task, "blocked": list(st.blocked),
            "unlocks": list(st.unlocks),
            "check_combat": st.check_combat,
        }

    def load(self, session, data):
        st = _state(session)
        task = data.get("task")
        st.task = task if task in TASKS else None
        st.remaining = int(data.get("remaining", 0)) if st.task else 0
        st.initial = int(data.get("initial", 0)) if st.task else 0
        master = data.get("master")
        st.master = master if master in MASTERS else None
        st.points = max(0, int(data.get("points", 0)))
        st.streak = max(0, int(data.get("streak", 0)))
        st.wildy_streak = max(0, int(data.get("wildy_streak", 0)))
        st.completed = max(0, int(data.get("completed", 0)))
        last = data.get("last_task")
        st.last_task = last if last in TASKS else None
        st.blocked = [k for k in data.get("blocked", ()) if k in TASKS]
        st.unlocks = [str(u) for u in data.get("unlocks", ())]
        st.check_combat = bool(data.get("check_combat", True))


# ───────────────────────────────────────────────────────────────
# Helpers
# ───────────────────────────────────────────────────────────────

def _base_level(session, stat) -> int:
    """Unboosted level from stored centi-xp (ectofuntus pattern)."""
    _, centi = session.stats[stat]
    xp = centi // 100
    level = 1
    while level < 99 and xp >= xp_for_level(level + 1):
        level += 1
    return level


def _combat_level(session) -> int:
    """Standard OSRS combat level from base stats."""
    att = _base_level(session, STAT_ATTACK)
    stre = _base_level(session, STAT_STRENGTH)
    dfc = _base_level(session, STAT_DEFENCE)
    hp = _base_level(session, STAT_HITPOINTS)
    pray = _base_level(session, STAT_PRAYER)
    rng = _base_level(session, STAT_RANGED)
    mag = _base_level(session, STAT_MAGIC)
    base = 0.25 * (dfc + hp + pray // 2)
    melee = 0.325 * (att + stre)
    ranged = 0.325 * (rng * 3 // 2)
    magic = 0.325 * (mag * 3 // 2)
    return int(base + max(melee, ranged, magic))


def _in_wilderness(x: int, z: int) -> bool:
    for x0, x1, z0, z1 in WILDERNESS_BOXES:
        if x0 <= x <= x1 and z0 <= z <= z1:
            return True
    return False


def _streak_multiplier(streak: int) -> int:
    for modulo, mult in STREAK_MULTIPLIERS:
        if streak % modulo == 0:
            return mult
    return 1


# ───────────────────────────────────────────────────────────────
# Plugin
# ───────────────────────────────────────────────────────────────

class SlayerScript(PluginScript):
    """Slayer masters, kill credit, task lifecycle."""

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self.rng = random.Random()

        server.persistence_registry.register(SlayerPersistence())
        bus.subscribe_unbound("npc_death", self._on_npc_death)
        on_player_login(bus, self._on_login)

        for mkey, m in MASTERS.items():
            if not m["active"]:
                continue
            for npc_id in m["npc_ids"]:
                on_op_npc(bus, 1, npc_id, self._make_talk(mkey))
                on_op_npc(bus, 3, npc_id, self._make_assignment(mkey))
                on_op_npc(bus, 4, npc_id, self._make_trade(mkey))
                on_op_npc(bus, 5, npc_id, self._make_rewards(mkey))

        on_op_held(bus, 2, GEM_OBJ, self._gem_check)   # iop2=Check
        on_op_held(bus, 4, GEM_OBJ, self._gem_check)   # iop4=Log

    # ── closure factories (avoid late-binding on mkey) ─────────

    def _make_talk(self, mkey):
        def handler(session=None, **_):
            if session is not None:
                self._talk(session, mkey)
        return handler

    def _make_assignment(self, mkey):
        def handler(session=None, **_):
            if session is not None:
                self._assignment(session, mkey)
        return handler

    def _make_trade(self, mkey):
        def handler(session=None, **_):
            if session is not None:
                mes(session, "%s has nothing to trade yet."
                    % MASTERS[mkey]["display"])
        return handler

    def _make_rewards(self, mkey):
        def handler(session=None, **_):
            if session is not None:
                st = _state(session)
                mes(session, "You have %d Slayer reward points. The "
                    "rewards shop opens in a later update." % st.points)
        return handler

    # ── login / client state ───────────────────────────────────

    def _on_login(self, session=None, **_):
        # Login-sequence contract (player_login_process step 4d): the
        # sequence writer BUFFERS packets and flushes dirty varps
        # itself right after this publish.  Handlers must only SET
        # state here — calling _flush_varps would push bytes onto the
        # socket ahead of the still-buffered login packets, breaking
        # wire-order vs ISAAC-order and desyncing the client (it then
        # silently attempts GAMERECONNECT).  Same rule pets follows
        # ("varp deferred").
        if session is not None:
            self._set_varps(session)

    def _set_varps(self, session):
        """Write slayer state into the varp map WITHOUT flushing.

        Safe inside the login sequence, where the login process owns
        the wire and flushes after the player_login publish.
        """
        st = _state(session)
        v = session.varps
        v.set_varp(VARP_TASK_AMOUNT, st.remaining if st.task else 0)
        v.set_varp(VARP_TASK_TARGET,
                   TASKS[st.task]["id"] if st.task else 0)
        if st.master:
            v.set_varbit(VARBIT_SLAYER_MASTER,
                         MASTERS[st.master]["value"])
        v.set_varbit(VARBIT_SLAYER_POINTS, min(st.points, POINT_CAP))
        v.set_varbit(VARBIT_STREAK, min(st.streak, STREAK_CAP))
        v.set_varbit(VARBIT_WILDY_STREAK,
                     min(st.wildy_streak, STREAK_CAP))

    def _refresh(self, session):
        """Set slayer varps and flush immediately (post-login only:
        dialogue, kill credit, task lifecycle)."""
        self._set_varps(session)
        _flush_varps(session)

    # ── kill credit ────────────────────────────────────────────

    def _on_npc_death(self, npc=None, killer_session=None, **_):
        session = killer_session
        if npc is None or session is None:
            return
        st = _state(session)
        if st.task is None:
            return
        task = TASKS[st.task]
        name = (npc.name or "").lower()
        if (name not in task["monsters"]
                and npc.type_id not in task.get("monster_ids", ())):
            return
        if st.master == "krystilia" and not _in_wilderness(npc.cur_x,
                                                           npc.cur_z):
            mes(session, "Only kills made within the Wilderness count "
                "towards your Slayer assignment.")
            return

        stat_advance(session, STAT_SLAYER, self._slayer_xp(name, npc))
        st.remaining -= 1
        if st.remaining <= 0:
            self._finish(session, st)
        else:
            session.varps.set_varp(VARP_TASK_AMOUNT, st.remaining)
            _flush_varps(session)

    def _slayer_xp(self, name: str, npc) -> float:
        fixed = FIXED_XP.get(name)
        if fixed is not None:
            return fixed
        hp = getattr(npc, "max_hp", 0)
        if hp <= 0:
            defs = self.server.combat_system.npc_combat.get(npc.type_id)
            hp = getattr(defs, "hitpoints", 0) if defs else 0
        return float(max(hp, 0))

    def _finish(self, session, st):
        master = MASTERS[st.master] if st.master else MASTERS["turael"]
        st.completed += 1
        if st.master == "krystilia":
            st.wildy_streak = min(st.wildy_streak + 1, STREAK_CAP)
            streak = st.wildy_streak
        else:
            st.streak = min(st.streak + 1, STREAK_CAP)
            streak = st.streak
        points = master["points"] * _streak_multiplier(streak)
        if DOUBLE_POINTS:
            points *= 2
        st.points = min(st.points + points, POINT_CAP)
        st.last_task = st.task
        st.task = None
        st.remaining = 0
        st.initial = 0
        self._refresh(session)

        mes(session, "You've completed your task; return to a Slayer "
            "master for a new one.")
        if points > 0:
            mes(session, "<col=ff0000>You've completed %d tasks in a "
                "row and receive %d points, giving you a total of %d."
                "</col>" % (streak, points, st.points))
        else:
            mes(session, "Tasks assigned by %s do not award Slayer "
                "points." % master["display"])

    # ── enchanted gem ──────────────────────────────────────────

    def _gem_check(self, session=None, **_):
        if session is None:
            return
        st = _state(session)
        if st.task:
            mes(session, "You're assigned to kill %s; only %d more to "
                "go." % (TASKS[st.task]["name"], st.remaining))
        else:
            mes(session, "You need something new to hunt.")
        mes(session, "You have %d Slayer reward points." % st.points)

    # ── master dialogue ────────────────────────────────────────

    def _talk(self, session, mkey):
        st = _state(session)
        display = MASTERS[mkey]["display"]
        options = ["I need another assignment.",
                   "How am I doing so far?",
                   "Let's talk about the difficulty of my assignments.",
                   "Er... nothing."]
        if st.blocked:
            options.insert(3, "I'd like to unblock a task.")

        def picked(choice):
            if choice == 1:
                self._assignment(session, mkey)
            elif choice == 2:
                self._status(session)
            elif choice == 3:
                self._difficulty(session, display)
            elif choice == 4 and st.blocked:
                self._unblock(session)

        choice_dialog(session, display, options, picked)

    def _status(self, session):
        st = _state(session)
        mes(session, "You have %d Slayer reward points." % st.points)
        mes(session, "Tasks completed: %d (streak %d, wilderness "
            "streak %d)." % (st.completed, st.streak, st.wildy_streak))
        if st.task:
            mes(session, "You're currently assigned to kill %s; %d "
                "more to go." % (TASKS[st.task]["name"], st.remaining))

    def _difficulty(self, session, display):
        st = _state(session)
        if st.check_combat:
            mes(session, "%s: I'm currently assigning you tasks "
                "suited to your combat level." % display)
            options = ["That's fine - keep them appropriate.",
                       "Stop checking my combat level - I can take "
                       "anything!"]

            def picked(choice):
                if choice == 2:
                    st.check_combat = False
                    mes(session, "From now on your assignments will "
                        "ignore your combat level.")
        else:
            mes(session, "%s: I'm currently ignoring your combat "
                "level when assigning tasks." % display)
            options = ["That's fine - I can handle any task.",
                       "In future, please don't give anything too "
                       "tough."]

            def picked(choice):
                if choice == 2:
                    st.check_combat = True
                    mes(session, "From now on your assignments will "
                        "match your combat level.")

        choice_dialog(session, display, options, picked)

    def _unblock(self, session):
        st = _state(session)
        blocked = list(st.blocked)
        if not blocked:
            return
        names = [TASKS[k]["name"] for k in blocked]

        def picked(choice):
            if 1 <= choice <= len(blocked):
                key = blocked[choice - 1]
                if key in st.blocked:
                    st.blocked.remove(key)
                    mes(session, "%s tasks can now be assigned to you "
                        "again." % TASKS[key]["name"])

        choice_dialog(session, "Unblock which task?", names, picked)

    # ── assignment flow ────────────────────────────────────────

    def _assignment(self, session, mkey):
        st = _state(session)
        m = MASTERS[mkey]
        display = m["display"]

        if st.task is not None:
            if mkey == "turael":
                self._turael_current_task(session, st)
            else:
                self._current_task_menu(session, st, display)
            return

        if _base_level(session, STAT_SLAYER) < m["slayer_req"]:
            mes(session, "%s: You need a Slayer level of at least %d "
                "before I'll assign you anything."
                % (display, m["slayer_req"]))
            return
        if _combat_level(session) < m["combat_req"]:
            mes(session, "%s: You're not experienced enough for my "
                "assignments. Come back with a combat level of %d, or "
                "seek out an easier master." % (display, m["combat_req"]))
            return

        self._generate(session, st, mkey)

    def _current_task_menu(self, session, st, display):
        task = TASKS[st.task]
        mes(session, "%s: You're still hunting %s; you have %d to go."
            % (display, task["name"], st.remaining))
        options = ["I'll keep my current task.",
                   "Cancel my task (%d points)." % CANCEL_COST,
                   "Block my task (%d points)." % BLOCK_COST]

        def picked(choice):
            if choice == 2:
                self._cancel_task(session, st)
            elif choice == 3:
                self._block_task(session, st)

        choice_dialog(session, display, options, picked)

    def _cancel_task(self, session, st):
        if st.task is None:
            return
        if st.points < CANCEL_COST:
            mes(session, "You need %d Slayer reward points to cancel "
                "a task; you only have %d." % (CANCEL_COST, st.points))
            return
        st.points -= CANCEL_COST
        st.task = None
        st.remaining = 0
        st.initial = 0
        st.last_task = None
        self._refresh(session)
        mes(session, "Your task has been cancelled; return to a "
            "Slayer master for a new one.")

    def _block_task(self, session, st):
        if st.task is None:
            return
        if len(st.blocked) >= MAX_BLOCKED:
            mes(session, "You've already blocked %d tasks; unblock "
                "one first." % MAX_BLOCKED)
            return
        if st.points < BLOCK_COST:
            mes(session, "You need %d Slayer reward points to block "
                "a task; you only have %d." % (BLOCK_COST, st.points))
            return
        st.points -= BLOCK_COST
        st.blocked.append(st.task)
        blocked_name = TASKS[st.task]["name"]
        st.task = None
        st.remaining = 0
        st.initial = 0
        st.last_task = None
        self._refresh(session)
        mes(session, "You will no longer be assigned %s; return to a "
            "Slayer master for a new task." % blocked_name)

    # Turael with a task: replace harder tasks, remind about his own.
    def _turael_current_task(self, session, st):
        task = TASKS[st.task]
        turael_set = task["masters"].get("turael")
        replaceable = (st.master == "krystilia"
                       or turael_set is None
                       or turael_set[2] < st.remaining)
        if not replaceable:
            mes(session, "Turael: You're still on an assignment! Come "
                "back when you've killed %d %s."
                % (st.remaining, task["name"]))
            return

        mes(session, "Turael: I can give you an easier assignment "
            "instead, but your task streak will reset.")
        options = ["Yes please - give me an easier task.",
                   "No thanks, I'll keep my current task."]

        def picked(choice):
            if choice != 1:
                return
            st.streak = 0
            st.task = None
            st.remaining = 0
            st.initial = 0
            st.last_task = None
            self._generate(session, _state(session), "turael")

        choice_dialog(session, "Turael", options, picked)

    # ── task generation ────────────────────────────────────────

    def _generate(self, session, st, mkey):
        slayer = _base_level(session, STAT_SLAYER)
        combat = _combat_level(session)

        # Slayer cape perk: 1-in-10 chance of the same task again.
        if (st.last_task is not None
                and st.last_task not in st.blocked
                and mkey in TASKS[st.last_task]["masters"]
                and is_wearing_cape(session, "slayer")
                and self.rng.randint(1, CAPE_REPEAT_CHANCE) == 1):
            self._assign(session, st, mkey, st.last_task)
            return

        pool = []
        total = 0
        for key, task in TASKS.items():
            master_set = task["masters"].get(mkey)
            if master_set is None:
                continue
            if key in st.blocked or key == st.last_task:
                continue
            if slayer < task["req"]:
                continue
            if (mkey != "krystilia" and st.check_combat
                    and combat < task["combat"]):
                continue
            need_def = task.get("defence_req")
            if need_def and _base_level(session, STAT_DEFENCE) < need_def:
                continue
            need_fm = task.get("firemaking_req")
            if (need_fm
                    and _base_level(session, STAT_FIREMAKING) < need_fm):
                continue
            unlock = task.get("unlock")
            if unlock and unlock not in st.unlocks:
                continue
            unlock_for = task.get("unlock_for")
            if (unlock_for and mkey in unlock_for[1]
                    and unlock_for[0] not in st.unlocks):
                continue
            pool.append((key, master_set[0]))
            total += master_set[0]

        if total <= 0:
            mes(session, "%s has no suitable assignment for you right "
                "now." % MASTERS[mkey]["display"])
            return

        roll = self.rng.randint(1, total)
        acc = 0
        for key, weight in pool:
            acc += weight
            if acc >= roll:
                self._assign(session, st, mkey, key)
                return

    def _assign(self, session, st, mkey, key):
        task = TASKS[key]
        _, lo, hi = task["masters"][mkey]
        extended = task.get("extended")
        if extended and extended[0] in st.unlocks:
            lo, hi = extended[1], extended[2]
        amount = self.rng.randint(lo, hi)
        if HALVED_QUANTITIES:
            amount = max(amount // 2, 1)

        st.task = key
        st.remaining = amount
        st.initial = amount
        st.master = mkey
        self._refresh(session)

        mes(session, "%s: Your new task is to kill %d %s."
            % (MASTERS[mkey]["display"], amount, task["name"]))
        tip = task.get("tip")
        if not tip:
            return
        options = ["Got any tips for me?", "Okay, great!"]

        def picked(choice):
            if choice == 1:
                mes(session, "%s: %s" % (MASTERS[mkey]["display"], tip))

        choice_dialog(session, MASTERS[mkey]["display"], options, picked)
