"""OpenRune PlayerQueueList categories, mutation and modal movement gating."""
from unittest import TestCase

from api.player.player import Player
from api.player_output.ui_api import MAINMODAL, if_close
from engine.game.queue.queue_category import QueueCategory
from game_server import PlayerSession
from net.interface_codecs import pack_combined
from tests.movement_fixture import movement_processor


class PlayerQueueTests(TestCase):
    def test_classification_counts_and_clear_are_per_player(self):
        player = Player()
        other = Player()
        self.assertIsNone(player.queue_list.iterator())
        enqueue = (player.soft_queue, player.queue, player.weak_queue, player.strong_queue,
                   player.long_queue_accelerate, player.long_queue_discard)
        for index, method in enumerate(enqueue):
            with self.assertRaises(ValueError):
                method(12, 0)
            method(12, index + 1, index)
        self.assertEqual([category.id for category in QueueCategory], list(range(6)))
        normal, weak = player.queue_list, player.weak_queue_list
        self.assertEqual((normal.size, weak.size, normal.strong_queues), (5, 1, 1))
        self.assertEqual([(q.category, q.remaining_cycles, q.args, q.processed_cycle)
                          for q in normal.iterator()], [(i, i + 1, i, -1) for i in (0, 1, 3, 4, 5)])
        self.assertIn(12, weak)
        self.assertNotIn(2, weak)
        self.assertIn(QueueCategory.Weak, weak)
        self.assertNotIn(QueueCategory.Weak, normal)
        self.assertTrue(other.queue_list.is_empty and other.weak_queue_list.is_empty)
        for name in ("queue_list", "weak_queue_list"):
            self.assertNotIn(name, player.to_save_dict())
        player.clear_weak_queue(12)
        self.assertTrue(weak.is_empty)
        player.strong_queue(18, 1)
        self.assertEqual(normal.count(12), 5)
        self.assertEqual(normal.remove_all(12), 5)
        self.assertEqual((normal.size, normal.strong_queues), (1, 1))
        player.clear_queue(18)
        self.assertEqual((normal.size, normal.strong_queues), (0, 0))

    def test_append_after_first_or_last_hit_and_iterator_cleanup(self):
        # PlayerQueueProcessorTest uses queue.hit=16 and queue.death=18.
        for fatal in (1, 2):
            p = Player()
            p.queue(16, 1, 1)
            p.queue(16, 1, 2)
            iterator = p.queue_list.iterator()
            observed = []
            for q in iterator:
                observed.append(q.id)
                iterator.remove()
                if q.args == fatal:
                    p.strong_queue(18, 1)
            self.assertEqual(observed, [16, 16, 18] if fatal == 1 else [16, 16])
            self.assertEqual(p.queue_list.strong_queues, fatal - 1)
            p.queue(12, 2)
            self.assertIs(iterator, p.queue_list.iterator())
            self.assertTrue(iterator.has_next())
            p.queue_list.clear()
            self.assertFalse(iterator.has_next())
            with self.assertRaises(RuntimeError):
                iterator.remove()

    def test_same_modal_and_work_halt_only_new_or_stationary_interactions(self):
        movement = movement_processor()
        for enqueue in (lambda p: p.strong_queue(12, 1), lambda p: p.weak_queue(12, 1),
                        lambda p: p.engine_queue_area(1)):
            p = PlayerSession("walker", 1, None, None, None, None)
            p.current_map_clock = p.processed_map_clock = 10
            p.forced_route = True
            start = p.coords
            p.walk(start.translate_x(3))
            p.ui.mount(pack_combined(*MAINMODAL), 12, overlay=False)
            self.assertTrue(p.can_process_movement)
            enqueue(p.player)
            p.interaction = object()
            movement.process(p)
            self.assertEqual(p.coords, start)
            self.assertFalse(p.can_process_movement)
            p.last_movement = 9
            p.interaction = None
            self.assertFalse(p.can_process_movement)
            p.interaction = object()
            self.assertTrue(p.can_process_movement)
            movement.process(p)
            self.assertEqual(p.coords, start.translate_x(1))
            self.assertEqual(p.last_movement, 10)
            p.processed_map_clock = 12
            self.assertFalse(p.can_process_movement)
            p.ui.remove(pack_combined(*MAINMODAL))
            self.assertTrue(p.can_process_movement)

    def test_if_close_clears_only_weak_queue(self):
        p = Player()
        p.weak_queue(12, 1)
        p.queue(12, 1)
        p.engine_queue_area(1)
        if_close(p)
        self.assertEqual((p.weak_queue_list.size, p.queue_list.size, p.engine_queue_list.size), (0, 1, 1))
