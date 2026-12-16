"""Scenery outcomes. Timers retain a region's identity, never the mutable handle."""
from dataclasses import dataclass
from enum import Enum, auto


class LocRegistryResult:
    class Add:
        class Success:
            __slots__ = ()

        class Normal(Success, Enum):
            NormalMapLoc = auto()
            NormalSpawned = auto()

        @dataclass(frozen=True, slots=True)
        class RegionSuccess(Success):
            region_slot: int
            region_uid: int

        class RegionSpawned(RegionSuccess):
            __slots__ = ()

        class Failure(Enum):
            RegionNotRegistered = auto()
            RegionZoneNotRegistered = auto()

        NormalMapLoc = Normal.NormalMapLoc
        NormalSpawned = Normal.NormalSpawned
        RegionNotRegistered = Failure.RegionNotRegistered
        RegionZoneNotRegistered = Failure.RegionZoneNotRegistered

    class Delete:
        class Success:
            __slots__ = ()

        class Normal(Success, Enum):
            NormalMapLoc = auto()
            NormalSpawned = auto()

        @dataclass(frozen=True, slots=True)
        class RegionSuccess(Success):
            region_slot: int
            region_uid: int

        class RegionMapLoc(RegionSuccess):
            __slots__ = ()

        class RegionSpawned(RegionSuccess):
            __slots__ = ()

        class Failure(Enum):
            LocNotFound = auto()
            RegionNotRegistered = auto()
            RegionZoneNotRegistered = auto()

        NormalMapLoc = Normal.NormalMapLoc
        NormalSpawned = Normal.NormalSpawned
        LocNotFound = Failure.LocNotFound
        RegionNotRegistered = Failure.RegionNotRegistered
        RegionZoneNotRegistered = Failure.RegionZoneNotRegistered


def is_success(result) -> bool:
    return isinstance(result, (LocRegistryResult.Add.Success, LocRegistryResult.Delete.Success))
