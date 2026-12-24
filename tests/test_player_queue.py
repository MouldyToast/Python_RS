import asyncio
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from engine.game.movement import force_walk, run_movement
from engine.game.player_queue import (
    advance_recurring_timers, cancel_action, clear_timer, clear_weak_actions, delay, has_action,
    is_delayed, process_queues, weak_queue,
    process_tick_actions, process_timers, queue_action, queue_at_tick, set_timer,
)
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net.player_session import PlayerSession


class PlayerQueueTests(TestCase):
    def setUp(self):
        self.player = SimpleNamespace(logged_in=True)
        self.events = []

    def record(self, name):
        return lambda _: self.events.append(name)

    def tick(self):
        advance_recurring_timers(self.player)
        process_queues(self.player)
        self.events.append("player_tick")
        process_timers(self.player)

    def test_weak_continuations_count_the_dispatch_pass_once(self):
        # Pinned PlayerWeakQueueTimingTest: gaps are delay - 1.
        for cycles in (1, 3, 5):
            with self.subTest(cycles=cycles):
                fired = []

                def repeat(player):
                    self.assertFalse(has_action(player, "repeat"))
                    fired.append(tick)
                    if len(fired) < 3:
                        return cycles

                weak_queue(self.player, "other", 10, self.record("other"))
                weak_queue(self.player, "repeat", 1, repeat)
                queue_action(self.player, 1, self.record("regular"))
                for tick in range(10):
                    process_queues(self.player)
                    self.assertEqual(has_action(self.player, "other"), tick < 9)
                self.assertEqual(fired, [0, cycles - 1, 2 * (cycles - 1)])
                self.assertEqual(self.events, ["regular", "other"])
                self.events.clear()

    def test_weak_actions_wait_for_modal_access_and_observe_replacement(self):
        self.player.ui = SimpleNamespace(modals={1})

        def replace(player):
            self.events.append("first")
            weak_queue(player, "next", 2, self.record("new"))

        weak_queue(self.player, "first", 2, replace)
        weak_queue(self.player, "next", 2, self.record("stale"))
        queue_action(self.player, 2, self.record("regular"))
        for _ in range(3):
            process_queues(self.player)
        self.assertEqual(self.events, ["regular"])
        self.player.ui.modals.clear()
        process_queues(self.player)
        self.assertEqual(self.events, ["regular", "first"])
        process_queues(self.player)
        self.assertEqual(self.events, ["regular", "first", "new"])

    def test_weak_clear_and_failure_leave_ordinary_work_alone(self):
        def fail(player):
            clear_weak_actions(player)
            raise ValueError("interrupted")

        weak_queue(self.player, "broken", 1, fail)
        weak_queue(self.player, "stale", 1, self.record("stale"))
        queue_action(self.player, 2, self.record("ordinary"))
        with self.assertLogs("rsprox.player_queue", level="ERROR"):
            process_queues(self.player)
        process_queues(self.player)
        self.assertEqual(self.events, ["ordinary"])
        self.assertFalse(self.player._action_queue)

    def test_walk_protection_does_not_require_a_finish_callback(self):
        self.player.cur_x, self.player.cur_z, self.player.cur_level = 1, 2, 0
        run_movement(self.player, 3, lambda player: force_walk(player, 2, 2))
        self.assertTrue(is_delayed(self.player))
        self.assertEqual(self.player._forced_walk.minimum_ticks, 3)

    def test_nested_movement_on_final_tick_runs_before_finish(self):
        self.player.cur_x, self.player.cur_z, self.player.cur_level = 1, 2, 0

        def landing():
            yield 1
            self.events.append("turn")
            self.events.append("land")

        def start(player):
            yield 1
            yield from landing()

        run_movement(self.player, 2, start, lambda p, arrived: self.events.append(arrived))
        self.tick()
        self.tick()
        self.assertEqual(self.events, ["player_tick", "turn", "land", True, "player_tick"])
        self.assertFalse(is_delayed(self.player))

    def test_replacement_revokes_ready_steps_without_dropping_unrelated_work(self):
        def replace(player):
            run_movement(player, 1, self.record("replacement"),
                         lambda p, arrived: self.events.append(("new", arrived)))

        def original(player):
            try:
                yield 1
                self.events.append("stale")
            finally:
                self.events.append("cleanup")

        queue_action(self.player, 1, replace)
        run_movement(self.player, 1, original,
                     lambda p, arrived: self.events.append(("old", arrived)))
        queue_action(self.player, 1, self.record("other"))
        self.tick()
        self.assertTrue(is_delayed(self.player))
        self.tick()
        self.assertEqual(self.events, ["cleanup", ("old", False), "replacement", "other", "player_tick",
                                       ("new", True), "player_tick"])
        self.assertFalse(is_delayed(self.player))

    def test_failed_step_releases_protection_and_skips_finish_reward(self):
        def fail(player):
            yield 1
            raise ValueError("invalid landing")

        finish = Mock()
        run_movement(self.player, 2, fail, finish)
        with self.assertLogs("rsprox.player_queue", level="ERROR"):
            self.tick()
        self.assertFalse(is_delayed(self.player))
        self.tick()
        finish.assert_called_once_with(self.player, False)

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
        for key in ("cancel", "replace"):
            set_timer(self.player, key, 1, self.record(key), repeat=True)
        set_timer(self.player, "independent", 1, self.record("independent"))
        self.tick()
        self.tick()
        self.assertEqual(self.events, ["player_tick", "independent", "player_tick"])
        self.tick()
        self.assertEqual(self.events[-1], "replacement")

    def test_repeating_timer_can_replace_itself_then_cancel_while_delayed(self):
        def replace(player):
            self.events.append("replace")
            set_timer(player, "repeat", 2, cancel, repeat=True)

        def cancel(player):
            self.events.append("cancel")
            clear_timer(player, "repeat")

        delay(self.player, 10)
        set_timer(self.player, "repeat", 1, replace, repeat=True)
        set_timer(self.player, "other", 1, self.record("other"), repeat=True)
        for _ in range(5):
            self.tick()
        self.assertTrue(is_delayed(self.player))
        self.assertEqual([e for e in self.events if e != "player_tick"],
                         ["replace", "other", "other", "other", "cancel", "other", "other"])

    def test_input_restart_skips_due_repeat_and_preserves_one_shot_timing(self):
        set_timer(self.player, "repeat", 1, self.record("stale"), repeat=True)
        advance_recurring_timers(self.player)
        set_timer(self.player, "repeat", 1, self.record("new"), repeat=True)
        set_timer(self.player, "once", 1, self.record("once"))
        process_queues(self.player)
        process_timers(self.player)
        self.assertEqual(self.events, ["once"])
        self.tick()
        self.assertEqual(self.events, ["once", "player_tick", "new"])

    def test_invalid_restart_preserves_existing_timer(self):
        set_timer(self.player, "test", 1, self.record("original"))
        for ticks in (0, -1, 1.5):
            with self.subTest(ticks=ticks), self.assertRaises(ValueError):
                set_timer(self.player, "test", ticks, self.record("invalid"))
        self.tick()
        self.assertEqual(self.events, ["player_tick", "original"])

    def test_absolute_deadline_waits_for_listener_and_releases_on_failure(self):
        def fail(player):
            self.assertFalse(has_action(player, "cast"))
            queue_at_tick(player, "cast", 12, self.record("retry"))
            raise ValueError("failed cast")

        queue_at_tick(self.player, "cast", 10, fail)
        queue_action(self.player, 1, self.record("ordinary"))
        process_queues(self.player)
        process_tick_actions(self.player, 9, keys=("cast",))
        with self.assertRaisesRegex(ValueError, "failed cast"):
            process_tick_actions(self.player, 10, keys=("cast",))
        process_tick_actions(self.player, 10, keys=("cast",))
        self.assertEqual(self.events, ["ordinary"])
        process_tick_actions(self.player, 13, keys=("cast",))
        self.assertEqual(self.events, ["ordinary", "retry"])
        self.assertFalse(has_action(self.player, "cast"))

    def test_absolute_deadlines_respect_listener_order_and_due_replacement(self):
        def replace(player):
            self.events.append("first")
            cancel_action(player, "cancel")
            queue_at_tick(player, "later", 10, self.record("new"))

        delay(self.player, 20)
        queue_at_tick(self.player, "other", 10, self.record("other"))
        queue_at_tick(self.player, "first", 10, replace)
        queue_at_tick(self.player, "later", 10, self.record("stale"))
        queue_at_tick(self.player, "cancel", 10, self.record("cancelled"))
        process_queues(self.player)
        keys = ("later", "cancel", "first")
        process_tick_actions(self.player, 10, keys=keys)
        self.assertEqual(self.events, ["first"])
        process_tick_actions(self.player, 10, keys=("other",))
        process_tick_actions(self.player, 11, keys=keys)
        self.assertEqual(self.events, ["first", "other", "new"])
        self.assertFalse(self.player._action_queue)

    def test_logout_during_absolute_expiry_stops_remaining_callbacks(self):
        logout = PlayerLogoutProcess({}, Mock())
        queue_at_tick(self.player, "leave", 10, logout.queue_logout)
        queue_at_tick(self.player, "later", 10, self.record("stale"))
        process_tick_actions(self.player, 10, keys=("leave", "later"))
        process_tick_actions(self.player, 11, keys=("later",))
        self.assertFalse(self.player.logged_in)
        self.assertEqual(self.events, [])

    def test_due_action_can_replace_and_cancel_later_ready_entries(self):
        def first(player):
            self.assertTrue(cancel_action(player, "build"))
            queue_action(player, 1, self.record("latest"), key="sail")

        queue_action(self.player, 1, first)
        queue_action(self.player, 1, self.record("stale"), key="sail")
        queue_action(self.player, 1, self.record("cancelled"), key="build")
        queue_action(self.player, 1, self.record("other"))
        self.tick()
        self.assertEqual(self.events, ["other", "player_tick"])
        self.assertTrue(has_action(self.player, "sail"))
        self.tick()
        self.assertEqual(self.events, ["other", "player_tick", "latest", "player_tick"])
        self.assertFalse(has_action(self.player, "sail"))

    def test_replacement_moves_to_tail_and_failure_releases_key(self):
        def fail(player):
            self.assertFalse(has_action(player, "edit"))
            self.events.append("failed")
            raise ValueError("edit failed")

        queue_action(self.player, 2, self.record("old"), key="edit")
        queue_action(self.player, 1, self.record("first"))
        queue_action(self.player, 1, fail, key="edit")
        queue_action(self.player, 1, self.record("last"))
        with self.assertLogs("rsprox.player_queue", level="ERROR"):
            self.tick()
        self.tick()
        self.assertEqual(self.events, ["first", "failed", "last", "player_tick", "player_tick"])

    def test_logout_stops_player_main_after_queue_or_timer(self):
        for phase in ("queue", "timer"):
            with self.subTest(phase=phase):
                player = PlayerSession("leaving", 1, None, None, None, Mock(), fully_ready=True)
                player.varps = Mock(flush_changed=lambda: ())
                logout = PlayerLogoutProcess({}, Mock())
                bus, combat, music = Mock(), Mock(), Mock()
                main = PlayerMainProcess(bus, combat, None, music)
                if phase == "queue":
                    queue_action(player, 1, logout.queue_logout)
                else:
                    set_timer(player, "leave", 1, logout.queue_logout)
                asyncio.run(main.process(player, 10))
                self.assertFalse(player.logged_in)
                if phase == "queue":
                    bus.publish_unbound.assert_not_called()
                else:
                    bus.publish_unbound.assert_called_once_with("player_tick", session=player, tick=10)
                combat.process_player_combat_queue.assert_not_called()
                music.tick.assert_not_called()

    def test_logout_stops_ready_callbacks_and_discards_pending_work(self):
        logout = PlayerLogoutProcess({}, Mock())

        self.player.username = "leaving"
        self.player.player_index = 1
        self.player.writer = Mock()

        def leave(player):
            queue_action(player, 1, self.record("nested"))
            logout.queue_logout(player)
            queue_action(player, 1, self.record("late"))
            set_timer(player, "late", 1, self.record("late timer"))

        queue_action(self.player, 1, self.record("before"))
        queue_action(self.player, 1, leave)
        queue_action(self.player, 1, self.record("ready"))
        queue_action(self.player, 2, self.record("later"))
        set_timer(self.player, "due", 1, self.record("timer"))
        self.tick()
        self.assertEqual(self.events, ["before", "player_tick"])
        self.assertFalse(self.player._timers)
        self.assertEqual(len(self.player._action_queue), 2)
        with self.assertNoLogs("rsprox.logout", level="ERROR"):
            logout.process()
        self.assertFalse(self.player._action_queue)

    def test_logout_during_timer_dispatch_clears_due_and_future_timers(self):
        logout = PlayerLogoutProcess({}, Mock())
        set_timer(self.player, "logout", 1, logout.queue_logout, repeat=True)
        set_timer(self.player, "ready", 1, self.record("ready"))
        set_timer(self.player, "later", 2, self.record("later"), repeat=True)
        self.tick()
        self.tick()
        self.assertFalse(self.player.logged_in)
        self.assertEqual(self.events, ["player_tick", "player_tick"])
