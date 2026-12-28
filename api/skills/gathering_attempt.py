"""Player swing deadlines and gathering animation refreshes."""

from api.player_output.output import _play_player_anim
from api.player_output.ui_api import mes
from api.skills.gathering_tools import ResolvedTool
from engine.interact.interaction_state import InteractionState

ANIM_CYCLE = 4
FIRST_SWING = 3
CHOP_CYCLE = 4


def gathering_anim(player, tick: int, tool: ResolvedTool, *, start=False):
    """A cast starts immediately. Refresh only on an eligible skill pass."""
    if start or player.skill_anim_delay <= tick:
        player.skill_anim_delay = tick + ANIM_CYCLE
        _play_player_anim(player, player.combat, tool.anim, prio=0)


def arm_swing(player, interaction: InteractionState, tick: int) -> bool:
    """The first operation arms both clocks and retries before swinging."""
    if interaction is None or player.interaction is not interaction:
        return False
    if not interaction.swing_started and player.action_delay < tick:
        player.action_delay = player.skill_anim_delay = tick + FIRST_SWING
        interaction.keep_alive()
        return False
    return True


def swing_due(player, interaction: InteractionState, tick: int, tool: ResolvedTool,
              message: str, *, pick_delay: int | None = None) -> bool:
    """Play the opening swing once, then refresh even on a roll tick."""
    if not interaction.swing_started:
        interaction.swing_started = True
        if player.skill_anim_delay > tick:
            _play_player_anim(player, player.combat, tool.anim, prio=0)
        mes(player, message)
    gathering_anim(player, tick, tool)

    if player.interaction is not interaction:
        return False
    due = player.action_delay == tick
    if pick_delay is not None:
        if player.action_delay <= tick:
            player.action_delay = tick + pick_delay
    elif player.action_delay < tick:
        # Trees arm on the pass AFTER a roll. That pass counts towards the cycle.
        player.action_delay = tick + CHOP_CYCLE - 1
    return due
