"""Packed map scenery. Runtime writes stay distinct from the cache geometry."""

from array import array
from bisect import bisect_left
from collections.abc import MutableMapping
from heapq import merge
from operator import itemgetter


# Zone within a square: plane (2 bits), zone X and Z (3 bits each).
# Record: ID, cache-local coordinates (14 bits), wall attributes + 1
# (8 bits, zero if absent), latest shape and rotation (6 + 2 bits).
# Multiple IDs can occupy the same tile and layer.
def _zone(x, z, level):
    return (level << 6) | (x & 56) | ((z >> 3) & 7)


def _key(x, z, level, loc_id):
    return (loc_id << 14) | (level << 12) | ((x & 63) << 6) | (z & 63)


def _unpack(mx, mz, key):
    x = (mx << 6) | ((key >> 6) & 63)
    z = (mz << 6) | (key & 63)
    return x, z, (key >> 12) & 3, key >> 14


class ZoneLocMap:
    """One cache square. Zone lists reference records without copying them."""

    __slots__ = ('records', 'zones', 'walls')

    def __init__(self):
        self.records = array('Q')
        self.zones = {}
        self.walls = array('I')

    def add(self, positions, x, z, level, loc_id, shape, angle):
        """Write a new record once, retaining first occurrence order and last geometry."""
        records = self.records
        key = (loc_id << 14) | (level << 12) | (x << 6) | z
        end = len(records)
        offset = positions.setdefault(key, end)
        attrs = (shape << 2) | angle
        wall = shape in (0, 1, 2, 3, 9)
        if offset == end:
            zone = (level << 6) | (x & 56) | (z >> 3)
            offsets = self.zones.get(zone)
            if offsets is None:
                self.zones[zone] = offsets = array('I')
            offsets.append(offset)
            if wall:
                self.walls.append(offset)
                attrs |= (attrs + 1) << 8
            records.append((key << 16) | attrs)
        else:
            old = records[offset]
            if wall:
                if not old & 0xff00:
                    self.walls.append(offset)
                records[offset] = (key << 16) | ((attrs + 1) << 8) | attrs
            else:
                records[offset] = (old & ~255) | attrs

    def find(self, x, z, level, loc_id):
        key = _key(x, z, level, loc_id)
        for i in self.zones.get(_zone(x, z, level), ()):
            record = self.records[i]
            if record >> 16 == key:
                return record
        return None

    def nearby(self, mx, mz, level, x0, z0, x1, z1):
        # Merge sorted offsets to retain the old per-square order for ties.
        zones = (self.zones.get(_zone(x, z, level), ())
                 for x in range(max(x0 & ~7, mx << 6), min(x1 + 1, (mx + 1) << 6), 8)
                 for z in range(max(z0 & ~7, mz << 6), min(z1 + 1, (mz + 1) << 6), 8))
        for i in merge(*zones):
            key = _unpack(mx, mz, self.records[i] >> 16)
            if x0 <= key[0] <= x1 and z0 <= key[1] <= z1:
                yield key


