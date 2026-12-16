from dataclasses import dataclass
from typing import Generic, TypeVar

from api.player.protect.protected_access import ProtectedAccess
from engine.events.event import SuspendEvent

T = TypeVar("T")


class EngineQueueEvents:
    @dataclass(frozen=True, slots=True)
    class Default(SuspendEvent[ProtectedAccess], Generic[T]):
        args: T
        id: int

    @dataclass(frozen=True, slots=True)
    class Labelled(SuspendEvent[ProtectedAccess]):
        id: int
