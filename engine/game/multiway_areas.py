import json
import logging
import math
import os
import time
from pathlib import Path

logger = logging.getLogger("rsprox.multiway")


def _clip(vertices, axis, boundary, keep_greater):
    result = []
    for i, point in enumerate(vertices):
        previous = vertices[i - 1]
        start, end = previous[axis], point[axis]
        inside = end >= boundary if keep_greater else end <= boundary
        was_inside = start >= boundary if keep_greater else start <= boundary
        if inside != was_inside:
            fraction = (boundary - start) / (end - start)
            other = 1 - axis
            crossing = previous[other] + fraction * (point[other] - previous[other])
            rounded = math.floor(crossing + 0.5)
            result.append((boundary, rounded) if axis == 0 else (rounded, boundary))
        if inside:
            result.append(point)
    return result


class PolygonAreaIndex:
    def __init__(self):
        self._index = {}

    def contains(self, x, z, level):
        mask = self._index.get((x >> 6, z >> 6, level), 0)
        return bool(mask & (1 << (((z & 63) << 6) | (x & 63))))

    def add_clipped_polygon(self, vertices, levels):
        xs, zs = zip(*vertices)
        rows = range(min(zs) & ~63, max(zs) + 1, 64)
        for west in range(min(xs) & ~63, max(xs) + 1, 64):
            strip = _clip(vertices, 0, west, True)
            strip = _clip(strip, 0, west + 63, False)
            for south in rows:
                square = _clip(strip, 1, south, True)
                square = _clip(square, 1, south + 63, False)
                if square:
                    self._fill_polygon(list(dict.fromkeys(square)), levels)

    def _set_tile(self, x, z, level):
        key = (x >> 6, z >> 6, level)
        self._index[key] = self._index.get(key, 0) \
            | (1 << (((z & 63) << 6) | (x & 63)))

    def _set_span(self, x1, x2, z, level):
        x = x1
        while x <= x2:
            run_end = min(x2, x | 63)
            key = (x >> 6, z >> 6, level)
            start_bit = ((z & 63) << 6) | (x & 63)
            run_len = run_end - x + 1
            self._index[key] = self._index.get(key, 0) \
                | (((1 << run_len) - 1) << start_bit)
            x = run_end + 1

    def _fill_polygon(self, verts, levels):
        n = len(verts)

        if n == 1:
            for level in levels:
                self._set_tile(verts[0][0], verts[0][1], level)
            return

        edge_buckets = {}
        min_z = None
        max_z = None
        for i in range(n):
            x1, z1 = verts[i]
            x2, z2 = verts[(i + 1) % n]
            self._bresenham(x1, z1, x2, z2, levels)
            if z1 == z2:
                continue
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
            return

        active = []
        for z in range(min_z, max_z + 1):
            active.extend(edge_buckets.get(z, ()))
            active.sort(key=lambda e: e[0])
            winding = 0
            prev_x = 0.0
            for edge in active:
                cx = edge[0]
                if winding:
                    for level in levels:
                        self._set_span(math.ceil(prev_x), math.floor(cx), z, level)
                winding += edge[3]
                edge[0] += edge[1]
                prev_x = cx
            active = [e for e in active if e[2] != z]

    def _bresenham(self, x1, z1, x2, z2, levels):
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


class MultiwayAreaIndex(PolygonAreaIndex):
    def __init__(self):
        super().__init__()
        self.entry_count = 0
        self.polygon_count = 0
        self.tile_count = 0
        self.loaded = False

    def load(self, path):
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

        self.tile_count = sum(mask.bit_count() for mask in self._index.values())
        self.loaded = True
        logger.info(
            f"Multiway areas: {self.entry_count} entries, "
            f"{self.polygon_count} polygons -> {self.tile_count} tiles "
            f"in {len(self._index)} mapsquare-levels "
            f"({time.time() - t0:.2f}s)")
        return self


_index = None


def init_multiway_areas(path=None):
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
    return _index is not None and _index.contains(x, z, level)
