"""Slayer tasks and rewards adapted from OpenRune and Zenyte."""

import random

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_npc_dialogue, on_op_npc, on_op_held, on_player_login
from api.player_output.ui_api import mes
from api.player_output.output import _flush_varps
from api.skills.skill_xp import stat_advance
from api.combat.combat_formulas.combat_formulas import combat_level
from api.stats.stats import STAT_DEFENCE, STAT_FIREMAKING, STAT_SLAYER, base_level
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

    def startup(self, bus, server):
        self.server = server
        self.rng = random.Random()

        server.persistence_registry.register(SlayerPersistence())
        bus.subscribe_unbound("npc_death", self._on_npc_death)
        on_player_login(bus, self._on_login)

        for mkey, m in MASTERS.items():
            if not m["active"]:
                continue
            for npc_id in m["npc_ids"]:
                on_npc_dialogue(bus, 1, npc_id, server.npc_world, self._talk, mkey)
                on_npc_dialogue(bus, 3, npc_id, server.npc_world, self._assignment, mkey)
                on_op_npc(bus, 4, npc_id, self._make_trade(mkey))
                on_op_npc(bus, 5, npc_id, self._make_rewards(mkey))

        on_op_held(bus, 2, GEM_OBJ, self._gem_check)   # iop2=Check
        on_op_held(bus, 4, GEM_OBJ, self._gem_check)   # iop4=Log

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

    def _talk(self, chat, mkey):
        st = _state(chat.session)
        display = MASTERS[mkey]["display"]
        options = ["I need another assignment.",
                   "How am I doing so far?",
                   "Let's talk about the difficulty of my assignments."]
        can_unblock = bool(st.blocked)
        if can_unblock:
            options.append("I'd like to unblock a task.")
        options.append("Er... nothing.")
        choice = yield chat.choice(display, options)
        if choice == 1:
            yield from self._assignment(chat, mkey)
        elif choice == 2:
            self._status(chat.session)
        elif choice == 3:
            yield from self._difficulty(chat, display)
        elif choice == 4 and can_unblock:
            yield from self._unblock(chat)

    def _status(self, session):
        st = _state(session)
        mes(session, "You have %d Slayer reward points." % st.points)
        mes(session, "Tasks completed: %d (streak %d, wilderness "
            "streak %d)." % (st.completed, st.streak, st.wildy_streak))
        if st.task:
            mes(session, "You're currently assigned to kill %s; %d "
                "more to go." % (TASKS[st.task]["name"], st.remaining))

    def _difficulty(self, chat, display):
        session = chat.session
        st = _state(session)
        check_combat = st.check_combat
        if check_combat:
            mes(session, f"{display}: I'm currently assigning you tasks suited to your combat level.")
            options = ("That's fine - keep them appropriate.",
                       "Stop checking my combat level - I can take anything!")
        else:
            mes(session, f"{display}: I'm currently ignoring your combat level when assigning tasks.")
            options = ("That's fine - I can handle any task.",
                       "In future, please don't give anything too tough.")
        choice = yield chat.choice(display, options)
        if choice == 2:
            st.check_combat = not check_combat
            if st.check_combat:
                mes(session, "From now on your assignments will match your combat level.")
            else:
                mes(session, "From now on your assignments will ignore your combat level.")

    def _unblock(self, chat):
        st = _state(chat.session)
        blocked = list(st.blocked)
        if not blocked:
            return
        choice = yield chat.choice("Unblock which task?", [TASKS[key]["name"] for key in blocked])
        key = blocked[choice - 1]
        if key in st.blocked:
            st.blocked.remove(key)
            mes(chat.session, f"{TASKS[key]['name']} tasks can now be assigned to you again.")

    def _assignment(self, chat, mkey):
        session = chat.session
        st = _state(session)
        m = MASTERS[mkey]
        display = m["display"]

        if st.task is not None:
            if mkey == "turael":
                yield from self._turael_current_task(chat, st)
            else:
                yield from self._current_task_menu(chat, st, display)
            return

        if base_level(session.stats, STAT_SLAYER) < m["slayer_req"]:
            mes(session, "%s: You need a Slayer level of at least %d "
                "before I'll assign you anything."
                % (display, m["slayer_req"]))
            return
        if combat_level(session.stats) < m["combat_req"]:
            mes(session, "%s: You're not experienced enough for my "
                "assignments. Come back with a combat level of %d, or "
                "seek out an easier master." % (display, m["combat_req"]))
            return

        yield from self._new_assignment(chat, st, mkey)

    def _current_task_menu(self, chat, st, display):
        session = chat.session
        assigned = st.task
        task = TASKS[assigned]
        mes(session, "%s: You're still hunting %s; you have %d to go."
            % (display, task["name"], st.remaining))
        options = ["I'll keep my current task.",
                   "Cancel my task (%d points)." % CANCEL_COST,
                   "Block my task (%d points)." % BLOCK_COST]

        choice = yield chat.choice(display, options)
        if st.task != assigned:
            return
        if choice == 2:
            self._cancel_task(session, st)
        elif choice == 3:
            self._block_task(session, st)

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

    def _turael_current_task(self, chat, st):
        session = chat.session
        assigned = st.task
        task = TASKS[assigned]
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

        choice = yield chat.choice("Turael", options)
        if choice != 1 or st.task != assigned:
            return
        st.streak = 0
        st.task = None
        st.remaining = 0
        st.initial = 0
        st.last_task = None
        yield from self._new_assignment(chat, st, "turael")

    def _new_assignment(self, chat, st, mkey):
        self._generate(chat.session, st, mkey)
        if st.task is None:
            return
        tip = TASKS[st.task].get("tip")
        if tip:
            display = MASTERS[mkey]["display"]
            choice = yield chat.choice(display, ("Got any tips for me?", "Okay, great!"))
            if choice == 1:
                mes(chat.session, f"{display}: {tip}")

    def _generate(self, session, st, mkey):
        slayer = base_level(session.stats, STAT_SLAYER)
        defence = base_level(session.stats, STAT_DEFENCE)
        firemaking = base_level(session.stats, STAT_FIREMAKING)
        combat = combat_level(session.stats)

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
            if defence < task.get("defence_req", 0):
                continue
            if firemaking < task.get("firemaking_req", 0):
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
