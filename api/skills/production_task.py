import logging
from collections.abc import Callable
from dataclasses import dataclass

from api.sailing.boat_manager import local_position

_log = logging.getLogger("rsprox.skills")
_TASK_ATTRS: list[str] = []


def register(attr: str):
    if attr not in _TASK_ATTRS:
        _TASK_ATTRS.append(attr)


def cancel_others(session, keep: str = ""):
    from engine.interact.interaction_state import cancel_interaction_action
    cancel_interaction_action(session)
    cancel_tasks(session, keep)


def cancel_tasks(session, keep=""):
    for attr in _TASK_ATTRS:
        if attr != keep and getattr(session, attr, None) is not None:
            setattr(session, attr, None)


@dataclass(slots=True)
class StationaryAction:
    """A ground action can start on either side of the player_tick pass."""
    anchor: tuple[int, int, int]
    due_tick: int
    finish: Callable


def advance_stationary(session, tick, *, attr):
    action = getattr(session, attr, None)
    if action is None:
        return
    if action.anchor != (session.cur_x, session.cur_z, session.cur_level):
        setattr(session, attr, None)
    elif tick >= action.due_tick:
        # Consume before dispatch so a failure or replacement cannot replay it.
        setattr(session, attr, None)
        action.finish(session, tick)


@dataclass(kw_only=True)
class _Task:
    step: Callable[[object], bool]
    cycle: int | Callable[[object, int], tuple[int, int] | None]
    count: int | None = None
    guard: Callable | None = None
    recheck_guard: bool = False
    anim: int | None = None
    sound: int | None = None
    gfx: int | None = None
    animations: tuple[tuple[int, int], ...] = ()
    first_cycle: int | None = None
    immediate: bool = False
    anchor: tuple
    duration: int = 0
    elapsed: int = 0
    cycle_index: int = 0


def bind(bus, attr):
    register(attr)
    bus.subscribe_unbound("player_tick", lambda session, **_: tick(session, attr))


def start(session, attr, *, step, cycle, count=None, available=None, guard=None, anim=None, sound=None,
          gfx=None, animations=(), first_cycle=None, immediate=False, recheck_guard=False):
    """Cap a selection by current makes before replacing a run or paying immediately.

    A step returns True only to request another cycle. A paid final step can
    return False. Use recheck_guard if the opening check also gates delayed payment.
    """
    if available is not None:
        count = available if count is None else min(count, available)
    if count is not None and count <= 0:
        return

    task = _Task(step=step, cycle=cycle, count=count, guard=guard, anim=anim, sound=sound,
                 gfx=gfx, animations=animations, first_cycle=first_cycle, immediate=immediate,
                 recheck_guard=recheck_guard,
                 anchor=local_position(session))
    cancel_others(session, keep=attr)
    setattr(session, attr, task)
    if task.immediate:
        _finish(session, attr, task)


def tick(session, task_attr):
    task = getattr(session, task_attr, None)
    if task is None:
        return
    if task.anchor != local_position(session):
        setattr(session, task_attr, None)
        return
    try:
        _advance(session, task_attr, task)
    except Exception:
        if getattr(session, task_attr, None) is task:
            setattr(session, task_attr, None)
        raise


def _advance(session, task_attr, task):
    task.elapsed += 1
    if task.elapsed == 1:
        if callable(task.cycle):
            cycle = task.cycle(session, task.cycle_index)
            if getattr(session, task_attr, None) is not task:
                return
            if cycle is None:
                setattr(session, task_attr, None)
                return
            task.duration, task.anim = cycle
        else:
            task.duration = task.first_cycle if task.cycle_index == 0 and task.first_cycle else task.cycle
        if not task.immediate and not _begin(session, task_attr, task):
            return
    for when, anim in task.animations:
        if task.elapsed == when:
            from api.player_output.output import _play_player_anim
            _play_player_anim(session, session.combat, anim, prio=0)
    if task.elapsed >= task.duration:
        _finish(session, task_attr, task)


def _guard_allows(session, attr, task):
    if task.guard is None:
        return True
    allowed = task.guard(session)
    if getattr(session, attr, None) is not task:
        return False
    if not allowed:
        setattr(session, attr, None)
        return False
    return True


def _begin(session, attr, task):
    from api.player_output.output import _play_player_anim, _send_player_spotanim, _synth_sound

    if not _guard_allows(session, attr, task):
        return False
    if task.anim and task.anim > 0:
        _play_player_anim(session, session.combat, task.anim, prio=0)
    if task.sound is not None:
        _synth_sound(session, task.sound)
    if task.gfx is not None:
        _send_player_spotanim(session, task.gfx)
    return True


def _finish(session, attr, task):
    try:
        if task.immediate:
            if not _begin(session, attr, task):
                return
        elif task.recheck_guard and task.elapsed > 1 and not _guard_allows(session, attr, task):
            return
        repeat = task.step(session)
    except Exception:
        _log.exception("[%s] production step failed", session.username)
        repeat = False
    if getattr(session, attr, None) is not task:
        return
    # A truthy payment result alone does not request another cycle.
    if repeat is True and (task.count is None or task.cycle_index + 1 < task.count):
        task.cycle_index += 1
        task.elapsed = 0
    else:
        setattr(session, attr, None)
