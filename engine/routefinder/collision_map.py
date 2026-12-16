"""
Zone-based collision flag storage — ported from rsmod CollisionFlagMap.kt.
"""
from engine.routefinder.collision_flags import DEFAULT_COLLISION_FLAG


class CollisionFlagMap:
    """
    Zone-based collision flag storage.
    World is divided into 8x8 tile zones. Each tile has an int bitmask.
    Unallocated zones return DEFAULT_COLLISION_FLAG (-1 = fully blocked).
    """
    ZONE_TILE_COUNT = 64  # 8x8

    def __init__(self):
        self._zones = {}  # {zone_index: [int] * 64}

    @staticmethod
    def _zone_index(x, z, level):
        return ((x >> 3) & 0x7FF) | (((z >> 3) & 0x7FF) << 11) | ((level & 0x3) << 22)

    @staticmethod
    def _tile_index(x, z):
        return (x & 7) | ((z & 7) << 3)

    def get(self, x, z, level):
        zi = self._zone_index(x, z, level)
        zone = self._zones.get(zi)
        if zone is None:
            return DEFAULT_COLLISION_FLAG
        return zone[self._tile_index(x, z)]

    def set(self, x, z, level, mask):
        zi = self._zone_index(x, z, level)
        zone = self._zones.get(zi)
        if zone is None:
            zone = [0] * self.ZONE_TILE_COUNT
            self._zones[zi] = zone
        zone[self._tile_index(x, z)] = mask

    def add(self, x, z, level, mask):
        zi = self._zone_index(x, z, level)
        ti = self._tile_index(x, z)
        zone = self._zones.get(zi)
        if zone is None:
            zone = [0] * self.ZONE_TILE_COUNT
            self._zones[zi] = zone
        zone[ti] = zone[ti] | mask

    def remove(self, x, z, level, mask):
        zone = self._zones.get(self._zone_index(x, z, level))
        if zone is not None:
            zone[self._tile_index(x, z)] &= ~mask

    def is_zone_allocated(self, x, z, level):
        return self._zone_index(x, z, level) in self._zones

    def clear_zone(self, x, z, level):
        """Deallocate the 8x8 zone containing (x, z) — tiles revert to
        DEFAULT_COLLISION_FLAG.  Used by instance region teardown."""
        self._zones.pop(self._zone_index(x, z, level), None)

    @property
    def zone_count(self):
        return len(self._zones)
