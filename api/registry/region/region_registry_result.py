from dataclasses import dataclass
from enum import Enum, auto

from engine.game.region.region import Region


class RegionRegistryResult:
    class Add:
        @dataclass(frozen=True, slots=True)
        class Success:
            region: Region

        class CreateSmall(Success):
            __slots__ = ()

        class CreateLarge(Success):
            __slots__ = ()

        class CreateWorldEntity(Success):
            __slots__ = ()

        class Failure(Enum):
            NoAvailableSlot = auto()

        NoAvailableSlot = Failure.NoAvailableSlot

    class Delete:
        class Success(Enum):
            RemoveSmall = auto()
            RemoveLarge = auto()
            RemoveWorldEntity = auto()

        class Failure:
            __slots__ = ()

        @dataclass(frozen=True, slots=True)
        class ListSlotMismatch(Failure):
            occupied_by: Region | None

        RemoveSmall = Success.RemoveSmall
        RemoveLarge = Success.RemoveLarge
        RemoveWorldEntity = Success.RemoveWorldEntity
        UnexpectedSlot = Failure()


def is_success(result) -> bool:
    return isinstance(result, (RegionRegistryResult.Add.Success, RegionRegistryResult.Delete.Success))
