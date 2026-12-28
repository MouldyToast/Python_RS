"""
Zone-based collision flag storage — ported from rsmod CollisionFlagMap.kt.
"""
from array import array

from engine.routefinder.collision_flags import BLOCK_NPCS, BLOCK_PLAYERS, DEFAULT_COLLISION_FLAG


class CollisionFlagMap:
    """
    Zone-based collision flag storage.
    World is divided into 8x8 tile zones. Each tile has an int bitmask.
    Unallocated zones return DEFAULT_COLLISION_FLAG (-1 = fully blocked).
    """
    ZONE_TILE_COUNT = 64  # 8x8

    # ROOF is positive bit 31. Keep Python integers on unusual platforms
    # where unsigned int is not four bytes. Each allocation copies the template.
    _EMPTY_ZONE = array('I', [0]) * ZONE_TILE_COUNT
    if _EMPTY_ZONE.itemsize != 4:
        _EMPTY_ZONE = [0] * ZONE_TILE_COUNT

    def __init__(self):
        self._occupants = {}  # (x, z, level) -> [NPC blockers, player blockers]
        self._zones = {}

    @staticmethod
    def _zone_index(x, z, level):
        return ((x >> 3) & 0x7FF) | (((z >> 3) & 0x7FF) << 11) | ((level & 0x3) << 22)

    @staticmethod
    def _tile_index(x, z):
        return (x & 7) | ((z & 7) << 3)

    def change_occupancy(self, x, z, level, size, flags, delta):
        """Keep overlapping actors independent of map loading and scenery edits."""
        for tx in range(x, x + size):
            for tz in range(z, z + size):
                key = tx, tz, level
                counts = self._occupants.setdefault(key, [0, 0])
                if flags & BLOCK_NPCS:
                    counts[0] += delta
                if flags & BLOCK_PLAYERS:
                    counts[1] += delta
                if not any(counts):
                    del self._occupants[key]

    def get(self, x, z, level):
        mask = self.get_static(x, z, level)
        counts = self._occupants.get((x, z, level))
        if counts:
            if counts[0]:
                mask |= BLOCK_NPCS
            if counts[1]:
                mask |= BLOCK_PLAYERS
        return mask

    def get_static(self, x, z, level):
        zi = self._zone_index(x, z, level)
        zone = self._zones.get(zi)
        if zone is None:
            return DEFAULT_COLLISION_FLAG
        return zone[self._tile_index(x, z)]

    def set(self, x, z, level, mask):
        zi = self._zone_index(x, z, level)
        zone = self._zones.get(zi)
        if zone is None:
            zone = self._EMPTY_ZONE[:]
            self._zones[zi] = zone
        ti = self._tile_index(x, z)
        try:
            zone[ti] = mask
        except OverflowError:
            # Explicit -1 and removal from an absent zone produce signed
            # masks. Preserve them exactly without taxing every tile read.
            self._zones[zi] = zone = list(zone)
            zone[ti] = mask

    def add(self, x, z, level, mask):
        zi = self._zone_index(x, z, level)
        ti = self._tile_index(x, z)
        zone = self._zones.get(zi)
        if zone is None:
            zone = self._EMPTY_ZONE[:]
            self._zones[zi] = zone
        try:
            zone[ti] |= mask
        except OverflowError:
            self.set(x, z, level, zone[ti] | mask)

    def merge_zone(self, x, z, level, flags):
        """Stamp a template by value, preserving any walls across the zone edge."""
        index = self._zone_index(x, z, level)
        existing = self._zones.get(index)
        if existing is None:
            self._zones[index] = flags[:]
        else:
            for i, mask in enumerate(flags):
                existing[i] |= mask

    def rotated_terrain(self, x, z, level, mask, rotation, rotate):
        """Snapshot only terrain, with no directional loc flags or occupancy."""
        source = self._zones.get(self._zone_index(x, z, level))
        if source is None:
            return None
        flags = self._EMPTY_ZONE[:]
        for i, value in enumerate(source):
            if value & mask:
                rx, rz = rotate(i & 7, i >> 3, rotation)
                flags[self._tile_index(rx, rz)] = value & mask
        return flags

    def merge_static(self, staged):
        """Consume private static zones on the coordinator, leaving occupancy alone.

        Compute overlaps in staged buffers so existing live buffers stay intact.
        New zones transfer directly, even if every tile is walkable. Publish the
        batch only after combining all masks, then release the staged references.
        """
        zones, batch = self._zones, staged._zones
        for index, incoming in batch.items():
            existing = zones.get(index)
            if existing is None:
                continue
            if isinstance(existing, array) and isinstance(incoming, array):
                # Both buffers use 64 native four-byte unsigned masks. OR has
                # no carries between tiles. Reading and writing the same byte
                # order and full width preserves the layout on either endian.
                previous = int.from_bytes(existing, 'little')
                if not previous:
                    continue  # Zero adds no bits to the incoming result.
                merged = previous | int.from_bytes(incoming, 'little')
                view = memoryview(incoming).cast('B')
                view[:] = merged.to_bytes(view.nbytes, 'little')
            else:
                # Lists preserve signed and wider masks without truncation.
                if not isinstance(incoming, list):
                    batch[index] = incoming = list(incoming)
                for i, mask in enumerate(existing):
                    incoming[i] |= mask
        zones.update(batch)
        batch.clear()

    def remove(self, x, z, level, mask):
        current = self.get_static(x, z, level)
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


class PrivateCollision(CollisionFlagMap):
    """Sparse private clipping. Only the first write inherits the real tile's flags."""

    def __init__(self, base):
        super().__init__()
        self.base = base
        self.clips = {}

    def get_static(self, x, z, level):
        mask = self.clips.get((x, z, level))
        if mask is not None:
            return mask
        return self.base.get_static(x, z, level) if self.base is not None else 0

    def set(self, x, z, level, mask):
        self.clips[x, z, level] = mask

    def add(self, x, z, level, mask):
        self.set(x, z, level, self.get_static(x, z, level) | mask)


def collision_for(actor, base):
    area = getattr(actor, "private_area", None)
    return area.loc_world.collision if area is not None else base
