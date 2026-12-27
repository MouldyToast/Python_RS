"""Run a TSPS obstacle on the existing movement and forced-walk clock."""

from engine.game.movement import action_position, run_movement


def run(player, duration, start, on_finish=None, *, render=None, position_of=action_position):
    state = player.player_info_state
    previous = state.bas_override
    active = previous

    def begin(p):
        nonlocal active
        if render is not None:
            state.set_bas_override(render)
        try:
            return start(p)
        finally:
            active = state.bas_override

    def release(p, completed):
        if active is not previous and state.bas_override is active:
            state.set_bas_override(previous)
        if on_finish is not None:
            on_finish(p, completed)

    return run_movement(player, duration, begin, release, position_of=position_of, release_animation=True)
