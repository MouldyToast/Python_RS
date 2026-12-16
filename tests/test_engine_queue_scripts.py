from functools import partial
import sys
from types import SimpleNamespace
from unittest import TestCase

from api.player.events.engine_queue_events import EngineQueueEvents
from api.player.events.player_progress_events import PlayerAreaEvents, PlayerLevelEvents
from api.player.player import Player
from api.script.engine_queue_script_event_extensions import on_area, on_area_exit
from api.script.player_script_event_extensions import (
    on_player_area_entered, on_player_area_exited, on_player_combat_level_up,
    on_player_level_up, on_player_stat_changed,
)
from api.script_advanced.engine_queue_script_event_extensions import (
    on_advance_combat, on_advance_stat, on_change_stat, on_mapzone, on_mapzone_exit,
    on_zone, on_zone_exit,
)
from api.stats.stats import STAT_ATTACK, STAT_PRAYER
from engine.events.event_bus import EventBus
from engine.game.queue.engine_queue_cache import EngineQueueCache
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_key import ZoneKey
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.scripts.script_context import ScriptContext
from server.shared.loader.plugin_script_loader import PluginScriptLoader
from tests.test_event_bus import graph


class EngineQueueScriptTests(TestCase):
    def test_loader_registers_supported_keys_in_one_world_and_releases_the_owner(self):
        first, second = graph(), graph()
        square = MapSquareKey.from_coords(50, 52)
        zone = ZoneKey.from_zone(403, 405, 2)

        class Probe(PluginScript):
            def startup(self, context):
                on_area(context, 7, self.handle)
                on_area_exit(context, 7, self.handle)
                on_mapzone(context, square, self.handle)
                on_mapzone_exit(context, square, self.handle)
                on_zone(context, zone, self.handle)
                on_zone_exit(context, zone, self.handle)
                on_change_stat(context, self.handle)
                on_change_stat(context, self.handle, stat=STAT_ATTACK)
                on_advance_stat(context, self.handle)
                on_advance_stat(context, self.handle, stat=STAT_ATTACK)
                on_advance_combat(context, self.handle)

            def handle(self, access, event):
                pass

        scan = SimpleNamespace(implementations=lambda base: (Probe,))
        self.assertEqual(PluginScriptLoader.start(scan, first, None), 1)
        bus, cache = first.get(EventBus), first.get(EngineQueueCache)
        player = Player()
        player.engine_queue_area(7)
        player.engine_queue_area_exit(7)
        player.engine_queue_mapzone(square)
        player.engine_queue_mapzone_exit(square)
        player.engine_queue_zone(zone)
        player.engine_queue_zone_exit(zone)
        player.engine_queue_change_stat(STAT_ATTACK)
        player.engine_queue_advance_stat(STAT_ATTACK, 1)
        player.engine_queue_change_stat(STAT_PRAYER)
        player.engine_queue_advance_stat(STAT_PRAYER, 1)
        player.engine_queue_advance_combat(42)
        for queue in player.engine_queue_list.iterator():
            with self.subTest(queue=queue):
                key = EventBus.compose_long_key(queue.label, queue.type)
                labelled = (queue.type != EngineQueueType.AdvanceCombat
                            and not (queue.type in (EngineQueueType.ChangeStat, EngineQueueType.AdvanceStat)
                                     and queue.label == STAT_PRAYER))
                default = queue.type in (EngineQueueType.ChangeStat, EngineQueueType.AdvanceStat,
                                         EngineQueueType.AdvanceCombat)
                self.assertEqual(cache.has_label_script(queue), labelled)
                self.assertEqual(bus.contains(EngineQueueEvents.Labelled, key), labelled)
                self.assertEqual(cache.has_default_script(queue), default)
                self.assertEqual(bus.contains(EngineQueueEvents.Default, queue.type), default)
                self.assertFalse(second.get(EngineQueueCache).has_label_script(queue))
                self.assertFalse(second.get(EngineQueueCache).has_default_script(queue))
        self.assertEqual(len(second.get(EventBus).suspend), 0)
        owner = sys.modules[__name__]
        self.assertEqual(bus.remove_by_loader(owner), 11)
        self.assertEqual(cache.remove_by_loader(owner), 11)
        self.assertEqual(len(bus.suspend), 0)
        self.assertEqual(PluginScriptLoader.start(scan, first, None), 1)
        self.assertEqual(len(bus.suspend), 11)

    def test_conflicting_suspend_handler_cannot_leave_a_false_cache_flag(self):
        context = graph().get(ScriptContext)
        bus = context.event_bus
        kind = EngineQueueType.Zone
        zone = ZoneKey.from_zone(0, 0, 0)
        key = EventBus.compose_long_key(zone.packed, kind)
        bus.subscribe_suspend(EngineQueueEvents.Labelled, key, self.fail)
        with self.assertRaises(ValueError):
            on_zone(context, zone, self.fail)
        self.assertFalse(context.engine_queue_cache.has_script(kind, zone.packed))
        bus.subscribe_suspend(EngineQueueEvents.Default, EngineQueueType.ChangeStat, self.fail)
        with self.assertRaises(ValueError):
            on_change_stat(context, self.fail)
        self.assertFalse(context.engine_queue_cache.has_script(EngineQueueType.ChangeStat))

    def test_progress_observers_share_keys_filter_areas_and_unload_with_the_script(self):
        context = graph().get(ScriptContext)
        player = Player()
        seen = []

        def record(event):
            seen.append(event)

        on_player_level_up(context, record)
        on_player_stat_changed(context, record)
        on_player_combat_level_up(context, record)
        on_player_area_entered(context, 0, partial(record))
        on_player_area_entered(context, 0, record)
        on_player_area_exited(context, 1, record)
        on_area(context, 0, lambda access, event: self.fail("unexpected protected dispatch"))
        events = [
            PlayerLevelEvents.Advanced(player, STAT_ATTACK, 1, 4),
            PlayerLevelEvents.StatChanged(player, STAT_ATTACK),
            PlayerLevelEvents.CombatAdvanced(player, 5),
            PlayerAreaEvents.Entered(player, 0),
            PlayerAreaEvents.Exited(player, 1),
        ]
        for event in events:
            context.event_bus.publish(event)
        context.event_bus.publish(PlayerAreaEvents.Entered(player, 1))
        context.event_bus.publish(PlayerAreaEvents.Exited(player, 0))
        self.assertEqual(seen, events[:4] + events[3:])
        self.assertEqual(context.event_bus.remove_by_loader(sys.modules[__name__]), 7)
        self.assertEqual(context.engine_queue_cache.remove_by_loader(sys.modules[__name__]), 1)
