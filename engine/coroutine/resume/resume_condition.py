from typing import Protocol, TypeVar

T = TypeVar("T", covariant=True)


class ResumeCondition(Protocol[T]):
    def resume(self) -> bool: ...

    def value(self) -> T: ...
