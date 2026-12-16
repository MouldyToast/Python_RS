"""Create dynamic regions in the registry bound to this world."""
from api.registry.region.region_registry import RegionRegistry


class RegionRepository:
    def __init__(self, registry: RegionRegistry):
        self.registry = registry

    def add(self, region_ids, src_level=0, src_levels=None):
        return self.registry.register(region_ids, src_level, src_levels)

    def add_zoned(self, placements, width_zones, length_zones):
        return self.registry.register_zoned(placements, width_zones, length_zones)

    def is_valid(self, region):
        return self.registry.is_valid(region)
