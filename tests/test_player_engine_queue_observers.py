from unittest import TestCase
from unittest.mock import Mock, patch

from api.game_process.player.player_engine_queue_observers import observe_engine_queue
from api.player.events.player_progress_events import PlayerAreaEvents, PlayerLevelEvents
from api.player.player import Player
from api.script.player_script_event_extensions import (
    on_player_area_entered, on_player_area_exited, on_player_combat_level_up,
    on_player_level_up, on_player_stat_changed,
)
from api.stats.stats import STAT_ATTACK
from engine.game.entity.player.player_event import PlayerEvent
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_key import ZoneKey
from engine.plugin.scripts.script_context import ScriptContext
from tests.test_event_bus import graph


class PlayerEngineQueueObserversTests(TestCase):
    def setUp(self):
        self.context = graph().get(ScriptContext)
        self.player = Player()

    def test_stat_advance_reads_base_at_observation_time_and_fans_out_once(self):
        seen = []
        player = self.player
        on_player_level_up(self.context, seen.append)
        on_player_level_up(self.context, seen.append)
        player.engine_queue_advance_stat(STAT_ATTACK, 1)
        player.stat_map.set_base_level(STAT_ATTACK, 12)
        player.stat_map.set_current_level(STAT_ATTACK, 16)
        event = next(player.engine_queue_list.iterator())
        observe_engine_queue(self.context.event_bus, player, event)
        self.assertEqual(seen, [PlayerLevelEvents.Advanced(player, STAT_ATTACK, 1, 12)] * 2)
        self.assertIs(seen[0], seen[1])
        self.assertIsInstance(seen[0], PlayerEvent)
        self.assertIs(seen[0].player, player)

    def test_progress_without_protected_scripts_is_ordered_and_isolated(self):
        seen = []
        other = graph().get(ScriptContext)
        on_player_stat_changed(self.context, seen.append)
        on_player_combat_level_up(self.context, seen.append)
        on_player_area_exited(self.context, 9, seen.append)
        on_player_area_entered(self.context, 7, seen.append)
        on_player_area_entered(other, 7, self.fail)
        player = self.player
        player.engine_queue_area_exit(9)
        player.engine_queue_area(7)
        player.engine_queue_change_stat(STAT_ATTACK)
        player.engine_queue_advance_combat(42)
        player.engine_queue_zone(ZoneKey.from_coords(player.coords))
        player.engine_queue_mapzone(MapSquareKey.from_coord_grid(player.coords))
        self.assertEqual(len(self.context.event_bus.suspend), 0)
        for queue in player.engine_queue_list.iterator():
            observe_engine_queue(self.context.event_bus, player, queue)
        self.assertEqual(seen, [
            PlayerAreaEvents.Exited(player, 9), PlayerAreaEvents.Entered(player, 7),
            PlayerLevelEvents.StatChanged(player, STAT_ATTACK),
            PlayerLevelEvents.CombatAdvanced(player, 42),
        ])
        self.assertEqual(player.engine_queue_list.size, 6)

    def test_unheard_events_skip_stat_lookup_and_map_exits_have_no_observers(self):
        player = self.player
        player.engine_queue_advance_stat(STAT_ATTACK, 0)
        player.engine_queue_area(7)
        player.engine_queue_zone_exit(ZoneKey.from_coords(player.coords))
        player.engine_queue_mapzone_exit(MapSquareKey.from_coord_grid(player.coords))
        bus = self.context.event_bus
        with (patch.object(player.stat_map, "get_base_level") as lookup,
              patch.object(bus, "publish", Mock()) as publish,
              patch.object(bus, "publish_if_heard", wraps=bus.publish_if_heard) as heard):
            for queue in player.engine_queue_list.iterator():
                observe_engine_queue(bus, player, queue)
            lookup.assert_not_called()
            publish.assert_not_called()
            self.assertEqual(heard.call_count, 2)
