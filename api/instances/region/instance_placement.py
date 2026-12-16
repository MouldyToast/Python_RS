"""Resolve the static map squares in an instance specification into a template."""
from dataclasses import dataclass

from api.repo.region.region_repository import RegionRepository
from api.repo.region.region_template import RegionStaticTemplate, RegionTemplate
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_grid import ZoneGrid


@dataclass(frozen=True, slots=True)
class InstancePlacement:
    region_template: RegionStaticTemplate
    base_area_key: MapSquareKey

    @classmethod
    def from_squares(cls, region_ids, src_level=0, src_levels=None):
        squares = [MapSquareKey(rid) for rid in region_ids]
        levels = (src_level,) if src_levels is None else tuple(src_levels)
        if not squares or not levels or any(not 0 <= key.id <= 0xffff for key in squares):
            raise ValueError("Expected map squares and source levels")
        base = MapSquareKey.from_coords(min(key.x for key in squares), min(key.z for key in squares))
        side = MapSquareGrid.LENGTH // ZoneGrid.LENGTH
        size = max(max(key.x - base.x, key.z - base.z) + 1 for key in squares) * side
        template = (RegionTemplate.create_large() if size > RegionRepository.SMALL_REGION_ZONE_LENGTH
                    else RegionTemplate.create())
        for key in squares:
            for level in levels:
                template.copy(key.x * side, key.z * side, level, zone_width=side, zone_length=side,
                              region_zone_x=(key.x - base.x) * side, region_zone_z=(key.z - base.z) * side)
        return cls(template, base)

    def to_instance(self, region, x, z):
        base = self.base_area_key.to_coords(0)
        return region.base_x + x - base.x, region.base_z + z - base.z

    def to_source(self, region, x, z):
        base = self.base_area_key.to_coords(0)
        return base.x + x - region.base_x, base.z + z - region.base_z
