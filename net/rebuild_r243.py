"""Revision 243 desktop login, static and instance map rebuild payloads."""

from net.packet_framing import JagBuf, PROTOCOL_CAPACITY


LOGIN_GPI_SIZE = (30 + (PROTOCOL_CAPACITY - 2) * 18 + 7) // 8


def npc_build_base(payload, *, instanced=False):
    """Southwest tile of the revision-243 rebuild, in its active world."""
    if instanced:
        x_hi, x_lo, z_hi, z_lo = payload[1:5]
        zone_z = z_hi << 8 | z_lo
    else:
        x_hi, x_lo, z_lo, z_hi = payload[-4:]
        zone_z = z_hi << 8 | ((z_lo - 128) & 255)
    zone_x = x_hi << 8 | ((x_lo - 128) & 255)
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
    # RSProx v243 StaticRebuildV2Decoder.
    footer.p2_alt3(world_area)
    footer.p2_alt2(zone_x)
    footer.p2_alt3(zone_z)
    return footer.to_bytes()


def encode_rebuild_region_v2(coord_x, coord_z, zone_lookup,
                              xtea_provider=None, reload=True):
    """
    REBUILD_REGION_V2 encodes a dynamic map built from zone copies.

    zone_lookup(zone_x, zone_z, level) → (src_zx, src_zz, src_level,
    rotation) or None.  Pass InstanceRegionManager.zone_copy_at.

    xtea_provider(mapsquare_id) → (k0, k1, k2, k3) or None.
    The client needs XTEA keys to decrypt template mapsquares from
    its cache.  Pass XteaKeyStore.get_by_mapsquare, or None for
    all-zero keys.

    Wire:
      p1Alt3(reload) p2Alt2(zoneX) p2(zoneZ)
      p2(distinct source mapsquare count)
      bitbuf, zone order level 0..3 / zx c-6..c+6 / zz c-6..c+6:
        null zone  → 1 bit: 0
        mapped     → 1 bit: 1, then 26 bits packed:
                     (rot&3)<<1 | (src_zz&0x7FF)<<3 |
                     (src_zx&0x3FF)<<14 | (src_level&3)<<24
      FOR EACH distinct mapsquare:
        p4(key[0]) p4(key[1]) p4(key[2]) p4(key[3])
    """
    center_zx = coord_x >> 3
    center_zz = coord_z >> 3

    zones = []
    mapsquare_list = []
    mapsquare_seen = set()
    for level in range(4):
        for zx in range(center_zx - 6, center_zx + 7):
            for zz in range(center_zz - 6, center_zz + 7):
                ref = zone_lookup(zx, zz, level)
                zones.append(ref)
                if ref is not None:
                    src_zx, src_zz, _src_level, _rot = ref
                    ms_id = ((src_zx >> 3) << 8) | (src_zz >> 3)
                    if ms_id not in mapsquare_seen:
                        mapsquare_seen.add(ms_id)
                        mapsquare_list.append(ms_id)

    xtea_bytes = len(mapsquare_list) * 16
    buf = JagBuf(capacity=16 + ((27 * len(zones) + 7) >> 3) + xtea_bytes)
    # RSProx v243 RebuildRegionV2Decoder.
    buf.p1_alt3(1 if reload else 0)
    buf.p2_alt2(center_zx)
    buf.p2(center_zz)
    buf.p2(len(mapsquare_list))
    buf.init_bit_access()
    for ref in zones:
        if ref is None:
            buf.p_bits(1, 0)
            continue
        src_zx, src_zz, src_level, rot = ref
        packed = (((rot & 0x3) << 1) |
                  ((src_zz & 0x7FF) << 3) |
                  ((src_zx & 0x3FF) << 14) |
                  ((src_level & 0x3) << 24))
        buf.p_bits(1, 1)
        buf.p_bits(26, packed)
    buf.finish_bit_access()

    for ms_id in mapsquare_list:
        keys = xtea_provider(ms_id) if xtea_provider else (0, 0, 0, 0)
        if keys is None:
            keys = (0, 0, 0, 0)
        for k in keys:
            buf.p4(k)

    return buf.to_bytes()


def encode_rebuild_worldentity_v2(base_x, base_z, size_x, size_z,
                                  zone_lookup=None):
    """REBUILD_WORLDENTITY_V2 — build a boat's map sub-scene.

    base_x/base_z: tile coords of the sub-scene origin.
    size_x/size_z: sub-scene size in zones.
    zone_lookup: callback(zx, zz, level) -> (src_zx, src_zz, src_level, rot)
                 or None. If None, all zones are empty (water).
    """
    base_zx = base_x >> 3
    base_zz = base_z >> 3
    zones = []
    mapsquares = set()
    for level in range(4):
        for zx in range(size_x):
            for zz in range(size_z):
                ref = zone_lookup(base_zx + zx, base_zz + zz, level) if zone_lookup else None
                zones.append(ref)
                if ref is not None:
                    src_zx, src_zz, _sl, _rot = ref
                    mapsquares.add(((src_zx >> 3) << 8) | (src_zz >> 3))

    buf = JagBuf(capacity=16 + ((27 * len(zones) + 7) >> 3))
    buf.p2(base_x)
    buf.p2(base_z)
    buf.p2(len(mapsquares))
    buf.init_bit_access()
    for ref in zones:
        if ref is None:
            buf.p_bits(1, 0)
            continue
        src_zx, src_zz, src_level, rot = ref
        packed = (((rot & 0x3) << 1) |
                  ((src_zz & 0x7FF) << 3) |
                  ((src_zx & 0x3FF) << 14) |
                  ((src_level & 0x3) << 24))
        buf.p_bits(1, 1)
        buf.p_bits(26, packed)
    buf.finish_bit_access()
    return buf.to_bytes()
