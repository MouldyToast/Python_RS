"""Placement-based loc routes, following TSPS LocTeleports at d0aa2a86."""

import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

_CATALOG_PATH = Path(__file__).resolve().parents[3] / "data/transports/loc_transitions.json"


def _distance(first, second):
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


class LocTransitions:
    def __init__(self, entries):
        self.placed = {}
        self.variants = {}
        self.placed_options = defaultdict(set)
        self.recorded = {}
        for entry in entries:
            loc_id = entry["id"]
            action = entry["option"].lower()
            if "x" in entry:
                slot = entry["op"]
                key = loc_id, slot, entry["x"], entry["y"], entry["z"]
                if key in self.placed:
                    raise ValueError(f"Duplicate loc transition for {key}")
                self.placed[key] = entry
                self.placed_options[loc_id].add((slot, action))
                for physical_id, visible_id in entry.get("cacheStates", ()):
                    if visible_id != loc_id:
                        variant = visible_id, physical_id, *key[1:]
                        self.variants[variant] = entry
                        self.placed_options[visible_id].add((slot, action))
            else:
                self.recorded[loc_id, action] = entry

    def entry_for(self, info, slot, plane):
        coordinates = info["x"], info["z"], plane
        entry = self.placed.get((info["id"], slot, *coordinates))
        if entry is None and "base_id" in info:
            entry = self.variants.get((info["id"], info["base_id"], slot, *coordinates))
        return entry

    def recorded_destination(self, info, action, position, *, climb=False):
        entry = self.recorded.get((info["id"], action))
        if entry is None and "base_id" in info:
            entry = self.recorded.get((info["base_id"], action))
        if entry is None or bool(entry.get("climb")) != climb:
            return None
        if not climb and "to" in entry:
            return tuple(entry["to"])
        if not climb and "offset" in entry:
            return _offset(position, entry["offset"])
        clicked = info["x"], info["z"]
        best = None
        best_distance = float("inf")
        for side in entry.get("sides", ()):
            origin = side["from"]
            if origin[2] != position[2]:
                continue
            player_distance = _distance(origin, position)
            loc_distance = _distance(origin, clicked)
            distance = min(player_distance, loc_distance)
            if (player_distance <= 2 or loc_distance <= 4) and distance < best_distance:
                best = side
                best_distance = distance
        if best is None:
            return None
        if "offset" in entry:
            return _offset(position, entry["offset"])
        return tuple(entry.get("to", best["to"]))


def _offset(position, offset):
    return tuple(coordinate + delta for coordinate, delta in zip(position, offset))


def destination_for(entry, position):
    if "to" in entry:
        return tuple(entry["to"])
    sides = entry.get("sides", ())
    if sides:
        side = min(sides, key=lambda side: max(
            abs(position[0] - side["from"][0]),
            abs(position[1] - side["from"][1]),
        ))
        return tuple(side["to"])
    return None


@lru_cache(maxsize=1)
def load_transitions():
    with _CATALOG_PATH.open(encoding="utf-8") as source:
        return LocTransitions(json.load(source)["locs"])
