"""Stage 7A candidates for gc_probe only. Stage 6 remains the server control."""
from struct import Struct

from engine.map.terrain_water import is_water_overlay_id
from engine.routefinder.collision_flags import (
    BLOCK_WALK, LEVEL_COUNT, MAP_SQUARE_SIZE, ROOF, TILE_BLOCK_MAP_SQUARE,
    TILE_COLOURED, TILE_LINK_BELOW, TILE_REMOVE_ROOFS,
)

_PLANE = MAP_SQUARE_SIZE ** 2
_RULE_BITS = TILE_BLOCK_MAP_SQUARE | TILE_LINK_BELOW | TILE_REMOVE_ROOFS
_OVERLAY = Struct('>h')


def decode_terrain(data, *, water_tiles=None):
    """The cache already visits tiles in packed index order, z fastest."""
    tiles = bytearray(LEVEL_COUNT * _PLANE)
    last = len(data) - 1
    pos = 0
    for index in range(len(tiles)):
        flags = overlay = 0
        while pos < last:
            opcode = (data[pos] << 8) | data[pos + 1]
            pos += 2
            if opcode == 0:
                break
            if opcode == 1:
                if pos == len(data):
                    raise ValueError("missing terrain height")
                pos += 1
                break
            if opcode > 81:
                flags |= TILE_COLOURED
            elif opcode > 49:
                flags |= (opcode - 49) & _RULE_BITS
            else:
                overlay = _OVERLAY.unpack_from(data, pos)[0]
                pos += 2
                if overlay:
                    flags |= TILE_COLOURED
        else:
            level, local = divmod(index, _PLANE)
            x, z = divmod(local, MAP_SQUARE_SIZE)
            raise ValueError(f"unterminated terrain tile ({x},{z},{level})")

        if flags:
            tiles[index] = flags
        # Colour accumulates across overlays. Only the last ground overlay selects water.
        if overlay and index < _PLANE and water_tiles is not None and is_water_overlay_id(overlay):
            water_tiles[index >> 3] |= 1 << (index & 7)
    return tiles


# A square contains 8 x 8 zones. Input tiles run z first, collision slots x first.
# Both tables are immutable and shared across squares and worker threads.
_ZONE = bytes((x >> 3) * 8 + (z >> 3) for x in range(64) for z in range(64))
_SLOT = bytes((z & 7) * 8 + (x & 7) for x in range(64) for z in range(64))
_MASK = tuple((BLOCK_WALK if flags & TILE_BLOCK_MAP_SQUARE else 0)
              | (ROOF if flags & TILE_REMOVE_ROOFS else 0) for flags in range(8))


def apply_terrain(mx, mz, tiles, collision):
    """Cache zone references locally, keeping Stage 6 allocation and write order."""
    base_x, base_z = mx * MAP_SQUARE_SIZE, mz * MAP_SQUARE_SIZE
    view = memoryview(tiles)
    bridges = view[_PLANE:2 * _PLANE]
    zones = collision._zones
    below = None
    count = 0
    for level in range(LEVEL_COUNT):
        current = [None] * 64
        plane = view[level * _PLANE:(level + 1) * _PLANE]
        for index, flags in enumerate(plane):
            if not flags:
                continue
            if bridges[index] & TILE_LINK_BELOW:
                if below is None:
                    continue  # Ground beneath a bridge must never wrap to plane 3.
                page = below
                target = level - 1
            else:
                page = current
                target = level
            local = _ZONE[index]
            zone = page[local]
            if zone is None:
                key = collision._zone_index(base_x + (local >> 3) * 8,
                                            base_z + (local & 7) * 8, target)
                zone = zones.get(key)
                if zone is None:
                    zones[key] = zone = collision._EMPTY_ZONE[:]
                page[local] = zone
            # Nonzero flags allocate even a walkable zero mask. Set, don't OR.
            zone[_SLOT[index]] = _MASK[flags & _RULE_BITS]
            count += 1
        below = current
    return count
