"""Game scripts suspend on a typed input or a condition checked by the game loop."""
from asyncio import CancelledError
from typing import NoReturn

from engine.coroutine.resume.deferred_resume_condition import DeferredResumeCondition
from engine.coroutine.resume.predicate_resume_condition import PredicateResumeCondition
from engine.coroutine.suspension.game_coroutine_simple_completion import GameCoroutineSimpleCompletion
from engine.coroutine.suspension.game_coroutine_suspension import GameCoroutineSuspension


class GameCoroutine:
    def __init__(self, debug_name: str | None = None):
        self.debug_name = debug_name
        self._suspension: GameCoroutineSuspension | None = None

    @property
    def is_idle(self) -> bool:
        return not self.is_suspended

    @property
    def is_suspended(self) -> bool:
        return self._suspension is not None

    def start(self, block):
        self._resume(GameCoroutineSimpleCompletion.run(block, self), None)

    def _resume(self, continuation, value):
        try:
            condition = continuation.send(value)
        except StopIteration:
            return
        self._suspension = GameCoroutineSuspension(continuation, condition)

    def advance(self):
        suspension = self._suspension
        if suspension is None or not suspension.condition.resume():
            return
        # A continuation can immediately install another suspension.
        self._suspension = None
        self._resume(suspension.continuation, suspension.condition.value())

    def stop(self) -> NoReturn:
        self._suspension = None
        raise CancelledError()

    def cancel(self, exception: CancelledError | None = None):
        suspension = self._suspension
        if suspension is None or suspension.continuation.gi_running:
            return
        try:
            suspension.continuation.throw(exception if exception is not None else CancelledError())
        except StopIteration:
            pass
        else:
            # A script that catches cancellation and yields again has no owner.
            suspension.continuation.close()
        finally:
            self._suspension = None

    def resume_with(self, value):
        if self._suspension is None:
            raise RuntimeError(f"Coroutine is not suspended: {self.debug_name}")
        condition = self._suspension.condition
        if isinstance(condition, DeferredResumeCondition) and condition.type is type(value):
            condition.set(value)
            self.advance()

    def is_awaiting(self, input_type) -> bool:
        if self._suspension is None:
            return False
        condition = self._suspension.condition
        return isinstance(condition, DeferredResumeCondition) and condition.type is input_type

    def is_awaiting_any(self, *types) -> bool:
        return any(self.is_awaiting(t) for t in types)

    def pause(self, condition):
        if isinstance(condition, type):
            return (yield DeferredResumeCondition(condition))
        if not condition():
            yield PredicateResumeCondition(condition)
