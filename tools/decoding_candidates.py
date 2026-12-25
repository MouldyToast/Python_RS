"""Offline Stage 7D experiments for static world preparation only."""
from struct import error as StructError

from api.cache.cache_store import read_incr_short_smart, read_short_smart
from engine.map import map_loader as maps
from engine.map.zone_loc_map import ZoneLocMap
from engine.routefinder.collision_flags import LEVEL_COUNT, MAP_SQUARE_SIZE, TILE_LINK_BELOW
from engine.routefinder.loc_collision import add_static_loc


class CountedSquare(ZoneLocMap):
    """Every timed variant counts applied walls here, before key coalescing."""
    __slots__ = ('wall_count',)

    def __init__(self):
        super().__init__()
        self.wall_count = 0

    def add(self, positions, x, z, level, loc_id, shape, angle):
        if shape in (0, 1, 2, 3, 9):
            self.wall_count += 1
        ZoneLocMap.add(self, positions, x, z, level, loc_id, shape, angle)


def stage7c(data):
    """
    Decode the plain loc file after group decompression and splitting.
    Returns list of (loc_id, local_x, local_z, level, shape, angle).
    """
    locs = []
    pos = 0
    curr_loc_id = -1

    while pos < len(data):
        offset, pos = read_incr_short_smart(data, pos)
        if offset == 0:
            if pos != len(data):
                raise ValueError("data after scenery terminator")
            return locs
        curr_loc_id += offset

        local_coords = 0
        while pos < len(data):
            diff, pos = read_short_smart(data, pos)
            if diff == 0:
                break
            local_coords += diff - 1
            if local_coords >= LEVEL_COUNT * MAP_SQUARE_SIZE ** 2:
                raise ValueError("scenery position outside map square")

            attribs = data[pos]; pos += 1
            shape = attribs >> 2
            angle = attribs & 0x3
            local_z = local_coords & 0x3F
            local_x = (local_coords >> 6) & 0x3F
            level = (local_coords >> 12) & 0x3
            locs.append((curr_loc_id, local_x, local_z, level, shape, angle))

    if data:
        raise ValueError("unterminated scenery")
    return locs


def runs(data):
    """Yield a full ID and its 14-bit coordinates plus 8-bit attributes."""
    pos, end, loc_id = 0, len(data), -1
    while pos < end:
        delta, pos = read_incr_short_smart(data, pos)
        if not delta:
            if pos != end:
                raise ValueError("data after scenery terminator")
            return
        loc_id += delta
        coord = 0
        records = []
        while pos < end:
            diff = data[pos]
            if diff < 128:
                pos += 1
            else:
                diff, pos = read_short_smart(data, pos)
            if not diff:
                break
            coord += diff - 1
            if coord >= 16384:
                raise ValueError("scenery position outside map square")
            records.append((coord << 8) | data[pos])
            pos += 1
        if records:
            yield loc_id, records
    if data:
        raise ValueError("unterminated scenery")


class Batch:
    """Private to one square. Deferred decoders know the count only on exhaustion."""
    __slots__ = ('source', 'decoded')

    def __init__(self, source):
        self.source = source
        self.decoded = 0


def grouped(data):
    return Batch(list(runs(data)))


def streamed(data):
    return Batch(runs(data))


def apply_runs(key, bridges, locs, collision, square, lookup):
    base_x, base_z = key[0] * 64, key[1] * 64
    positions = {}
    count = missing = 0
    store = square.add
    for loc_id, records in locs.source:
        locs.decoded += len(records)
        definition = lookup(loc_id)
        if definition is None:
            missing += len(records)
            continue
        width, length = definition['width'], definition['length']
        walk, projectiles = definition['block_walk'], definition['block_range']
        route = definition['break_route_finding']
        for record in records:
            coord = record >> 8
            level = coord >> 12
            if bridges[coord & 4095] & TILE_LINK_BELOW:
                if not level:
                    continue
                level -= 1
            x, z = (coord >> 6) & 63, coord & 63
            shape, angle = (record >> 2) & 63, record & 3
            add_static_loc(collision, base_x + x, base_z + z, level, width, length,
                           shape, angle, walk, projectiles, route)
            store(positions, x, z, level, loc_id, shape, angle)
            count += 1
    return count, missing


def fused(key, bridges, locs, collision, square, lookup):
    """Decode directly into private structures. Validate even skipped placements."""
    data = locs.source
    pos, end, loc_id = 0, len(data), -1
    base_x, base_z = key[0] * 64, key[1] * 64
    positions = {}
    count = missing = below = 0
    store = square.add
    while pos < end:
        delta, pos = read_incr_short_smart(data, pos)
        if not delta:
            if pos != end:
                raise ValueError("data after scenery terminator")
            locs.decoded = count + missing + below
            return count, missing
        loc_id += delta
        coord = 0
        first = True
        while pos < end:
            diff = data[pos]
            if diff < 128:
                pos += 1
            else:
                diff, pos = read_short_smart(data, pos)
            if not diff:
                break
            coord += diff - 1
            if coord >= 16384:
                raise ValueError("scenery position outside map square")
            attr = data[pos]
            pos += 1
            if first:
                first = False
                definition = lookup(loc_id)
                if definition is not None:
                    width, length = definition['width'], definition['length']
                    walk, projectiles = definition['block_walk'], definition['block_range']
                    route = definition['break_route_finding']
            if definition is None:
                missing += 1
                continue
            level = coord >> 12
            if bridges[coord & 4095] & TILE_LINK_BELOW:
                if not level:
                    below += 1
                    continue
                level -= 1
            x, z = (coord >> 6) & 63, coord & 63
            shape, angle = attr >> 2, attr & 3
            add_static_loc(collision, base_x + x, base_z + z, level, width, length,
                           shape, angle, walk, projectiles, route)
            store(positions, x, z, level, loc_id, shape, angle)
            count += 1
    raise ValueError("unterminated scenery")


_stage = maps._stage_locs


def stage_batch(key, bridges, locs, collision, apply, lookup):
    """Finish deferred validation before returning anything for publication."""
    try:
        result = _stage(key, bridges, locs, collision, apply, lookup)
    except maps.MapDataError:
        raise
    except (IndexError, StructError, ValueError) as exc:
        raise maps.MapDataError(f"Invalid scenery ({key[0]},{key[1]}): {exc}") from exc
    # Nonempty input can contain only empty ID groups. Conversely, a square
    # with every placement below ground still publishes an empty packed index.
    if isinstance(locs, Batch) and not locs.decoded:
        return None, 0
    return result


CANDIDATES = {
    'grouped': (grouped, apply_runs),
    'streamed': (streamed, apply_runs),
    'fused': (Batch, fused),
}


def check_applied(probe, result, key, bridges, locs, collision, square, lookup):
    """Count once after exhaustive consumption, including skipped placements."""
    decoded = locs.decoded if isinstance(locs, Batch) else len(locs)
    if not decoded:
        # Nonempty byte streams can still contain only empty groups.
        probe.scenery_decoded(())
        return
    count, missing = result
    probe.counts['decoded_locs'] += decoded
    probe.counts['scenery_applied'] += 1
    if missing:
        probe.counts['missing_definitions'] += missing
        probe.issue = 'incomplete'
        return
    probe.counts['placements'] += count
    probe.counts['below_ground'] += decoded - count
    probe.counts['walls'] += square.wall_count
    probe.scenery_done = True


def check_empty(probe, locs, *args):
    if not locs:
        probe.scenery_decoded(())
