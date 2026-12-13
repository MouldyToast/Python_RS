"""Outbound interface payloads for the active protocol."""
from net.packet_framing import JagBuf


def pack_combined(interface_id: int, component_id: int) -> int:
    return ((interface_id & 0xffff) << 16) | (component_id & 0xffff)


def open_sub(interface_id: int, dest_interface: int, dest_component: int, sub_type: int) -> bytes:
    buf = JagBuf(capacity=7)
    buf.p2(interface_id)
    buf.pdata(pack_combined(dest_interface, dest_component).to_bytes(4, "big"))
    buf.p1_alt3(sub_type)
    return buf.to_bytes()


def set_events(interface_id: int, component_id: int, start: int, end: int, mask: int) -> bytes:
    buf = JagBuf(capacity=16)
    buf.p4_alt2(mask & 0xffffffff)
    buf.p2_alt2(start)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p2_alt1(end)
    # Op32 can set the sign bit. JagBuf.p4_alt1 expects a signed int.
    buf.pdata(((mask >> 32) & 0xffffffff).to_bytes(4, "little"))
    return buf.to_bytes()
