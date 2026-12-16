"""Tile predicate used by existing instance-aware interaction handlers."""
from api.registry.region.region_registry import RegionRegistry

INSTANCE_AREA_MIN_X = RegionRegistry.INSTANCE_MIN_X


def in_instance_area(x):
    return x >= INSTANCE_AREA_MIN_X
