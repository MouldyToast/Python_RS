"""Multiple scripts may observe the same player progress event."""
from functools import wraps

from api.player.events.player_progress_events import PlayerAreaEvents, PlayerLevelEvents
from api.script.script_event_extensions import on_event
from engine.plugin.scripts.script_context import ScriptContext


def on_player_level_up(context: ScriptContext, action) -> None:
    on_event(context, PlayerLevelEvents.Advanced, action)


def on_player_combat_level_up(context: ScriptContext, action) -> None:
    on_event(context, PlayerLevelEvents.CombatAdvanced, action)


def on_player_stat_changed(context: ScriptContext, action) -> None:
    on_event(context, PlayerLevelEvents.StatChanged, action)


def _in_area(area: int, action):
    # Preserve script ownership when removing the filtered subscription.
    @wraps(action)
    def observe(event):
        if event.area == area:
            action(event)

    return observe


def on_player_area_entered(context: ScriptContext, area: int, action) -> None:
    on_event(context, PlayerAreaEvents.Entered, _in_area(area, action))


def on_player_area_exited(context: ScriptContext, area: int, action) -> None:
    on_event(context, PlayerAreaEvents.Exited, _in_area(area, action))
