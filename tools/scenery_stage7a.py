"""Stage 7A references for isolated scenery comparisons only."""
from array import array

from engine.map import map_loader
from engine.map.map_loader import MAP_SQUARE_SIZE, _resolve_level
from engine.map.zone_loc_map import _key, _zone


def apply_locs(key, bridges, locs, collision, square, lookup):
    base_x, base_z = key[0] * MAP_SQUARE_SIZE, key[1] * MAP_SQUARE_SIZE
    positions = {}
    count = missing = 0
    for loc_id, local_x, local_z, level, shape, angle in locs:
        loc_type = lookup(loc_id)
        if loc_type is None:
            missing += 1
            continue

        visual_level = _resolve_level(bridges, local_x, local_z, level)
        if visual_level < 0:
            continue

        abs_x = base_x + local_x
        abs_z = base_z + local_z

        map_loader.add_static_loc(
            collision, abs_x, abs_z, visual_level,
            width=loc_type["width"],
            length=loc_type["length"],
            shape=shape,
            angle=angle,
            block_walk=loc_type["block_walk"],
            block_range=loc_type["block_range"],
            break_route_finding=loc_type["break_route_finding"],
        )
        # Every placement contributes collision, even when its lookup
        # key already exists. Only the packed index coalesces duplicates.
        square.add(positions, local_x, local_z, visual_level, loc_id, shape, angle)
        count += 1
    return count, missing


def add_record(self, positions, x, z, level, loc_id, shape, angle):
    # positions lives only for the duration of _apply_locs. Preserve both
    # the last geometry and the last WALL geometry for the same key.
    key = _key(x, z, level, loc_id)
    i = positions.get(key)
    attrs = (shape << 2) | angle
    if i is None:
        i = len(self.records)
        positions[key] = i
        zone = _zone(x, z, level)
        if zone not in self.zones:
            self.zones[zone] = array('I')
        self.zones[zone].append(i)
        self.records.append((key << 16) | attrs)
    else:
        self.records[i] = (self.records[i] & ~255) | attrs
    if shape in (0, 1, 2, 3, 9):
        # Zero means absent, so a straight west wall is stored as one.
        if not self.records[i] & 0xff00:
            self.walls.append(i)
        self.records[i] = (key << 16) | ((attrs + 1) << 8) | attrs
