"""
World multiway (multi-combat) area index — engine/game/multiway_areas.py

Static-map multi-combat zones for the OVERWORLD, ported from rsmod's
polygon area system.  This is the world layer only — instanced regions
(x >= 6400) keep their own per-spec multiway flag and are deliberately
NOT covered here.  The unified check that consults both layers lives in
api/areas/multiway.py.

rsmod source chain this mirrors:
    multiway.json          api/cache-enricher/.../map/area/multiway.json
                           (131 named entries, 147 polygons, absolute
                           world coords, explicit level lists)
    PolygonMapSquareBuilder engine/game/.../area/polygon/ — Bresenham
                           edge rasterisation + non-zero-winding
                           scanline interior fill
    AreaIndex / AreaChecker runtime coord -> area lookup

Divergences (deliberate simplifications):
  * rsmod clips polygons per map square at pack time, then promotes
    full zones / full map squares to coarser index tiers.  We fill the
    whole polygon directly in world coords at boot (same union) and
    store a flat per-(mapsquare, level) bitmask — the tiering is a pure
    lookup optimisation we don't need at our player counts.
  * No cache packing — the JSON is read directly at boot (~1 s fill).

Fill semantics (matches rsmod exactly where it matters):
  * Every edge is rasterised with Bresenham, endpoints inclusive, so
    boundary tiles are always in the area even when the tile-centre
    winding test would exclude them.
  * Interior uses a scanline at z + 0.5 (never intersects an integer
    vertex) with the NON-ZERO winding rule, filling tiles whose centre
    x + 0.5 lies inside.

Storage:
    _index : {(msx, msz, level): int}   4096-bit mask per 64x64 square
             bit = (z & 63) * 64 + (x & 63)   (row-major — horizontal
             spans are contiguous bit runs, so scanline insert is a
             single shift/or per span)

Usage:
    from engine.game.multiway_areas import (
        init_multiway_areas, get_multiway_areas)

    idx = init_multiway_areas()          # boot (game_server.__init__)
    idx.in_multiway_area(x, z, level)    # runtime point test

Data file resolution order:
    $MULTIWAY_JSON_PATH  ->  DATA_DIR/multiway.json
"""

import json
import logging
import math
import os
import time
from pathlib import Path

logger = logging.getLogger("rsprox.multiway")


