"""Reusable region templates. Destination zones stay relative until allocation."""
from abc import ABC, abstractmethod

from api.registry.region.region_registry import RegionRegistry
from engine.game.region.util.region_rotations import RegionRotations
from engine.game.region.zone.region_zone_copy import RegionZoneCopy
from engine.game.region.zone.region_zone_copy_map import RegionZoneCopyMap
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey


class RegionTemplate(ABC):
    @abstractmethod
    def build(self, south_west: ZoneKey) -> RegionZoneCopyMap: ...

    @abstractmethod
    def is_large_region(self) -> bool: ...

    @staticmethod
    def create() -> "RegionStaticTemplate":
        return RegionStaticTemplate(RegionRegistry.SMALL_REGION_SQUARE_LENGTH // ZoneGrid.LENGTH)

    @staticmethod
    def create_large() -> "RegionStaticTemplate":
        return RegionStaticTemplate(RegionRegistry.LARGE_REGION_SQUARE_LENGTH // ZoneGrid.LENGTH, True)


class RegionStaticTemplate(RegionTemplate):
    def __init__(self, region_zone_length: int, large_region: bool = False):
        self.region_zone_length = region_zone_length
        self.large_region = large_region
        self.backing = RegionZoneCopyMap()

    def build(self, south_west: ZoneKey) -> RegionZoneCopyMap:
        return self.backing.translate(south_west)

    def is_large_region(self) -> bool:
        return self.large_region

    def __setitem__(self, destination: tuple[int, int, int], source: ZoneKey | RegionZoneCopy):
        x, z, level = destination
        if not (0 <= x < self.region_zone_length and 0 <= z < self.region_zone_length):
            raise ValueError("Zone outside template")
        zone = ZoneKey.from_zone(x, z, level)
        if zone in self.backing:
            raise ValueError("Duplicate region zone")
        if isinstance(source, ZoneKey):
            source = RegionZoneCopy.from_zone(source, 0)
        if source == RegionZoneCopy.NULL:
            raise ValueError("Missing source zone")
        self.backing[zone] = source

    def copy(self, copy_zone_x: int, copy_zone_z: int, copy_level: int, *,
             zone_width: int, zone_length: int, region_zone_x: int = 0,
             region_zone_z: int = 0, rotation: int = 0):
        if zone_width <= 0 or zone_length <= 0:
            raise ValueError("Zone dimensions must be positive")
        for x in range(zone_width):
            for z in range(zone_length):
                source = ZoneKey.from_zone(copy_zone_x + x, copy_zone_z + z, copy_level)
                delta = RegionRotations.translate_zone(rotation, x, z, zone_width, zone_length)
                self[region_zone_x + delta.x, region_zone_z + delta.z, copy_level] = RegionZoneCopy.from_zone(
                    source, rotation
                )

    def copy_all_levels(self, copy_zone_x: int, copy_zone_z: int, **block):
        for level in range(CoordGrid.LEVEL_COUNT):
            self.copy(copy_zone_x, copy_zone_z, level, **block)
