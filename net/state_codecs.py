"""Active server packets for player variables and inventory transmission."""
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def encode_varp_reset():
    return ServerProt.VARP_RESET, b"", "VARP_RESET"


def encode_varp(varp_id, value, name, *, is_long=False):
    if is_long:
        buf = JagBuf(capacity=10)
        buf.p4_alt2(value >> 32)
        buf.p4_alt2(value)
        buf.p2_alt1(varp_id)
        return ServerProt.VARP_LONG, buf.to_bytes(), f"VARP_LONG({varp_id}={value} {name})"

    if -128 <= value <= 127:
        buf = JagBuf(capacity=3)
        buf.p1_alt1(value)
        buf.p2_alt3(varp_id)
        return ServerProt.VARP_SMALL, buf.to_bytes(), f"VARP_SMALL({varp_id}={value} {name})"

    buf = JagBuf(capacity=6)
    buf.p4_alt3(value)
    buf.p2_alt2(varp_id)
    return ServerProt.VARP_LARGE, buf.to_bytes(), f"VARP_LARGE({varp_id}=0x{value & 0xffffffff:x} {name})"


def _inventory_header(inv_id, other, capacity):
    buf = JagBuf(capacity=capacity)
    # Combined IDs below -70000 select the client's mirrored inventory cache.
    buf.p4(-(70001 + inv_id) if other else -(1234 + inv_id))
    buf.p2(inv_id)
    return buf


def encode_inv_full(inv_id, slots, other=False):
    buf = _inventory_header(inv_id, other, 8 + len(slots) * 7)
    buf.p2(len(slots))
    for entry in slots:
        obj_id, count = (-1, 0) if entry is None else entry
        buf.p1_alt2(min(count, 255))
        if count >= 255:
            buf.pdata((count & 0xffffffff).to_bytes(4, "big"))
        buf.p2_alt3((obj_id + 1) & 0xffff)
    return ServerProt.UPDATE_INV_FULL, buf.to_bytes(), f"UPDATE_INV_FULL(inv={inv_id})"


def encode_inv_partial(inv_id, inv, slots, other=False):
    buf = _inventory_header(inv_id, other, 6 + len(slots) * 9)
    for slot in slots:
        buf.p_smart_1or2(slot)
        entry = inv[slot]
        if entry is None:
            buf.p2(0)
            continue
        obj_id, count = entry
        buf.p2((obj_id + 1) & 0xffff)
        buf.p1(min(count, 255))
        if count >= 255:
            buf.p4(count)
    return (ServerProt.UPDATE_INV_PARTIAL, buf.to_bytes(),
            f"UPDATE_INV_PARTIAL(inv={inv_id}, slots={len(slots)})")


def encode_inv_stop(inv_id):
    buf = JagBuf(capacity=2)
    buf.p2_alt1(inv_id)
    return ServerProt.UPDATE_INV_STOPTRANSMIT, buf.to_bytes(), f"UPDATE_INV_STOPTRANSMIT(inv={inv_id})"
