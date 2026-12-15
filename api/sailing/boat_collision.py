"""Hull coverage from TSPS BoatCollision.ts (4ced4a7)."""

from dataclasses import dataclass
from math import cos, floor, pi, sin

FINE_UNITS_PER_TILE = 128
SAMPLE_STEP = FINE_UNITS_PER_TILE // 2


@dataclass(frozen=True)
class BoatHull:
    width: int
    length: int
    offset_x: int = 0
    offset_z: int = 0

    @classmethod
    def from_world_entity(cls, definition):
        """Use the packed hull bounds (fine units), not the scene origin or zone size."""
        if definition is None:
            raise ValueError("Sailing collision requires a world entity definition")
        if definition.bounds_width <= 0 or definition.bounds_height <= 0:
            raise ValueError(f"World entity {definition.id}: invalid sailing hull bounds")
        return cls(definition.bounds_width, definition.bounds_height,
                   definition.bounds_x, definition.bounds_y)


def hull_tiles(hull, fine_x, fine_z, angle):
    """Rotate the cache hull bounds and sample them every half tile."""
    radians = angle * pi / 1024
    cosine, sine = cos(radians), sin(radians)
    tiles = set()
    for lx in range((SAMPLE_STEP - hull.width) // 2, hull.width // 2, SAMPLE_STEP):
        for lz in range((SAMPLE_STEP - hull.length) // 2, hull.length // 2, SAMPLE_STEP):
            x, z = lx + hull.offset_x, lz + hull.offset_z
            wx = fine_x + x * cosine + z * sine
            wz = fine_z + z * cosine - x * sine
            tiles.add((floor(wx / FINE_UNITS_PER_TILE), floor(wz / FINE_UNITS_PER_TILE)))
    return tiles


def can_occupy(boat, fine_x, fine_z, angle, is_sailable, from_position=None):
    """Check newly covered tiles so a hull overlapping land can move off it."""
    from_x, from_z = from_position or (boat.fine_x, boat.fine_z)
    before = hull_tiles(boat.hull, from_x, from_z, boat.angle)
    after = hull_tiles(boat.hull, fine_x, fine_z, angle)
    return all(is_sailable(x, z, boat.level) for x, z in after - before)
