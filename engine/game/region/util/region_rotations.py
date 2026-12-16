from engine.map.util.translation import Translation
from engine.map.zone.zone_grid import ZoneGrid


class RegionRotations:
    @staticmethod
    def translate_loc(region_rot: int, loc_sw_grid: ZoneGrid, loc_adjusted_width: int,
                      loc_adjusted_length: int) -> Translation:
        return RegionRotations.translate(region_rot, loc_sw_grid, loc_adjusted_width, loc_adjusted_length)

    @staticmethod
    def translate_coords(region_rot: int, grid: ZoneGrid) -> Translation:
        return RegionRotations.translate(region_rot, grid, 1, 1)

    @staticmethod
    def translate(region_rot: int, grid: ZoneGrid, width: int, length: int) -> Translation:
        return RegionRotations._rotate(region_rot, grid.x, grid.z, grid.LENGTH, grid.LENGTH, width, length)

    @staticmethod
    def translate_zone(region_rot: int, zone_x: int, zone_z: int, zone_width: int,
                       zone_length: int) -> Translation:
        return RegionRotations._rotate(region_rot, zone_x, zone_z, zone_width, zone_length, 1, 1)

    @staticmethod
    def _rotate(rotation, x, z, grid_width, grid_length, width, length):
        if rotation == 0:
            return Translation.from_coords(x, z)
        if rotation == 1:
            return Translation.from_coords(z, grid_width - x - width)
        if rotation == 2:
            return Translation.from_coords(grid_width - x - width, grid_length - z - length)
        if rotation == 3:
            return Translation.from_coords(grid_length - z - length, x)
        raise ValueError("Region rotation must be within range 0..3")
