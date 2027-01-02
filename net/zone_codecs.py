"""Revision 243 zone payloads. Origins are supplied in world tiles."""
from api.cache.cache_store import U16
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


# Zero-based ordinal in UpdateZonePartialEnclosedV2Encoder.
_SOUND_AREA = 15


def _pack_coord_in_zone(x, z):
    return ((x & 7) << 4) | (z & 7)


def _pack_loc_properties(shape, angle):
    return ((shape & 0x1F) << 2) | (angle & 3)


def partial_header(base_x, base_z, abs_x, abs_z, level):
    dx = ((abs_x >> 3) << 3) - base_x
    dz = ((abs_z >> 3) << 3) - base_z
    buf = JagBuf(capacity=3)
    buf.p1_alt1(level)
    buf.p1_alt1(dx)
    buf.p1_alt3(dz)
    return ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS_V2, buf.to_bytes()


def full_header(base_x, base_z, abs_x, abs_z, level):
    dx = ((abs_x >> 3) << 3) - base_x
    dz = ((abs_z >> 3) << 3) - base_z
    buf = JagBuf(capacity=3)
    buf.p1_alt2(dz)
    buf.p1_alt1(dx)
    buf.p1_alt2(level)
    return ServerProt.UPDATE_ZONE_FULL_FOLLOWS_V2, buf.to_bytes()


def loc_del(abs_x, abs_z, shape, angle):
    """LOC_DEL payload (2 bytes).
    Wire: p1(locProps) + p1Alt2(coordInZone)."""
    buf = JagBuf(capacity=2)
    buf.p1(_pack_loc_properties(shape, angle))
    buf.p1_alt2(_pack_coord_in_zone(abs_x, abs_z))
    return ServerProt.LOC_DEL, buf.to_bytes()


def loc_anim(abs_x, abs_z, shape, angle, seq_id):
    """LOC_ANIM payload (4 bytes).
    Wire: p1Alt2(coord) + p1Alt1(locProps) +
    p2Alt3(seq id)."""
    buf = JagBuf(capacity=4)
    buf.p1_alt2(_pack_coord_in_zone(abs_x, abs_z))
    buf.p1_alt1(_pack_loc_properties(shape, angle))
    buf.p2_alt3(seq_id)
    return ServerProt.LOC_ANIM, buf.to_bytes()


def build_loc_add_change(loc_id, x, z, shape, angle, op_flags=31, ops=None):
    """Build the location update, with optional 1-based operation overrides."""
    if not 0 <= loc_id <= 0xFFFFFF:
        raise ValueError(f"Location ID out of range: {loc_id}")

    buf = JagBuf(capacity=32)
    coord = _pack_coord_in_zone(x, z)
    properties = _pack_loc_properties(shape, angle)
    overrides = ops or {}
    if loc_id <= 0xFFFF:
        # LocAddChangeV2Decoder
        buf.p1_alt3(op_flags)
        buf.p1_alt1(len(overrides))
        for index, text in overrides.items():
            buf.p1_alt1(index - 1)
            buf.pjstr(text)
        buf.p2_alt1(loc_id)
        buf.p1(coord)
        buf.p1(properties)
        return ServerProt.LOC_ADD_CHANGE_V3, buf.to_bytes()

    # LocAddChangeV3Decoder
    buf.p1_alt1(properties)
    buf.p1_alt3(coord)
    buf.p1_alt2(len(overrides))
    for index, text in overrides.items():
        buf.p1_alt3(index - 1)
        buf.pjstr(text)
    buf.p1_alt2(op_flags)
    buf.p3(loc_id)
    return ServerProt.LOC_ADD_CHANGE_V4, buf.to_bytes()


def enclosed_sound(base_x, base_z, abs_x, abs_z, level, sound):
    dx = ((abs_x >> 3) << 3) - base_x
    dz = ((abs_z >> 3) << 3) - base_z
    buf = JagBuf(capacity=3)
    buf.p1_alt2(dz)
    buf.p1_alt2(dx)
    buf.p1(level)
    return ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED_V2, buf.to_bytes() + bytes([_SOUND_AREA]) + sound


def area_sound(synth_id, abs_x, abs_z, range_tiles, drop_off, loops, delay):
    buf = JagBuf(capacity=7)
    buf.p2_alt2(synth_id)
    buf.p1_alt1(drop_off)
    buf.p1_alt1(max(1, loops))
    buf.p1_alt3(range_tiles & 0x1F)
    buf.p1(_pack_coord_in_zone(abs_x, abs_z))
    buf.p1(delay)
    return buf.to_bytes()


def map_anim(abs_x, abs_z, spotanim_id, height=0, delay=0):
    buf = JagBuf(capacity=6)
    buf.p1(height)
    buf.p2_alt3(spotanim_id)
    buf.p1_alt2(_pack_coord_in_zone(abs_x, abs_z))
    buf.p2_alt1(delay)
    return ServerProt.MAP_ANIM, buf.to_bytes()


def obj_add(obj_id, count, x, z, level, time_until_public, time_until_despawn, never_becomes_public, ownership_type, op_flags):
    buf = JagBuf(capacity=17)
    buf.p2_alt3(time_until_public)
    buf.p2(time_until_despawn)
    buf.p1_alt2(ownership_type)
    buf.p1_alt2(op_flags)
    buf.pdata((count & 0xFFFFFFFF).to_bytes(4, "big"))
    buf.p4((level << 28) | (x << 14) | z)
    buf.p1_alt1(never_becomes_public)
    buf.p2(obj_id)
    return ServerProt.OBJ_ADD_SPECIFIC, buf.to_bytes()


def obj_del(obj_id, count, x, z, level):
    buf = JagBuf(capacity=10)
    buf.p2_alt1(obj_id)
    buf.p4_alt1((level << 28) | (x << 14) | z)
    buf.p4_alt3(count)
    return ServerProt.OBJ_DEL_SPECIFIC, buf.to_bytes()


def diagnostic_sound(value):
    """Validate the raw SOUND_AREA fixture and expose adjacent words for logging."""
    try:
        payload = bytes.fromhex(value.replace(" ", ""))
    except ValueError as exc:
        raise ValueError(f"Not hex: {value}") from exc
    size = ServerProt.SOUND_AREA[1]
    if len(payload) != size:
        raise ValueError(f"SOUND_AREA needs exactly {size} payload bytes, got {len(payload)}.")
    windows = [U16.unpack_from(payload, i)[0] for i in range(size - 1)]
    return payload, windows
