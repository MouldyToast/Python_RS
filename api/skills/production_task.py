"""
api/skills/production_task.py — mutual-exclusion for production skills.
 
Every skill that owns a per-session task attribute (cooking_task,
smithing_task, _fm_task, ...) registers it once at startup.  When any
skill starts work, it calls cancel_others(session, keep=...) and every
OTHER registered task is cleared — no skill ever names another skill's
attribute.
 
Adding a new skill: register + cancel_others.  Zero patches to
existing skills.  O(1) maintenance instead of O(n²).
"""
 
_TASK_ATTRS: list[str] = []
 
 
def register(attr: str):
    """Called once per skill at startup. Idempotent."""
    if attr not in _TASK_ATTRS:
        _TASK_ATTRS.append(attr)
 
 
def cancel_others(session, keep: str = ""):
    """Interrupt gathering and clear registered production tasks except *keep*."""
    from engine.interact.interaction_state import cancel_interaction_action
    cancel_interaction_action(session)
    for attr in _TASK_ATTRS:
        if attr != keep and getattr(session, attr, None) is not None:
            setattr(session, attr, None)
 
 
# ════════════════════════════════════════════════════════════════
# Shared production-loop tick
#
# Replaces the 15-line _production_tick duplicated across cooking,
# smithing, crafting, fletching, and cooking_combo. Each skill's
# handler reduces to:
#
#     def _production_tick(self, session=None, **_):
#         from api.skills.production_task import tick
#         tick(session, "cooking_task")
#
# The task object is duck-typed.
#   Required:  t, cycle, step, done, count, anchor
#   Optional:  anim, sound, gfx, guard,
#              anim2/anim3 + anim2_tick/anim3_tick (cannonball)
#
# The material guard is the fix for the n+1 animation bug. It sits
# right next to the anchor (movement) check — same level, same
# concept: "should I still be doing this?" If the guard returns
# False, the task ends before the animation plays.
# ════════════════════════════════════════════════════════════════

import logging

_log = logging.getLogger("rsprox.skills")


def tick(session, task_attr):
    """Drive one tick of a production loop.

    Called every player_tick by each production skill.  Handles the
    anchor check, material guard, animation dispatch, step execution,
    and re-arm / clear logic that was previously copy-pasted across
    five skill files.
    """
    task = getattr(session, task_attr, None)
    if task is None:
        return

    # ── universal gate 1: movement cancels ──────────────────
    anchor = getattr(task, 'anchor', None)
    if anchor is not None and (session.cur_x, session.cur_z) != anchor:
        setattr(session, task_attr, None)
        return

    task.t += 1

    # ── cycle start: guard + animation ──────────────────────
    if task.t == 1:
        # Universal gate 2: material guard — prevents the n+1
        # ghost animation.  Each task sets guard= to a lightweight
        # inv check (same idea as the anchor check for movement).
        guard = getattr(task, 'guard', None)
        if guard is not None and not guard(session):
            setattr(session, task_attr, None)
            return

        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        anim = getattr(task, 'anim', None)
        if anim is not None and anim > 0:
            _play_player_anim(session, session.combat, anim, prio=0)
        sound = getattr(task, 'sound', None)
        if sound is not None:
            _synth_sound(session, sound)
        gfx = getattr(task, 'gfx', None)
        if gfx is not None:
            from api.player_output.output import _send_player_spotanim
            _send_player_spotanim(session, gfx)

    # ── mid-cycle animations (smithing cannonball) ──────────
    anim2 = getattr(task, 'anim2', None)
    if anim2 is not None and task.t == getattr(task, 'anim2_tick', 0):
        from api.player_output.output import _play_player_anim
        _play_player_anim(session, session.combat, anim2, prio=0)
    anim3 = getattr(task, 'anim3', None)
    if anim3 is not None and task.t == getattr(task, 'anim3_tick', 0):
        from api.player_output.output import _play_player_anim
        _play_player_anim(session, session.combat, anim3, prio=0)

    # ── cycle end: produce + re-arm ─────────────────────────
    if task.t >= task.cycle:
        ok = False
        try:
            ok = task.step(session)
        except Exception:
            _log.exception(
                f"[{session.username}] production step failed")
        task.done += 1
        if not ok or task.done >= task.count:
            setattr(session, task_attr, None)
        else:
            task.t = 0
