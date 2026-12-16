from typing import Generic, TypeVar

Receiver = TypeVar("Receiver")


class UnboundEvent:
    __slots__ = ()


class KeyedEvent:
    __slots__ = ()
    id: int


class SuspendEvent(Generic[Receiver]):
    __slots__ = ()
    id: int
