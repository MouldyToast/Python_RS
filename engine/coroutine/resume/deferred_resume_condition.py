from typing import Generic, TypeVar

T = TypeVar("T")


class DeferredResumeCondition(Generic[T]):
    def __init__(self, input_type: type[T]):
        self.type = input_type
        self._set = False
        self._value: T

    def resume(self) -> bool:
        return self._set

    def value(self) -> T:
        if not self._set:
            raise RuntimeError("No input has been supplied")
        return self._value

    def set(self, value: T) -> None:
        self._value = value
        self._set = True
