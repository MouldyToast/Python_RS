"""Timing shared by scenery swings and interruptible fishing casts."""

from collections.abc import Callable
from dataclasses import dataclass

from api.player_output.output import _play_player_anim
from api.player_output.ui_api import mes
from api.skills.gathering_tools import ResolvedTool
from engine.interact.interaction_state import InteractionState

ANIM_CYCLE = 4


@dataclass(slots=True)
class _Cast:
    action_delay: int = 0
    skill_anim_delay: int = 0


def gathering_attempt(session, interaction: InteractionState, tick: int, tool: ResolvedTool,
                      message: str, *, cycle: int, on_tick: Callable[[bool], bool]) -> None:
    """Open or advance a gathering cycle after the live requirements pass.

    Only casts own interruptible action_state. Scenery shares the combat
    clock and restarts a missed swing. A late cast gets one roll, never a
    backlog. on_tick runs on every subsequent pass so tree time can advance
    even between rolls. It returns whether the target can be used again.
    """
    if interaction is None or session.interaction is not interaction:
        return

    casting = interaction.kind == "npc"
    if casting:
        opening = interaction.action_state is None
        if opening:
            interaction.action_state = _Cast()
        clock = interaction.action_state
    else:
        clock = session.combat
        opening = clock.action_delay < tick

    if opening:
        clock.action_delay = tick + cycle
    roll_due = tick >= clock.action_delay
    if opening or clock.skill_anim_delay <= tick:
        if roll_due:
            clock.skill_anim_delay = tick + 1
        else:
            clock.skill_anim_delay = tick + ANIM_CYCLE
            _play_player_anim(session, session.combat, tool.anim, prio=0)

    if session.interaction is not interaction:
        return
    if opening:
        mes(session, message)
    else:
        # Casts have a fixed period. A swing chooses its next delay after
        # rolling success, because fast pickaxes draw from that same RNG.
        if casting and roll_due:
            clock.action_delay = tick + cycle
        if not on_tick(roll_due):
            return

    if session.interaction is interaction:
        interaction.keep_alive()
