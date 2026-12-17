import logging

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


def tick(session, task_attr):
    task = getattr(session, task_attr, None)
    if task is None:
        return

    anchor = getattr(task, 'anchor', None)
    if anchor is not None and (session.cur_x, session.cur_z) != anchor:
        setattr(session, task_attr, None)
        return

    task.t += 1

    if task.t == 1:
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

    anim2 = getattr(task, 'anim2', None)
    if anim2 is not None and task.t == getattr(task, 'anim2_tick', 0):
        from api.player_output.output import _play_player_anim
        _play_player_anim(session, session.combat, anim2, prio=0)
    anim3 = getattr(task, 'anim3', None)
    if anim3 is not None and task.t == getattr(task, 'anim3_tick', 0):
        from api.player_output.output import _play_player_anim
        _play_player_anim(session, session.combat, anim3, prio=0)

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
