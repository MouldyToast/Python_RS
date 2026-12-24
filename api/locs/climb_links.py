"""Resolve the two ends of a climb from the cache map, as in TSPS ClimbLinks.js."""

import json
from pathlib import Path
from typing import NamedTuple

from api.instances.instance_region import in_instance_area
from engine.map.zone_loc_map import instance_items
from engine.routefinder.collision_flags import BLOCK_WALK, GROUND_DECOR, LOC
from engine.routefinder.reach_strategy import footprint_distance, reached

UP, DOWN = 1, -1
UP_OPTIONS = frozenset(("climb-up", "climb up", "walk-up", "ascend", "top-floor"))
DOWN_OPTIONS = frozenset(("climb-down", "climb down", "walk-down", "descend", "bottom-floor"))
STANDARD_OPTIONS = UP_OPTIONS | DOWN_OPTIONS | {"climb"}
LEGACY_UP = frozenset(("go-up", "crawl-up"))
LEGACY_DOWN = frozenset(("go-down", "crawl-down", "jump-down"))
CLIMB_OPTIONS = STANDARD_OPTIONS | LEGACY_UP | LEGACY_DOWN
UNDERGROUND_OFFSET = 6400
SEARCH_RADIUS = 4
MAX_PLANE = 3
CARDINAL = ((0, 1), (1, 0), (0, -1), (-1, 0))
CLIMB_NAMES = frozenset((
    "Ladder", "ladder", "Staircase", "Stairs", "Steps", "Trapdoor", "Manhole", "Spiral staircase",
    "Vine ladder", "Ship's ladder", "Bamboo Ladder", "Metal ladder", "Iron ladder", "Rope ladder",
    "Stone ladder", "Stone Ladder", "Copper Ladder", "Tower ladder", "Boney ladder", "Kings' ladder",
    "Troll ladder", "Ladder top", "Rope", "Climbing rope", "Escape rope", "Anchor rope", "Rope anchor",
    "Old ruin entrance", "Exit", "Stairs up", "Stairs down", "Wooden Stair", "Stone Staircase",
    "Crystal Staircase", "Crypt staircase", "Broken stairs", "Cellar stairs", "Stairwell",
))


class PlacedLoc(NamedTuple):
    id: int
    x: int
    z: int
    plane: int
    shape: int
    angle: int


class ClimbLink(NamedTuple):
    direction: int
    other: tuple[int, int, int, int]
    landing: tuple[int, int, int] | None


def _read_links():
    path = Path(__file__).resolve().parents[2] / "data/transports/climb_links.json"
    data = json.loads(path.read_text(encoding="utf-8"))

    def placement(entry):
        # TSPS y is Python_RS z. TSPS z is the plane.
        return entry["id"], entry["x"], entry["y"], entry["z"]

    links = {}
    for pair in data["pairs"]:
        up, down = placement(pair["up"]), placement(pair["down"])
        for start, end, direction, key in ((up, down, UP, "landing"), (down, up, DOWN, "downLanding")):
            tile = pair.get(key)
            landing = (tile["x"], tile["y"], tile["z"]) if tile else None
            links[start] = ClimbLink(direction, end, landing)
    return links, {int(id_): text for id_, text in data["messages"].items() if id_.isdigit()}


DECLARED_LINKS, CLIMB_MESSAGES = _read_links()


