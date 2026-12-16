from dataclasses import dataclass
from enum import Enum, auto

from api.player.player import Player


class PlayerRegistryResult:
    class Add:
        class SuccessType(Enum):
            Success = auto()

        class Failure:
            __slots__ = ()

        @dataclass(frozen=True, slots=True)
        class ListSlotMismatch(Failure):
            occupied_by: Player | None

        Success = SuccessType.Success
        NoAvailableSlot = Failure()

    class Delete:
        class SuccessType(Enum):
            Success = auto()

        class Failure:
            __slots__ = ()

        @dataclass(frozen=True, slots=True)
        class ListSlotMismatch:
            occupied_by: Player | None

        Success = SuccessType.Success
        UnexpectedSlot = Failure()


def is_success(result) -> bool:
    return result is PlayerRegistryResult.Add.Success or result is PlayerRegistryResult.Delete.Success
