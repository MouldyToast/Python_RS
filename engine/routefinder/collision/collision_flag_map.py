# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/collision/CollisionFlagMap.kt
from threading import Lock


class CollisionFlagMap:
    """Sparse map-square pages. Each page holds 64 optional 8×8 zones."""

    DEFAULT_COLLISION_FLAG = -1
    default_flag = DEFAULT_COLLISION_FLAG

    def __init__(self):
        self._pages: dict[int, list[list[int] | None]] = {}
        self._allocation_lock = Lock()

    @staticmethod
    def _map_square_index(x, z, level):
        return ((x >> 6) & 255) | (((z >> 6) & 255) << 8) | ((level & 3) << 16)

    @staticmethod
    def _zone_slot(x, z):
        return ((x >> 3) & 7) | (z & 56)

    @staticmethod
    def _tile_index(x, z):
        return (x & 7) | ((z & 7) << 3)

    def _tiles(self, x, z, level):
        page = self._pages.get(self._map_square_index(x, z, level))
        return None if page is None else page[self._zone_slot(x, z)]

    def get(self, x, z, level):
        tiles = self._tiles(x, z, level)
        return self.default_flag if tiles is None else tiles[self._tile_index(x, z)]

    def allocate_if_absent(self, x, z, level):
        tiles = self._tiles(x, z, level)
        if tiles is not None:
            return tiles
        with self._allocation_lock:
            index = self._map_square_index(x, z, level)
            page = self._pages.get(index)
            if page is None:
                page = self._pages[index] = [None] * 64
            slot = self._zone_slot(x, z)
            if page[slot] is None:
                page[slot] = [0] * 64
            return page[slot]

    def set(self, x, z, level, mask):
        self.allocate_if_absent(x, z, level)[self._tile_index(x, z)] = mask

    def add(self, x, z, level, mask):
        self.allocate_if_absent(x, z, level)[self._tile_index(x, z)] |= mask

    def remove(self, x, z, level, mask):
        tiles = self._tiles(x, z, level)
        if tiles is not None:
            tiles[self._tile_index(x, z)] &= ~mask

    def is_zone_allocated(self, x, z, level):
        return self._tiles(x, z, level) is not None

    def deallocate_if_present(self, x, z, level):
        page = self._pages.get(self._map_square_index(x, z, level))
        if page is not None:
            page[self._zone_slot(x, z)] = None

    def reset(self):
        self._pages.clear()

    def copy_from(self, other: "CollisionFlagMap"):
        """Copy page slots while sharing the existing tile arrays."""
        self._pages = {key: page.copy() for key, page in other._pages.items()}

    @property
    def zone_count(self):
        return sum(64 - page.count(None) for page in self._pages.values())