class ClimbLinks:
    def __init__(self, world, map_loader):
        self.world = world
        self.map_loader = map_loader

    def placed(self, id_, x, z, plane):
        shape, angle = self.world.live_loc_is(x, z, plane, id_)
        if shape is not None:
            return PlacedLoc(id_, x, z, plane, shape, angle)
        return None

    def _type(self, loc):
        return self.world.loc_types.get(loc.id, {})

    def _climbs(self, loc, direction):
        wanted = UP_OPTIONS if direction == UP else DOWN_OPTIONS
        return any(op.lower() in wanted or op.lower() == "climb"
                   for op in self._type(loc).get("ops", {}).values())

    def _footprint(self, loc):
        definition = self._type(loc)
        width, length = definition.get("width", 1), definition.get("length", 1)
        if loc.angle & 1:
            width, length = length, width
        return loc.x, loc.z, max(1, width), max(1, length)

    def _around(self, x, z, plane, radius):
        if not 0 <= plane <= MAX_PLANE:
            return ()
        if in_instance_area(x):
            # Template copies share the placement lookup but have no base-cache square.
            items = instance_items(self.world.loc_angles, x - radius, z - radius,
                                   x + radius + 1, z + radius + 1, plane)
            keys = (key for key, _ in items)
        else:
            self.map_loader.load_area(x, z, radius)
            keys = self.map_loader.nearby_loc_keys(x, z, plane, radius)
        found = {}
        for lx, lz, level, id_ in keys:
            loc = self.placed(id_, lx, lz, level)
            if loc:
                found[loc[:4]] = loc
        for lx in range(x - radius, x + radius + 1):
            for lz in range(z - radius, z + radius + 1):
                for id_, shape, angle in self.world.dynamic_locs_at(lx, lz, plane):
                    loc = PlacedLoc(id_, lx, lz, plane, shape, angle)
                    found[loc[:4]] = loc
        return sorted(found.values(), key=lambda loc: (loc.x, loc.z))

    def _on_footprint(self, loc, plane):
        x, z, w, l = self._footprint(loc)
        for lx in range(x, x + w):
            for lz in range(z, z + l):
                yield from self._around(lx, lz, plane, 0)

    def _inert_segment(self, loc, plane):
        name = self._type(loc).get("name")
        if not name:
            return False
        return any(self._type(candidate).get("name") == name
                   and not self._climbs(candidate, UP) and not self._climbs(candidate, DOWN)
                   for candidate in self._on_footprint(loc, plane))

    def other_end(self, loc, direction):
        declared = DECLARED_LINKS.get(loc[:4])
        if declared:
            if declared.direction != direction:
                return None
            id_, x, z, plane = declared.other
            return next((end for end in self._around(x, z, plane, 0) if end.id == id_), None)

        _, _, width, length = self._footprint(loc)
        cx, cz = loc.x + (width >> 1), loc.z + (length >> 1)

        def nearest(candidates, x, z):
            return min((candidate for candidate in candidates if self._climbs(candidate, -direction)),
                       key=lambda end: footprint_distance(x, z, *self._footprint(end)), default=None)

        if not in_instance_area(loc.x):
            if direction == UP and loc.z >= UNDERGROUND_OFFSET:
                surface = cz - UNDERGROUND_OFFSET
                end = nearest(self._around(cx, surface, 0, SEARCH_RADIUS), cx, surface)
                if end:
                    return end
            if direction == DOWN and loc.plane == 0:
                if loc.z >= UNDERGROUND_OFFSET:
                    return None
                underground = cz + UNDERGROUND_OFFSET
                return nearest(self._around(cx, underground, 0, SEARCH_RADIUS), cx, underground)

        plane = loc.plane + direction
        end = nearest(self._around(cx, cz, plane, SEARCH_RADIUS + 1), cx, cz)
        while end is None and 0 <= plane <= MAX_PLANE and self._inert_segment(loc, plane):
            plane += direction
            end = nearest(self._on_footprint(loc, plane), cx, cz)
        return end

    def _landing(self, loc, hint_x, hint_z):
        definition = self._type(loc)
        area = self._footprint(loc)
        x, z, width, length = area
        plane = loc.plane
        collision = self.world.collision
        if not in_instance_area(x):
            self.map_loader.load_area(x, z, max(width, length))
        candidates = []
        for lx in range(x - 1, x + width + 1):
            for lz in range(z - 1, z + length + 1):
                if footprint_distance(lx, lz, *area) != 1:
                    continue
                if collision.get(lx, lz, plane) & (BLOCK_WALK | GROUND_DECOR | LOC):
                    continue
                if not reached(collision, plane, lx, lz, x, z, definition.get("width", 1),
                               definition.get("length", 1), 1, loc.angle, loc.shape,
                               definition.get("force_approach_flags", 0)):
                    continue
                open_tile = any(self.map_loader.can_travel(plane, lx, lz, dx, dz) for dx, dz in CARDINAL)
                candidates.append((not open_tile, abs(lx - hint_x) + abs(lz - hint_z), lx, lz))
        if candidates:
            _, _, lx, lz = min(candidates)
            return lx, lz, plane
        return None

    def destination(self, loc, direction, start, *, to_end=False):
        if not loc or not self._climbs(loc, direction):
            return None
        px, pz, _ = start
        declared = DECLARED_LINKS.get(loc[:4])
        if declared and declared.direction == direction and declared.landing:
            return declared.landing
        end = self.other_end(loc, direction)
        if end is None:
            return None

        for _ in range(MAX_PLANE):
            if not to_end or not self._climbs(end, direction):
                break
            next_end = self.other_end(end, direction)
            if next_end is None:
                break
            end = next_end

        shift = end.z - loc.z
        return self._landing(end, px, pz + shift if abs(shift) >= UNDERGROUND_OFFSET // 2 else pz)

    def adjacent_floor(self, loc, direction, name, start):
        plane = loc.plane + direction
        if any(self._type(end).get("name") == name for end in self._around(loc.x, loc.z, plane, 1)):
            return start[0], start[1], plane
        return None
