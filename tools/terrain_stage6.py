"""Stage 6 terrain reference for offline comparisons only."""
import struct

from engine.map.map_loader import _resolve_level
from engine.map.terrain_water import is_water_overlay_id
from engine.routefinder.collision_flags import (
    BLOCK_WALK, LEVEL_COUNT, MAP_SQUARE_SIZE, ROOF, TILE_BLOCK_MAP_SQUARE,
    TILE_COLOURED, TILE_LINK_BELOW, TILE_REMOVE_ROOFS,
)

_PLANE_SIZE = MAP_SQUARE_SIZE ** 2


def decode_terrain(data, *, water_tiles=None):
    """
    Decode an m{rx}_{rz} terrain file.
    Returns a bytearray of size LEVEL_COUNT * 64 * 64 with tile flags.
    Index: (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)

    Opcodes are 2-byte unsigned shorts (confirmed by raw cache data:
    0081=underlay, 0001=height, etc.). Overlay IDs are also 2-byte shorts.
    If supplied, water_tiles receives the ground-plane water bitset.
    """
    tiles = bytearray(LEVEL_COUNT * MAP_SQUARE_SIZE * MAP_SQUARE_SIZE)
    pos = 0
    for level in range(LEVEL_COUNT):
        for x in range(MAP_SQUARE_SIZE):
            for z in range(MAP_SQUARE_SIZE):
                overlay_id = 0
                while pos + 1 < len(data):
                    opcode = struct.unpack_from(">H", data, pos)[0]
                    pos += 2
                    if opcode == 0:
                        break
                    elif opcode == 1:
                        if pos == len(data):
                            raise ValueError("missing terrain height")
                        pos += 1  # height byte
                        break
                    elif opcode <= 49:
                        # overlay ID: signed short
                        overlay_id = struct.unpack_from(">h", data, pos)[0]
                        pos += 2
                        if overlay_id != 0:
                            idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                            tiles[idx] |= TILE_COLOURED
                    elif opcode <= 81:
                        rule = opcode - 49
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        if rule & TILE_BLOCK_MAP_SQUARE:
                            tiles[idx] |= TILE_BLOCK_MAP_SQUARE
                        if rule & TILE_LINK_BELOW:
                            tiles[idx] |= TILE_LINK_BELOW
                        if rule & TILE_REMOVE_ROOFS:
                            tiles[idx] |= TILE_REMOVE_ROOFS
                    else:
                        # underlay: id = opcode - 81 (always > 0)
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        tiles[idx] |= TILE_COLOURED
                else:
                    raise ValueError(f"unterminated terrain tile ({x},{z},{level})")
                if level == 0 and water_tiles is not None and is_water_overlay_id(overlay_id):
                    idx = (x << 6) | z
                    water_tiles[idx >> 3] |= 1 << (idx & 7)
    return tiles


def _tile_at(tiles, x, z, level):
    return tiles[(level << 12) | (x << 6) | z]


def apply_terrain(mx, mz, tiles, collision):
    base_x, base_z = mx * MAP_SQUARE_SIZE, mz * MAP_SQUARE_SIZE
    bridges = memoryview(tiles)[_PLANE_SIZE:2 * _PLANE_SIZE]
    count = 0
    for level in range(LEVEL_COUNT):
        for x in range(MAP_SQUARE_SIZE):
            for z in range(MAP_SQUARE_SIZE):
                flags = _tile_at(tiles, x, z, level)
                if flags == 0:
                    continue

                mask = 0
                if flags & TILE_BLOCK_MAP_SQUARE:
                    mask |= BLOCK_WALK
                if flags & TILE_REMOVE_ROOFS:
                    mask |= ROOF

                abs_x = base_x + x
                abs_z = base_z + z
                resolved_level = _resolve_level(bridges, x, z, level)
                if resolved_level >= 0:
                    collision.set(abs_x, abs_z, resolved_level, mask)
                    count += 1
    return count
