"""A game script can suspend on typed input and continue in the same tick."""
from types import GeneratorType


class GameCoroutine:
    def __init__(self):
        self._action = None
        self._suspension = None

    @property
    def is_suspended(self):
        return self._suspension is not None

    def is_awaiting(self, input_type):
        return self.is_suspended and self._suspension[0] is input_type

    def start(self, block):
        action = block(self)
        if isinstance(action, GeneratorType):
            self._action = action
            self._advance(None)

    def pause(self, input_type, accepts=None):
        return (yield input_type, accepts)

    def resume_with(self, value):
        if not self.is_awaiting(type(value)):
            return
        _, accepts = self._suspension
        if accepts is None or accepts(value):
            self._advance(value)

    def _advance(self, value):
        # Drop the old suspension first. The continuation may pause again.
        self._suspension = None
        try:
            self._suspension = self._action.send(value)
        except StopIteration:
            self._action = None

    def cancel(self):
        if self.is_suspended:
            self._suspension = None
            action, self._action = self._action, None
            action.close()
