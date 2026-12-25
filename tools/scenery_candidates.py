"""Stage 7B experiments installed only in isolated gc_probe world processes."""
from array import array

from engine.map import map_loader
from engine.routefinder import collision_flags as flags
from engine.routefinder.loc_collision import toggle_loc


def apply_definitions(key, bridges, locs, collision, square, lookup):
    """Reuse the five collision fields over each archive run of one ID."""
    base_x, base_z = key[0] * 64, key[1] * 64
    positions = {}
    count = missing = 0
    previous = None
    toggle = map_loader.toggle_loc
    store = square.add
    for loc_id, x, z, level, shape, angle in locs:
        if loc_id != previous:
            previous = loc_id
            definition = lookup(loc_id)
            if definition is not None:
                width = definition['width']
                length = definition['length']
                walk = definition['block_walk']
                projectiles = definition['block_range']
                route = definition['break_route_finding']
        # Include every missing placement, even if the bridge would lower it below ground.
        if definition is None:
            missing += 1
            continue
        if bridges[(x << 6) | z] & flags.TILE_LINK_BELOW:
            if level == 0:
                continue
            level -= 1
        toggle(collision, base_x + x, base_z + z, level, width, length, shape, angle,
               walk, projectiles, route, True)
        store(positions, x, z, level, loc_id, shape, angle)
        count += 1
    return count, missing


class _WallOffsets:
    """Collect the existing directional flags in first-write order at the origin."""
    def __init__(self):
        self.masks = {}

    def add(self, x, z, level, mask):
        self.masks[x, z] = self.masks.get((x, z), 0) | mask


def _wall_offsets(shape, angle, projectiles):
    offsets = _WallOffsets()
    toggle_loc(offsets, 0, 0, 0, 1, 1, shape, angle, 1, projectiles, False)
    return tuple((x, z, mask) for (x, z), mask in offsets.masks.items())


# Derive the 32 small wall patterns from the production rules. A wall and
# its projectile flags can share one OR per affected tile on static insertion.
_WALLS = tuple(_wall_offsets(shape, angle, projectiles)
               for projectiles in (False, True) for shape in range(4) for angle in range(4))


def add_collision(collision, x, z, level, width, length, shape, angle,
                  block_walk, block_range, break_route_finding, add=True):
    """Only combine flags for static additions. Leave runtime removal untouched."""
    if not add:
        return toggle_loc(collision, x, z, level, width, length, shape, angle,
                          block_walk, block_range, break_route_finding, False)
    if not block_walk:
        return
    if shape == flags.LOC_GROUND_DECOR:
        if block_walk == 1:
            collision.add(x, z, level, flags.GROUND_DECOR)
        return
    if shape < 4:
        pattern = (16 if block_range else 0) + shape * 4 + angle
        for dx, dz, mask in _WALLS[pattern]:
            collision.add(x + dx, z + dz, level, mask)
        return
    if shape < flags.LOC_WALL_DIAGONAL:
        return  # Wall decorations.
    mask = flags.LOC
    if block_range:
        mask |= flags.LOC_PROJ_BLOCKER
    if break_route_finding:
        mask |= flags.LOC_ROUTE_BLOCKER
    if width == length == 1:
        collision.add(x, z, level, mask)
        return
    if angle & 1:
        width, length = length, width
    for tx in range(x, x + width):
        for tz in range(z, z + length):
            collision.add(tx, tz, level, mask)


def add_record(square, positions, x, z, level, loc_id, shape, angle):
    """Write a new record once, retaining first occurrence order and last geometry."""
    records = square.records
    key = (loc_id << 14) | (level << 12) | (x << 6) | z
    end = len(records)
    offset = positions.setdefault(key, end)
    attrs = (shape << 2) | angle
    wall = shape in (0, 1, 2, 3, 9)
    if offset == end:
        zone = (level << 6) | (x & 56) | (z >> 3)
        offsets = square.zones.get(zone)
        if offsets is None:
            square.zones[zone] = offsets = array('I')
        offsets.append(offset)
        if wall:
            square.walls.append(offset)
            attrs |= (attrs + 1) << 8
        records.append((key << 16) | attrs)
    else:
        old = records[offset]
        if wall:
            if not old & 0xff00:
                square.walls.append(offset)
            records[offset] = (key << 16) | ((attrs + 1) << 8) | attrs
        else:
            records[offset] = (old & ~255) | attrs
