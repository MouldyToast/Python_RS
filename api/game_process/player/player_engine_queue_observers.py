"""Publish player progress to listeners before a protected queue script runs."""
from api.player.events.player_progress_events import PlayerAreaEvents, PlayerLevelEvents
from api.player.player import Player
from api.player.stat.player_stat_extensions import stat_base
from engine.events.event_bus import EventBus
from engine.game.queue.engine_queue_list import EngineQueueList
from engine.game.queue.engine_queue_type import EngineQueueType


def observe_engine_queue(bus: EventBus, player: Player, queue: EngineQueueList.Queue) -> None:
    if queue.type == EngineQueueType.AdvanceStat:
        def advanced():
            advance = queue.args
            level = stat_base(player, advance.stat)
            return PlayerLevelEvents.Advanced(player, advance.stat, advance.previous_level, level)

        bus.publish_if_heard(PlayerLevelEvents.Advanced, advanced)
    elif queue.type == EngineQueueType.AdvanceCombat:
        bus.publish_if_heard(PlayerLevelEvents.CombatAdvanced,
                             lambda: PlayerLevelEvents.CombatAdvanced(player, queue.args))
    elif queue.type == EngineQueueType.ChangeStat:
        bus.publish_if_heard(PlayerLevelEvents.StatChanged,
                             lambda: PlayerLevelEvents.StatChanged(player, queue.args))
    elif queue.type == EngineQueueType.Area:
        bus.publish_if_heard(PlayerAreaEvents.Entered, lambda: PlayerAreaEvents.Entered(player, queue.label))
    elif queue.type == EngineQueueType.AreaExit:
        bus.publish_if_heard(PlayerAreaEvents.Exited, lambda: PlayerAreaEvents.Exited(player, queue.label))