class LocIndex(MutableMapping):
    """Shared packed squares with independent mutable angle and wall views.

    Instance copies, furniture and explicit replacements keep their normal
    Python values. Only writes over cache keys need to hide an original.
    """

    def __init__(self, squares, *, walls=False):
        self.squares = squares
        self.walls = walls
        self._count = 0
        self._writes = {}  # destination zone -> {runtime key: insertion order}
        self._sequence = 0
        self._edits = {}  # overrides of packed records, None marks deletion
        # One marker per cache square, plus individual runtime keys. Preserve
        # insertion order across lazy loads and instances for distance ties.
        self._order = {}

    def register(self, coords, square):
        previous = self._order.get(coords)
        if previous is not None:
            self._count -= len(previous.walls if self.walls else previous.records)
        self._order[coords] = square
        self._count += len(square.walls if self.walls else square.records)

    def unregister(self, coords):
        """Undo an interrupted first publication of a static square."""
        square = self._order.pop(coords, None)
        if square is not None:
            self._count -= len(square.walls if self.walls else square.records)

    def __len__(self):
        return self._count

    def _value(self, record):
        if self.walls:
            attrs = ((record >> 8) & 255) - 1
            return {"id": record >> 30, "shape": attrs >> 2, "angle": attrs & 3}
        return (record >> 2) & 63, record & 3

    def _record(self, key):
        x, z, level, loc_id = key
        square = self.squares.get((x >> 6, z >> 6))
        if square is not None:
            record = square.find(x, z, level, loc_id)
            if record is not None and (not self.walls or record & 0xff00):
                return record
        return None

    def __getitem__(self, key):
        if len(key) != 4:
            raise KeyError(key)
        if key in self._order:
            return self._order[key]
        if key in self._edits:
            if self._edits[key] is None:
                raise KeyError(key)
            return self._edits[key]
        record = self._record(key)
        if record is None:
            raise KeyError(key)
        return self._value(record)

    def identity(self, key):
        # A packed placement may be read as several different tuples. Its
        # owning square is stable until that specific key is replaced.
        if key in self._order:
            return self._order[key]
        if key in self._edits:
            return self._edits[key]
        return self.squares.get((key[0] >> 6, key[1] >> 6))

    def __setitem__(self, key, value):
        x, z, level, loc_id = key
        if key not in self._order:
            if self._record(key) is not None and self._edits.get(key, True) is not None:
                self._edits[key] = value
                return
            self._count += 1
            self._writes.setdefault((x >> 3, z >> 3, level), {})[key] = self._sequence
            self._sequence += 1
        self._order[key] = value

    def __delitem__(self, key):
        x, z, level, loc_id = key
        if key in self._order:
            del self._order[key]
            coords = x >> 3, z >> 3, level
            keys = self._writes[coords]
            del keys[key]
            if not keys:
                del self._writes[coords]
        elif self._record(key) is not None and self._edits.get(key, True) is not None:
            self._edits[key] = None
        else:
            raise KeyError(key)
        self._count -= 1

    def _packed(self, mx, mz, square, zone=None):
        if zone is not None:
            offsets = square.zones.get(zone, ())
        elif self.walls:
            offsets = square.walls
        else:
            offsets = range(len(square.records))
        for i in offsets:
            record = square.records[i]
            if self.walls and not record & 0xff00:
                continue
            key = _unpack(mx, mz, record >> 16)
            if not self._edits or self._edits.get(key, True) is not None:
                yield key, record

    def items(self):
        for key, value in self._order.items():
            if len(key) == 2:
                for coords, record in self._packed(*key, value):
                    yield coords, self._edits[coords] if coords in self._edits else self._value(record)
            else:
                yield key, value

    def __iter__(self):
        for key, value in self._order.items():
            if len(key) == 2:
                for coords, _ in self._packed(*key, value):
                    yield coords
            else:
                yield key

    def keys_for_id(self, loc_id):
        """Find transition partners without unpacking the entire static world.

        Cache ID deltas keep records grouped by increasing ID. Coordinates
        within a group need not be ordered. Preserve insertion order for ties.
        """
        lower = loc_id << 30
        for key, value in self._order.items():
            if len(key) == 4:
                if key[3] == loc_id:
                    yield key
                continue
            records = value.records
            for i in range(bisect_left(records, lower), len(records)):
                record = records[i]
                if record >> 30 != loc_id:
                    break
                if self.walls and not record & 0xff00:
                    continue
                coords = _unpack(*key, record >> 16)
                if self._edits.get(coords, True) is not None:
                    yield coords

    def _runtime_keys(self, x0, z0, x1, z1, levels):
        # Slot bases are zone aligned, but commonly straddle four squares.
        # Keep placement order across zones for nearest-loc tie breaking.
        if not self._writes:
            return
        buckets = []
        for zx in range(x0 >> 3, ((x1 - 1) >> 3) + 1):
            for zz in range(z0 >> 3, ((z1 - 1) >> 3) + 1):
                for level in levels:
                    bucket = self._writes.get((zx, zz, level))
                    if bucket:
                        buckets.append(bucket.items())
        for key, _ in merge(*buckets, key=itemgetter(1)):
            if x0 <= key[0] < x1 and z0 <= key[1] < z1:
                yield key

    def square_items(self, mx, mz, *, zone=None):
        """Live placements in one 64x64 square, optionally one plane-specific zone."""
        square = self.squares.get((mx, mz))
        if square is not None:
            for key, record in self._packed(mx, mz, square, zone):
                yield key, self._edits[key] if key in self._edits else self._value(record)
        if zone is None:
            x, z = mx << 6, mz << 6
            keys = self._runtime_keys(x, z, x + 64, z + 64, range(4))
        else:
            coords = (mx << 3) | ((zone >> 3) & 7), (mz << 3) | (zone & 7), zone >> 6
            keys = self._writes.get(coords, ())
        for key in keys:
            yield key, self._order[key]

    def zone_items(self, zx, zz, level):
        """Live placements in one 8x8 zone on one plane."""
        return self.square_items(zx >> 3, zz >> 3, zone=_zone(zx << 3, zz << 3, level))

    def clear_instance(self, x0, z0, x1, z1):
        """Drop all writes in a zone-aligned slot, including later replacements."""
        for zx in range(x0 >> 3, x1 >> 3):
            for zz in range(z0 >> 3, z1 >> 3):
                for level in range(4):
                    keys = self._writes.pop((zx, zz, level), ())
                    for key in keys:
                        del self._order[key]
                    self._count -= len(keys)


def square_items(index, mx, mz):
    """Standalone dicts need a local snapshot before writing the destination."""
    if isinstance(index, LocIndex):
        return index.square_items(mx, mz)
    return [(key, value) for key, value in index.items()
            if key[0] >> 6 == mx and key[1] >> 6 == mz]


def instance_items(index, x0, z0, x1, z1, level):
    """One plane in a half-open instance rectangle, in original placement order."""
    if isinstance(index, LocIndex):
        return ((key, index[key]) for key in index._runtime_keys(x0, z0, x1, z1, (level,)))
    return ((key, value) for key, value in index.items()
            if key[2] == level and x0 <= key[0] < x1 and z0 <= key[1] < z1)


def zone_items(index, zx, zz, level):
    """Iterate one zone on a shared map view or a standalone LocWorld dict."""
    if isinstance(index, LocIndex):
        return index.zone_items(zx, zz, level)
    return ((key, value) for key, value in index.items()
            if key[0] >> 3 == zx and key[1] >> 3 == zz and key[2] == level)
