from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.player_output.dialogs import Dialogue
from api.skills import production_task
from content.skills.farming.farming import FarmingPlugin
from engine.events.event_bus import EventBus
from engine.game.movement import clear_route, force_walk, run_movement
from engine.game.player_queue import process_queues
from engine.interact.interaction_state import InteractionState


class ResumableActionTests(TestCase):
    def setUp(self):
        self.player = SimpleNamespace(logged_in=True, username="test")
        self.events = []

    def test_stationary_failure_does_not_replay_or_clear_replacement(self):
        player = self.player
        tile = player.cur_x, player.cur_z, player.cur_level = (10, 20, 0)
        finish = Mock()

        def replace(session, tick):
            self.assertIsNone(session.task)
            session.task = production_task.StationaryAction(tile, tick + 1, finish)
            raise ValueError("failed after replacement")

        player.task = production_task.StationaryAction(tile, 3, replace)
        production_task.advance_stationary(player, 2, attr="task")
        with self.assertRaisesRegex(ValueError, "failed after replacement"):
            production_task.advance_stationary(player, 4, attr="task")
        for tick in (4, 5, 6):
            production_task.advance_stationary(player, tick, attr="task")
        finish.assert_called_once_with(player, 5)
        self.assertIsNone(player.task)

    def test_patch_wait_keeps_only_the_countdown_passes_alive(self):
        farming = FarmingPlugin()
        farming.server = SimpleNamespace(tick=10)
        self.player.combat = SimpleNamespace(action_delay=0)
        interaction = self.player.interaction = InteractionState("loc", 1, "loc_op1_text", hash("rake"))
        interaction.keep_alive = Mock(wraps=interaction.keep_alive)
        for tick in (10, 11, 12):
            farming.server.tick = tick
            self.assertEqual(farming._begin(self.player, interaction, ticks=2), tick < 12)
            self.assertEqual(self.player.combat.action_delay, 12)
        self.assertEqual(interaction.keep_alive.call_count, 2)

    def test_movement_started_by_cleanup_keeps_its_wait(self):
        def original(player):
            try:
                yield 1
            finally:
                self.events.append("closed")

        def interrupted(player, arrived):
            self.events.append(arrived)
            run_movement(player, 1, lambda p: None,
                         lambda p, ok: self.events.append(("replacement", ok)))

        run_movement(self.player, 1, original, interrupted)
        run_movement(self.player, 1, lambda p: self.events.append("superseded"))
        process_queues(self.player)
        process_queues(self.player)
        self.assertEqual(self.events, ["closed", False, ("replacement", True)])

    def test_cleanup_can_hand_off_to_a_forced_walk(self):
        self.player.cur_x, self.player.cur_z, self.player.cur_level = 1, 1, 0
        finish = Mock()

        def interrupted(player, arrived):
            run_movement(player, 2, lambda p: force_walk(p, 2, 1), finish)

        run_movement(self.player, 1, lambda p: None, interrupted)
        superseded = Mock()
        run_movement(self.player, 1, superseded)
        superseded.assert_not_called()
        self.assertTrue(self.player._forced_walk.protected)
        clear_route(self.player)
        process_queues(self.player)
        finish.assert_called_once_with(self.player, False)

    def test_old_reply_and_cancel_cannot_consume_next_prompt(self):
        prompts = []

        def prompt(reply):
            pending = SimpleNamespace(reply=reply)
            prompts.append(pending)
            return pending

        def script(chat):
            try:
                self.events.append((yield prompt))
                self.events.append((yield prompt))
            finally:
                self.events.append("closed")

        Dialogue(self.player).start(script)
        first = prompts[0]
        first.reply(1)
        first.reply(2)
        first.on_cancel()
        self.assertEqual(self.events, [1])
        prompts[1].reply(3)
        self.assertEqual(self.events, [1, 3, "closed"])

    def test_failed_prompt_closes_suspended_dialogue_immediately(self):
        def script(chat):
            try:
                yield Mock(side_effect=ValueError("prompt failed"))
            finally:
                self.events.append("closed")

        conversation = script(None)
        with self.assertRaisesRegex(ValueError, "prompt failed"):
            Dialogue(self.player).start(lambda chat: conversation)
        self.assertEqual(self.events, ["closed"])

    def test_empty_run_cannot_replace_a_task_or_pay_immediately(self):
        current, refused = Mock(), Mock()
        production_task.start(self.player, "task", step=current, count=1, cycle=1)
        original = self.player.task
        for count, available in ((0, 2), (2, 0)):
            for immediate in (True, False):
                production_task.start(self.player, "task", step=refused, count=count,
                                      available=available, cycle=1, immediate=immediate)
                self.assertIs(self.player.task, original)
        refused.assert_not_called()
        production_task.tick(self.player, "task")
        current.assert_called_once_with(self.player)

    def test_replacement_during_cycle_or_guard_owns_next_step(self):
        with patch.object(production_task, "_TASK_ATTRS", []):
            bus = EventBus()
            production_task.bind(bus, "task")
            for stage in ("cycle", "guard", "immediate"):
                with self.subTest(stage=stage):
                    stale, current = Mock(), Mock()

                    def replace(player, *args):
                        production_task.start(player, "task", cycle=1, step=current, count=1)
                        return None if stage == "cycle" else True

                    production_task.start(self.player, "task", step=stale,
                                          cycle=replace if stage == "cycle" else 1,
                                          guard=replace, immediate=stage == "immediate")
                    if stage != "immediate":
                        bus.publish_unbound("player_tick", session=self.player)
                    stale.assert_not_called()
                    current.assert_not_called()
                    bus.publish_unbound("player_tick", session=self.player)
                    current.assert_called_once_with(self.player)
                    self.assertIsNone(self.player.task)

    def test_payment_result_alone_cannot_request_another_cycle(self):
        from engine.game.inv import ExchangeResult

        for result in ExchangeResult:
            with self.subTest(result=result):
                step = Mock(return_value=result)
                production_task.start(self.player, "task", step=step, cycle=1, immediate=True)
                production_task.tick(self.player, "task")
                step.assert_called_once_with(self.player)
                self.assertIsNone(self.player.task)

    def test_output_error_after_replacement_never_replays_or_clears_the_successor(self):
        paid, successor = Mock(), Mock(return_value=False)

        def pay(player):
            paid(player)
            production_task.start(player, "task", step=successor, cycle=1)
            raise ConnectionError

        production_task.start(self.player, "task", step=pay, cycle=1, count=2)
        with self.assertLogs("rsprox.skills", level="ERROR"):
            production_task.tick(self.player, "task")
        production_task.tick(self.player, "task")
        production_task.tick(self.player, "task")
        paid.assert_called_once_with(self.player)
        successor.assert_called_once_with(self.player)
        self.assertIsNone(self.player.task)

    def test_payment_rechecks_only_across_a_delay(self):
        for first, repeat, immediate, recheck, checks in (
            (1, 3, False, True, [1, 2, 4]),
            (2, 1, False, True, [1, 2, 3]),
            (2, 3, True, True, [0, 3]),
            (2, 3, False, False, [1, 3]),
        ):
            with self.subTest(first=first, immediate=immediate, recheck=recheck):
                tick = 0
                guards, payments = [], []

                def guard(player):
                    guards.append(tick)
                    return True

                def pay(player):
                    payments.append(tick)
                    return True

                production_task.start(self.player, "task", first_cycle=first, cycle=repeat,
                                      immediate=immediate, count=2, guard=guard,
                                      recheck_guard=recheck, step=pay)
                for tick in range(1, first + repeat + 2):
                    production_task.tick(self.player, "task")
                self.assertEqual(guards, checks)
                self.assertEqual(payments, [0, repeat] if immediate else [first, first + repeat])
                self.assertIsNone(self.player.task)

    def test_payment_guard_replacement_cannot_pay_or_clear_the_new_task(self):
        for result in (True, False):
            with self.subTest(result=result):
                stale, current = Mock(), Mock()

                def guard(player):
                    if player.task.elapsed == 1:
                        return True
                    production_task.start(player, "task", cycle=1, count=1, step=current)
                    return result

                production_task.start(self.player, "task", cycle=2, guard=guard,
                                      recheck_guard=True, step=stale)
                production_task.tick(self.player, "task")
                production_task.tick(self.player, "task")
                stale.assert_not_called()
                current.assert_not_called()
                production_task.tick(self.player, "task")
                current.assert_called_once_with(self.player)
                self.assertIsNone(self.player.task)

    def test_payment_guard_error_stops_before_step_and_repeat(self):
        guard = Mock(side_effect=[True, ValueError("invalid payment")])
        step = Mock()
        production_task.start(self.player, "task", cycle=2, guard=guard,
                              recheck_guard=True, step=step)
        production_task.tick(self.player, "task")
        with self.assertLogs("rsprox.skills", level="ERROR"):
            production_task.tick(self.player, "task")
        production_task.tick(self.player, "task")
        step.assert_not_called()
        self.assertIsNone(self.player.task)

    def test_failed_guard_does_not_leave_a_runnable_step(self):
        step = Mock()
        production_task.start(self.player, "task", cycle=2, step=step,
                              guard=Mock(side_effect=ValueError("invalid input")))
        with self.assertRaisesRegex(ValueError, "invalid input"):
            production_task.tick(self.player, "task")
        production_task.tick(self.player, "task")
        step.assert_not_called()
        self.assertIsNone(self.player.task)

    def test_failed_cycle_preserves_replacement(self):
        current = Mock()

        def replace(player, done):
            production_task.start(player, "task", cycle=1, count=1, step=current)
            raise ValueError("old cycle failed")

        production_task.start(self.player, "task", cycle=replace, step=self.fail)
        with self.assertRaisesRegex(ValueError, "old cycle failed"):
            production_task.tick(self.player, "task")
        production_task.tick(self.player, "task")
        current.assert_called_once_with(self.player)
        self.assertIsNone(self.player.task)
