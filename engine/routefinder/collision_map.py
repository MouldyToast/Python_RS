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
        current = self.get(x, z, level)
        self.set(x, z, level, current & ~mask)

    def is_zone_allocated(self, x, z, level):
        return self._zone_index(x, z, level) in self._zones

    def clear_zone(self, x, z, level):
        """Deallocate the 8x8 zone containing (x, z) — tiles revert to
        DEFAULT_COLLISION_FLAG.  Used by instance region teardown."""
        self._zones.pop(self._zone_index(x, z, level), None)

    @property
    def zone_count(self):
        return len(self._zones)


class CollisionFlagPatch:
    """Prepare ordered static collision writes without touching the live map."""

    def __init__(self):
        self._sets = {}
        self._adds = {}

    def set(self, x, z, level, mask):
        zone = CollisionFlagMap._zone_index(x, z, level)
        tile = CollisionFlagMap._tile_index(x, z)
        self._sets.setdefault(zone, {})[tile] = mask
        if zone in self._adds:
            self._adds[zone].pop(tile, None)

    def add(self, x, z, level, mask):
        zone = CollisionFlagMap._zone_index(x, z, level)
        tile = CollisionFlagMap._tile_index(x, z)
        flags = self._adds.setdefault(zone, {})
        flags[tile] = flags.get(tile, 0) | mask

    def apply(self, collision):
        for index, tiles in self._sets.items():
            zone = collision._zones.get(index)
            if zone is None:
                zone = collision._zones[index] = [0] * collision.ZONE_TILE_COUNT
            for tile, mask in tiles.items():
                zone[tile] = mask
        for index, tiles in self._adds.items():
            if not tiles:
                continue
            zone = collision._zones.get(index)
            if zone is None:
                zone = collision._zones[index] = [0] * collision.ZONE_TILE_COUNT
            for tile, mask in tiles.items():
                zone[tile] |= mask
