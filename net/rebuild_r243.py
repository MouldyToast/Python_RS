"""Revision 243 desktop login, static and instance map rebuild payloads."""

from api.cache.cache_store import U16
from net.packet_framing import JagBuf, PROTOCOL_CAPACITY, read_short_add, read_short_add_le


LOGIN_GPI_SIZE = (30 + (PROTOCOL_CAPACITY - 2) * 18 + 7) // 8


def npc_build_base(payload, *, instanced=False):
    """Southwest tile of the revision-243 rebuild, in its active world."""
    # Normal follows a variable GPI prefix. Region precedes the template bits.
    pos = 1 if instanced else len(payload) - 4
    if pos < 0 or pos + 4 > len(payload):
        raise ValueError("Truncated rebuild coordinates")
    zone_x = read_short_add(payload, pos)
    zone_z = U16.unpack_from(payload, pos + 2)[0] if instanced else read_short_add_le(payload, pos + 2)
    return (zone_x - 6) << 3, (zone_z - 6) << 3


def build_gpi_init_block(player_index, coord_x, coord_z, level=0,
                         registry=None):
    """Build GPI init block. If registry is provided, write real
    low-res positions for other logged-in players (rsprot
    handleAbsolutePlayerPositions)."""
    buf = JagBuf(capacity=8192)
    buf.init_bit_access()
    buf.p_bits(30, (coord_z & 0x3FFF) | ((coord_x & 0x3FFF) << 14) | (level << 28))
    for i in range(1, PROTOCOL_CAPACITY):
        if i == player_index:
            continue
        if registry is not None:
            buf.p_bits(18, registry.get_low_res_packed(i))
        else:
            buf.p_bits(18, 0)
    buf.finish_bit_access()
    return buf.to_bytes()


def encode_rebuild_login_v2(player_index, coord_x, coord_z, level=0,
                            world_area=0, registry=None):
    """Build the GPI initialization block followed by the static rebuild."""
    gpi = build_gpi_init_block(player_index, coord_x, coord_z, level,
                               registry=registry)
    return gpi + encode_rebuild_normal_v3(coord_x, coord_z, world_area)


def encode_rebuild_normal_v3(coord_x, coord_z, world_area=0):
    """Encode the six-byte static rebuild payload."""
    zone_x = coord_x >> 3
    zone_z = coord_z >> 3
    footer = JagBuf(capacity=6)
    # RsProt RebuildNormalV3Encoder, also used after the login GPI block.
    footer.p2_alt3(world_area)
    footer.p2_alt2(zone_x)
    footer.p2_alt3(zone_z)
    return footer.to_bytes()


def _write_templates(buf, zone_lookup, start_x, start_z, width, height):
    """RsProt encodeRegionV2. Both instance types finish after the template bits."""
    zones = []
    mapsquares = set()
    for level in range(4):
        for zx in range(start_x, start_x + width):
            for zz in range(start_z, start_z + height):
                ref = zone_lookup(zx, zz, level) if zone_lookup is not None else None
                if ref is None:
                    zones.append(None)
                    continue
                x, z, source_level, rotation = ref
                x &= 0x3ff
                z &= 0x7ff
                mapsquares.add(((x >> 3) << 8) | (z >> 3))
                zones.append(((source_level & 3) << 24) | (x << 14) |
                             (z << 3) | ((rotation & 3) << 1))

    buf.p2(len(mapsquares))
    buf.init_bit_access()
    for packed in zones:
        if packed is None:
            buf.p_bits(1, 0)
        else:
            buf.p_bits(1, 1)
            buf.p_bits(26, packed)
    buf.finish_bit_access()


def encode_rebuild_region_v2(coord_x, coord_z, zone_lookup, *, reload=True):
    """Root instance centred on the player's zone, in plane/X/Z order."""
    zone_x, zone_z = coord_x >> 3, coord_z >> 3
    buf = JagBuf(capacity=7 + (4 * 13 * 13 * 27 + 7) // 8)
    buf.p1_alt3(1 if reload else 0)
    buf.p2_alt2(zone_x)
    buf.p2(zone_z)
    _write_templates(buf, zone_lookup, zone_x - 6, zone_z - 6, 13, 13)
    return buf.to_bytes()


def encode_rebuild_worldentity_v2(base_x, base_z, size_x, size_z, zone_lookup=None):
    """Boat origin is in tiles. The entity's size is in zones."""
    buf = JagBuf(capacity=6 + (4 * size_x * size_z * 27 + 7) // 8)
    buf.p2(base_x)
    buf.p2(base_z)
    _write_templates(buf, zone_lookup, base_x >> 3, base_z >> 3, size_x, size_z)
    return buf.to_bytes()