class MultiwayAreaIndex:
    """Precomputed tile-level membership for all world multiway areas."""

    def __init__(self):
        # {(msx, msz, level): int bitmask over 64*64 tiles}
        self._index = {}
        self.entry_count = 0
        self.polygon_count = 0
        self.tile_count = 0
        self.loaded = False

    # ------------------------------------------------------------------
    # Runtime lookup
    # ------------------------------------------------------------------

    def in_multiway_area(self, x, z, level):
        """True if world tile (x, z, level) lies in a multiway area.

        Instanced coords (x >= 6400) always return False — the JSON
        only describes the static map, and the instance layer carries
        its own multiway flag (api/areas/multiway.py combines them).
        """
        mask = self._index.get((x >> 6, z >> 6, level))
        if mask is None:
            return False
        return (mask >> (((z & 63) << 6) | (x & 63))) & 1 == 1

    # ------------------------------------------------------------------
    # Boot-time build
    # ------------------------------------------------------------------

    def load(self, path):
        """Rasterise every polygon in multiway.json into the index."""
        t0 = time.time()
        with open(path, "r", encoding="utf-8") as f:
            entries = json.load(f)

        for entry in entries:
            levels = entry.get("levels") or [0]
            for poly in entry.get("polygons", ()):
                verts = [(v["x"], v["z"]) for v in poly["vertices"]]
                if not verts:
                    continue
                self._fill_polygon(verts, levels)
                self.polygon_count += 1
            self.entry_count += 1

        self.tile_count = sum(bin(m).count("1")
                              for m in self._index.values())
        self.loaded = True
        logger.info(
            f"Multiway areas: {self.entry_count} entries, "
            f"{self.polygon_count} polygons -> {self.tile_count} tiles "
            f"in {len(self._index)} mapsquare-levels "
            f"({time.time() - t0:.2f}s)")
        return self

    # -- rasterisation -------------------------------------------------

    def _set_tile(self, x, z, level):
        key = (x >> 6, z >> 6, level)
        self._index[key] = self._index.get(key, 0) \
            | (1 << (((z & 63) << 6) | (x & 63)))

    def _set_span(self, x1, x2, z, level):
        """OR a horizontal run [x1, x2] into the index, split on
        mapsquare boundaries so each piece is one contiguous bit run."""
        if x2 < x1:
            return
        x = x1
        while x <= x2:
            ms_end = (x | 63)                 # last x in this mapsquare
            run_end = min(x2, ms_end)
            key = (x >> 6, z >> 6, level)
            start_bit = ((z & 63) << 6) | (x & 63)
            run_len = run_end - x + 1
            self._index[key] = self._index.get(key, 0) \
                | (((1 << run_len) - 1) << start_bit)
            x = run_end + 1

    def _fill_polygon(self, verts, levels):
        """Boundary (Bresenham, rsmod fillBresenhamLine) + interior
        (non-zero winding scanline, rsmod fillPolygon)."""
        n = len(verts)

        # Single-tile polygon (rsmod closeSingleTilePolygon).
        if n == 1:
            for level in levels:
                self._set_tile(verts[0][0], verts[0][1], level)
            return

        # -- boundary --
        for i in range(n):
            x1, z1 = verts[i]
            x2, z2 = verts[(i + 1) % n]
            self._bresenham(x1, z1, x2, z2, levels)

        # -- interior: rsmod fillPolygon, direct port --------------------
        # Active Edge Table, non-zero winding.  Each non-horizontal
        # edge is active on rows [zMin, zMax-1] (half-open at the top,
        # so a vertex row shared by two edges is counted once), sampled
        # at its integer-z intersection and advanced by invSlope per
        # row.  Spans fill ceil(prevX)..floor(cx) INCLUSIVE — tiles
        # whose x sits exactly on an edge intersection are in.
        edge_buckets = {}                # zMin -> [ [x, inv_slope, z_max, wind] ]
        min_z = None
        max_z = None
        for i in range(n):
            x1, z1 = verts[i]
            x2, z2 = verts[(i + 1) % n]
            if z1 == z2:
                continue                 # horizontal edge
            if z1 < z2:
                z_min, z_max, x0, wind = z1, z2 - 1, float(x1), 1
            else:
                z_min, z_max, x0, wind = z2, z1 - 1, float(x2), -1
            inv_slope = (x2 - x1) / (z2 - z1)
            edge_buckets.setdefault(z_min, []).append(
                [x0, inv_slope, z_max, wind])
            min_z = z_min if min_z is None else min(min_z, z_min)
            max_z = z_max if max_z is None else max(max_z, z_max)

        if min_z is None:
            return                       # all edges horizontal

        active = []
        for z in range(min_z, max_z + 1):
            active.extend(edge_buckets.get(z, ()))
            active.sort(key=lambda e: e[0])
            winding = 0
            prev_x = 0.0
            for edge in active:
                cx = edge[0]
                if winding != 0:
                    x_start = math.ceil(prev_x)
                    x_end = math.floor(cx)
                    if x_start <= x_end:
                        for level in levels:
                            self._set_span(x_start, x_end, z, level)
                winding += edge[3]
                edge[0] += edge[1]       # advance to next row
                prev_x = cx
            active = [e for e in active if e[2] != z]

    def _bresenham(self, x1, z1, x2, z2, levels):
        """rsmod PolygonBuilder.fillBresenhamLine, endpoints inclusive
        (horizontal / vertical lines are just the degenerate cases)."""
        dx = abs(x2 - x1)
        dz = abs(z2 - z1)
        sx = (x2 > x1) - (x2 < x1)
        sz = (z2 > z1) - (z2 < z1)
        x, z = x1, z1
        err = dx - dz
        while True:
            for level in levels:
                self._set_tile(x, z, level)
            if x == x2 and z == z2:
                return
            e2 = err * 2
            if e2 > -dz:
                err -= dz
                x += sx
            if e2 < dx:
                err += dx
                z += sz


# ---------------------------------------------------------------------------
# Module singleton (same pattern as engine.game.ground_obj)
# ---------------------------------------------------------------------------

_index = None


def init_multiway_areas(path=None):
    """Build the world multiway index at boot.  Missing data file is a
    warning, not a crash — the world just stays single-combat."""
    global _index
    _index = MultiwayAreaIndex()

    if path is None:
        env = os.environ.get("MULTIWAY_JSON_PATH")
        if env:
            path = Path(env)
        else:
            from config import DATA_DIR
            path = DATA_DIR / "multiway.json"

    path = Path(path)
    if path.exists():
        _index.load(path)
    else:
        logger.warning(
            f"multiway.json not found at {path} — world stays "
            f"single-combat (instances unaffected)")
    return _index


def get_multiway_areas():
    return _index


def in_multiway_area(x, z, level):
    """Convenience point test — False before init / without data."""
    return _index is not None and _index.in_multiway_area(x, z, level)
