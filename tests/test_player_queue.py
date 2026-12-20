from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from engine.game.player_queue import (
    clear_timer, delay, is_delayed, process_queues, process_timers, queue_action, set_timer,
)
from engine.process.player_logout_process import PlayerLogoutProcess


class PlayerQueueTests(TestCase):
    def setUp(self):
        self.player = SimpleNamespace(logged_in=True)
        self.events = []

    def record(self, name):
        return lambda _: self.events.append(name)

    def tick(self):
        process_queues(self.player)
        self.events.append("player_tick")
        process_timers(self.player)

    def test_queue_and_timer_callbacks_start_new_work_on_next_tick(self):
        def queued(player):
            self.events.append("queue")
            queue_action(player, 1, self.record("next queue"))
            set_timer(player, "new", 1, self.record("new"))

        def expired(player):
            self.events.append("timer")
            set_timer(player, "same", 1, self.record("restart"))
            queue_action(player, 1, self.record("from timer"))

        delay(self.player, 3)
        set_timer(self.player, "same", 1, expired)
        queue_action(self.player, 1, queued)
        self.tick()
        self.assertTrue(is_delayed(self.player))
        self.assertEqual(self.events, ["queue", "player_tick", "timer"])
        self.events.clear()
        self.tick()
        self.assertEqual(self.events, ["next queue", "from timer", "player_tick", "new", "restart"])
        self.events.clear()
        self.tick()
        self.assertFalse(is_delayed(self.player))
        self.assertEqual(self.events, ["player_tick"])

    def test_due_timer_can_cancel_and_replace_other_due_timers(self):
        def first(player):
            clear_timer(player, "cancel")
            set_timer(player, "replace", 2, self.record("replacement"))

        set_timer(self.player, "first", 1, first)
        for key in ("cancel", "replace", "independent"):
            set_timer(self.player, key, 1, self.record(key))
        self.tick()
        self.tick()
        self.assertEqual(self.events, ["player_tick", "independent", "player_tick"])
        self.tick()
        self.assertEqual(self.events[-1], "replacement")

    def test_invalid_restart_preserves_existing_timer(self):
        set_timer(self.player, "test", 1, self.record("original"))
        for ticks in (0, -1, 1.5):
            with self.subTest(ticks=ticks), self.assertRaises(ValueError):
                set_timer(self.player, "test", ticks, self.record("invalid"))
        self.tick()
        self.assertEqual(self.events, ["player_tick", "original"])

    def test_logout_during_timer_dispatch_clears_due_and_future_timers(self):
        logout = PlayerLogoutProcess({}, Mock())
        set_timer(self.player, "logout", 1, logout.queue_logout)
        set_timer(self.player, "ready", 1, self.record("ready"))
        set_timer(self.player, "later", 2, self.record("later"))
        self.tick()
        self.tick()
        self.assertFalse(self.player.logged_in)
        self.assertEqual(self.events, ["player_tick", "player_tick"])
