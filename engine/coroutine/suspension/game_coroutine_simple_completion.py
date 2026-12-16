from asyncio import CancelledError
from types import GeneratorType


class GameCoroutineSimpleCompletion:
    """Complete synchronous and suspending scripts at the same cancellation boundary."""

    @staticmethod
    def run(block, coroutine):
        try:
            action = block(coroutine)
            if isinstance(action, GeneratorType):
                yield from action
        except CancelledError:
            return
