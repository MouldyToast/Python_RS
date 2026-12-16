"""World-local area membership at tile, zone and map-square granularity."""
from collections.abc import Iterable, Set

from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.util.fast_pack import FastPack
from engine.map.zone.zone_key import ZoneKey


class _PackedAreaMap:
    AREA_BIT_COUNT = 15
    AREA_BIT_MASK = (1 << AREA_BIT_COUNT) - 1
    SLOT_4_OFFSET = 3 * AREA_BIT_COUNT
    # The pinned AreaIndex places the flag inside the fourth encoded ID.
    OVERFLOW_FLAG_OFFSET = SLOT_4_OFFSET + 1
    OVERFLOW_BIT_FLAG = 1 << OVERFLOW_FLAG_OFFSET

    def __init__(self):
        self._areas: dict[int, int] = {}
        self._overflow: dict[int, int] = {}

    def register(self, key: int, areas: list[int]) -> None:
        if key in self._areas:
            raise ValueError(f"Key already registered: {key}")
        if not areas:
            raise ValueError("At least one area is required.")
        packed = sum(value << (i * self.AREA_BIT_COUNT) for i, value in enumerate(areas[:4]))
        if len(areas) == 5:
            packed |= self.OVERFLOW_BIT_FLAG
            self._overflow[key] = areas[4]
        self._areas[key] = packed

    def get(self, key: int, dest: list[int]) -> None:
        packed = self._areas.get(key, 0)
        if not packed:
            return
        for shift in range(0, self.SLOT_4_OFFSET + 1, self.AREA_BIT_COUNT):
            value = (packed >> shift) & self.AREA_BIT_MASK
            if value:
                dest.append(value - 1)
        if packed & self.OVERFLOW_BIT_FLAG:
            dest.append(self._overflow.get(key, 0) - 1)


class AreaIndex:
    MAX_AREAS_PER_KEY = 5

    def __init__(self):
        self._coord_areas = _PackedAreaMap()
        self._zone_areas = _PackedAreaMap()
        self._map_square_areas = _PackedAreaMap()
        self._parent_areas: dict[int, dict[int, None]] = {}
        self._excludes: dict[int, Set[int]] = {}

    def register_all(self, key: CoordGrid | ZoneKey | MapSquareKey, areas: Iterable[int]) -> None:
        if isinstance(key, CoordGrid):
            target, packed = self._coord_areas, key.packed
        elif isinstance(key, ZoneKey):
            target, packed = self._zone_areas, key.packed
        elif isinstance(key, MapSquareKey):
            target, packed = self._map_square_areas, key.id
        else:
            raise TypeError(f"Unsupported area key: {key!r}")

        encoded = []
        for area in areas:
            if len(encoded) == self.MAX_AREAS_PER_KEY:
                raise ValueError(f"Can only register up to {self.MAX_AREAS_PER_KEY} areas: {key}")
            if not 0 <= area < 32767:
                raise ValueError(f"Area id must be in range [0..32766]. ({area})")
            encoded.append(area + 1)
        target.register(packed, encoded)

    def put_areas(self, coord: CoordGrid, dest: list[int]) -> None:
        self._coord_areas.get(coord.packed, dest)
        self._zone_areas.get(FastPack.zone_key(coord), dest)
        self._map_square_areas.get(FastPack.map_square_key(coord), dest)

    def put_areas_including_parents(self, coord: CoordGrid, dest: list[int]) -> None:
        self.put_areas(coord, dest)
        queue = dest.copy()
        visited = set(dest)
        while queue:
            for parent in self.get_parents(queue.pop()) or ():
                if parent not in visited:
                    visited.add(parent)
                    dest.append(parent)
                    queue.append(parent)

        # Exclusions must all see the same membership, including other removed areas.
        if self._excludes:
            dest[:] = [area for area in dest if not self.is_excluded_by(area, dest)]

    def is_excluded_by(self, area: int, present_areas: list[int]) -> bool:
        excluded = self._excludes.get(area)
        return excluded is not None and any(other in excluded for other in present_areas)

    def register_includes(self, area: int, includes: Iterable[int]) -> None:
        for child in includes:
            self._parent_areas.setdefault(child, {})[area] = None

    def register_excludes(self, area: int, excludes: Set[int]) -> None:
        self._excludes[area] = excludes

    def get_parents(self, area: int) -> Set[int] | None:
        parents = self._parent_areas.get(area)
        return parents.keys() if parents is not None else None

    def get_includes(self, area: int) -> Set[int] | None:
        # registerIncludes in the pinned source only populates the reverse index.
        return None

    def get_excludes(self, area: int) -> Set[int] | None:
        return self._excludes.get(area)
