"""Placement index for the TSPS LocTeleports catalog."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).with_name("data")


class LocTeleports:
    def __init__(self, path=DATA_DIR / "loc-teleports.json"):
        rows = json.loads(path.read_text(encoding="utf-8"))["locs"]
        self._entries = {}
        for row in rows:
            # TSPS y is north/south and z is the plane.
            key = (row["x"], row["y"], row["z"], row["op"])
            if key in self._entries:
                raise ValueError(f"Duplicate loc teleport placement and option: {key}")
            self._entries[key] = row

    def __iter__(self):
        return iter(self._entries.values())

    def entry_for(self, x, z, level, op, loc_id):
        entry = self._entries.get((x, z, level, op))
        return entry if entry is not None and entry["id"] == loc_id else None
