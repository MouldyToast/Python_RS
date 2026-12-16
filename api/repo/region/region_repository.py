"""Allocate a region for a reusable template in this world."""
from dataclasses import dataclass
from enum import Enum, auto

from api.registry.region.region_registry import RegionRegistry
from api.registry.region.region_registry_result import is_success
from api.repo.region.region_template import RegionTemplate
from engine.game.region.region import Region
from engine.map.zone.zone_grid import ZoneGrid


class RegionRepository:
    SMALL_REGION_ZONE_LENGTH = RegionRegistry.SMALL_REGION_SQUARE_LENGTH // ZoneGrid.LENGTH
    LARGE_REGION_ZONE_LENGTH = RegionRegistry.LARGE_REGION_SQUARE_LENGTH // ZoneGrid.LENGTH

    class Result:
        class Add:
            @dataclass(frozen=True, slots=True)
            class Success:
                region: Region

            class Registered(Success):
                __slots__ = ()

            class Failure(Enum):
                RegionCapacityReached = auto()

            RegionCapacityReached = Failure.RegionCapacityReached

    def __init__(self, registry: RegionRegistry):
        self.registry = registry

    def add(self, template: RegionTemplate) -> Region | None:
        if not template.is_large_region():
            result = self.register_small(template)
            if isinstance(result, self.Result.Add.Success):
                return result.region
        result = self.register_large(template)
        return result.region if isinstance(result, self.Result.Add.Success) else None

    def register_small(self, template: RegionTemplate):
        return self._build(self.registry.register_small(), template)

    def register_large(self, template: RegionTemplate):
        return self._build(self.registry.register_large(), template)

    def _build(self, result, template):
        if not is_success(result):
            return self.Result.Add.RegionCapacityReached
        region = result.region
        try:
            self.registry.build(region, template.build(region.south_west_zone))
        except Exception:
            self.registry.unregister(region)
            raise
        return self.Result.Add.Registered(region)

    def protect(self, region: Region):
        if self.is_valid(region):
            self.registry.protect(region.uid)

    def unprotect(self, region: Region):
        if self.is_valid(region):
            self.registry.unprotect(region.uid)

    def is_valid(self, region: Region) -> bool:
        return (region.slot != Region.INVALID_SLOT and self.registry[region.south_west] is region
                and self.registry.is_valid(region.slot, region.uid))
