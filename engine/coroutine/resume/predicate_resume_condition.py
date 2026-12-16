from collections.abc import Callable


class PredicateResumeCondition:
    def __init__(self, resume: Callable[[], bool]):
        self._resume = resume

    def resume(self) -> bool:
        return self._resume()

    def value(self) -> None:
        return None
