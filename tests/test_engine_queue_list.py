import gc
import weakref
from unittest import TestCase

from api.player.player import Player
from api.registry.player.player_registry import PlayerRegistry
from api.stats.stats import STAT_ATTACK
from engine.game.player_queue import process_queues, queue_action
from engine.game.queue.engine_queue_list import EngineQueueList
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.game.stat.stat_advance import StatAdvance
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_key import ZoneKey
from tests.test_zone_player_map import world


class EngineQueueListTests(TestCase):
    def test_player_producers_retain_order_arguments_and_labels_without_saving(self):
        player = Player()
        original = player.to_save_dict()
        square = MapSquareKey.from_coords(50, 51)
        zone = ZoneKey.from_zone(403, 404, 3)
        player.engine_queue_mapzone_exit(square)
        player.engine_queue_mapzone(square)
        player.engine_queue_zone_exit(zone)
        player.engine_queue_zone(zone)
        player.engine_queue_area_exit(9)
        player.engine_queue_area(7)
        player.engine_queue_change_stat(STAT_ATTACK)
        player.engine_queue_advance_stat(STAT_ATTACK, 17)
        player.engine_queue_advance_combat(42)
        queues = player.engine_queue_list
        self.assertEqual(queues.size, 9)
        self.assertTrue(queues.is_not_empty)
        items = list(queues.iterator())
        self.assertEqual([(q.type, q.args, q.label) for q in items], [
            (4, square, square.id), (3, square, square.id),
            (6, zone, zone.packed), (5, zone, zone.packed),
            (8, None, 9), (7, None, 7), (1, STAT_ATTACK, 0),
            (2, StatAdvance(STAT_ATTACK, 17), 0), (9, 42, 42),
        ])
        self.assertIs(items[0].args, square)
        self.assertIs(items[2].args, zone)
        self.assertEqual(player.to_save_dict(), original)

    def test_removing_head_middle_tail_and_last_preserves_links(self):
        player = Player()
        queues = player.engine_queue_list
        self.assertIsNone(queues.iterator())
        for label in range(5):
            player.engine_queue_area(label)
        it = queues.iterator()
        with self.assertRaises(RuntimeError):
            it.remove()
        for queue in it:
            if queue.label % 2 == 0:
                it.remove()
        self.assertFalse(it.has_next())
        with self.assertRaises(StopIteration):
            next(it)
        player.engine_queue_area(5)
        self.assertEqual(queues.size, 3)
        self.assertEqual([q.label for q in queues.iterator()], [1, 3, 5])
        for queue in queues.iterator():
            it.remove()
        it.clean_up()
        self.assertTrue(queues.is_empty)
        self.assertIsNone(queues.iterator())
        player.engine_queue_area(6)
        self.assertEqual(next(queues.iterator()).label, 6)

    def test_append_after_removal_requires_a_saved_successor_to_run_this_pass(self):
        for labels in ([1], [1, 2]):
            with self.subTest(labels=labels):
                player = Player()
                for label in labels:
                    player.engine_queue_area(label)
                queues = player.engine_queue_list
                it = queues.iterator()
                self.assertEqual(next(it).label, 1)
                it.remove()
                player.engine_queue_area(3)
                self.assertEqual([q.label for q in it], [2, 3] if len(labels) == 2 else [])
                it.clean_up()
                self.assertEqual([q.label for q in queues.iterator()], [*labels[1:], 3])

    def test_clear_and_reset_invalidate_current_and_release_pending_arguments(self):
        queues = EngineQueueList()
        arg = Player()
        ref = weakref.ref(arg)
        queues.add(EngineQueueType.ChangeStat, arg, 1)
        queues.add(EngineQueueType.Area, None, 2)
        it = queues.iterator()
        self.assertIs(next(it).args, arg)
        self.assertIs(queues.iterator(), it)
        with self.assertRaises(RuntimeError):
            it.remove()
        next(it)
        queues.clear()
        del arg
        gc.collect()
        self.assertIsNone(ref())
        self.assertFalse(it.has_next())
        with self.assertRaises(RuntimeError):
            it.remove()
        self.assertIsNone(queues.iterator())
        queues.add(EngineQueueType.Area, None, 3)
        self.assertIs(queues.iterator(), it)
        self.assertEqual(next(it).label, 3)
        it.clean_up()
        self.assertFalse(it.has_next())
        with self.assertRaises(RuntimeError):
            it.remove()
        self.assertEqual(queues.size, 1)

    def test_world_slots_and_gameplay_callbacks_do_not_share_player_work(self):
        first, second = world().get(PlayerRegistry), world().get(PlayerRegistry)
        a, b, other = Player(), Player(), Player()
        for registry, player in ((first, a), (first, b), (second, other)):
            player.slot_id = player.uuid = registry.next_free_slot()
            registry.add(player)
        self.assertEqual(a.slot_id, other.slot_id)
        a.engine_queue_area(1)
        seen = []
        queue_action(a, 1, seen.append)
        process_queues(a)
        self.assertEqual(seen, [a])
        self.assertEqual(first.player_list[a.slot_id].engine_queue_list.size, 1)
        self.assertTrue(first.player_list[b.slot_id].engine_queue_list.is_empty)
        self.assertTrue(second.player_list[a.slot_id].engine_queue_list.is_empty)
