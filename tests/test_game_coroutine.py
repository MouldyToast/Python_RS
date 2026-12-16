from asyncio import CancelledError
from types import SimpleNamespace
from unittest import TestCase

from engine.coroutine.game_coroutine import GameCoroutine
from engine.game.entity.pathing_entity import (
    advance_active_coroutine, cancel_active_coroutine, launch, launch_beside,
    resume_active_coroutine,
)
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException
from engine.game.map_clock import MapClock
from engine.game.npc_world import Npc
from game_server import PlayerSession


class GameCoroutineTests(TestCase):
    def test_session_and_domain_entity_share_one_transient_script(self):
        sessions = [PlayerSession("guest", 1, None, None, None, None) for _ in range(2)]
        npc = Npc(1, 101, None, 3200, 3200, 0)
        cleaned = []

        def script(coroutine):
            try:
                yield from coroutine.pause(int)
            finally:
                cleaned.append(coroutine)

        first, other, npc_script = [launch(entity, script) for entity in (*sessions, npc)]
        self.assertIs(sessions[0].player.active_coroutine, first)
        self.assertNotIn("active_coroutine", vars(sessions[0]))
        self.assertNotIn("active_coroutine", sessions[0].player.to_save_dict())
        sessions[0].player.destroy()
        sessions[0].player.destroy()
        self.assertIsNone(sessions[0].active_coroutine)
        self.assertIs(sessions[1].active_coroutine, other)
        self.assertIs(npc.active_coroutine, npc_script)
        npc.destroy()
        resume_active_coroutine(sessions[1], 0)
        self.assertEqual(cleaned, [first, npc_script, other])

    def test_ready_predicate_and_typed_input_can_pause_again(self):
        entity = SimpleNamespace()
        trace = []
        clock = MapClock(18)

        def script(coroutine):
            yield from coroutine.pause(lambda: True)
            trace.append(clock.cycle)
            yield from coroutine.pause(lambda: clock >= 20)
            trace.append((yield from coroutine.pause(int)))
            trace.append((yield from coroutine.pause(str)))

        active = launch(entity, script)
        self.assertEqual(trace, [18])
        self.assertFalse(active.is_awaiting_any(int, str))
        resume_active_coroutine(entity, 99)
        clock.tick()
        advance_active_coroutine(entity)
        self.assertFalse(active.is_awaiting(int))
        clock.tick()
        advance_active_coroutine(entity)
        self.assertTrue(active.is_awaiting_any(str, int))
        advance_active_coroutine(entity)
        resume_active_coroutine(entity, False)  # bool is an int subclass
        self.assertEqual(trace, [18])
        resume_active_coroutine(entity, 0)
        self.assertTrue(active.is_awaiting(str))
        resume_active_coroutine(entity, "done")
        self.assertEqual(trace, [18, 0, "done"])
        self.assertIsNone(entity.active_coroutine)
        self.assertTrue(active.is_idle)
        active.advance()
        with self.assertRaises(RuntimeError):
            active.resume_with("replay")

    def test_launch_beside_preserves_active_and_delay_on_both_paths(self):
        entity = SimpleNamespace(delay=27)
        trace = []

        def side(coroutine):
            try:
                yield from coroutine.pause(str)
            finally:
                trace.append("cleanup")

        active = launch(entity, lambda c: c.pause(int))
        self.assertTrue(launch_beside(entity, lambda c: trace.append(entity.active_coroutine)))
        self.assertFalse(launch_beside(entity, side))
        self.assertEqual(trace, [active, "cleanup"])
        self.assertIs(entity.active_coroutine, active)
        self.assertEqual(entity.delay, 27)
        resume_active_coroutine(entity, 1)
        self.assertIsNone(entity.active_coroutine)

    def test_replacement_and_reentrant_completion(self):
        entity = SimpleNamespace()
        trace = []

        def original(coroutine):
            try:
                yield from coroutine.pause(int)
            finally:
                self.assertIs(entity.active_coroutine, coroutine)
                self.assertTrue(coroutine.is_suspended)
                trace.append("cancelled")

        def replace(coroutine):
            yield from coroutine.pause(str)
            launch(entity, lambda c: c.pause(bytes))

        first = launch(entity, original)
        second = launch(entity, replace)
        self.assertTrue(first.is_idle)
        self.assertEqual(trace, ["cancelled"])
        resume_active_coroutine(entity, "next")
        self.assertTrue(second.is_idle)
        self.assertTrue(entity.active_coroutine.is_awaiting(bytes))
        cancel_active_coroutine(entity)
        self.assertIsNone(entity.active_coroutine)

    def test_cancellation_reaches_the_script_and_stop_completes_normally(self):
        entity = SimpleNamespace()
        trace = []
        reason = CancelledError("logout")

        def script(coroutine):
            try:
                yield from coroutine.pause(lambda: False)
            except CancelledError as error:
                trace.append(error)
                raise
            finally:
                trace.append("finally")

        coroutine = GameCoroutine("prompt")
        self.assertIs(launch(entity, script, coroutine=coroutine), coroutine)
        coroutine.cancel(reason)
        coroutine.cancel()
        self.assertEqual(trace, [reason, "finally"])
        self.assertTrue(coroutine.is_idle)
        self.assertTrue(launch(entity, lambda c: c.stop()).is_idle)

        def stop_after_input(c):
            yield from c.pause(int)
            c.stop()
            self.fail("stop returned")

        launch(entity, stop_after_input)
        resume_active_coroutine(entity, 7)
        self.assertIsNone(entity.active_coroutine)

    def test_access_loss_and_script_errors_are_distinct(self):
        entity = SimpleNamespace()
        ready = False

        def script(coroutine):
            yield from coroutine.pause(lambda: ready)
            raise ProtectedAccessLostException()

        launch(entity, script)
        ready = True
        advance_active_coroutine(entity)
        self.assertIsNone(entity.active_coroutine)

        def broken(coroutine):
            yield from coroutine.pause(int)
            raise ValueError("broken script")

        launch(entity, broken)
        with self.assertRaisesRegex(ValueError, "broken script"):
            resume_active_coroutine(entity, 0)
        self.assertIsNone(entity.active_coroutine)
