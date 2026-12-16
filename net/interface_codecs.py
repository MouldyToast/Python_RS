"""Interface payloads for the active protocol."""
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


def unpack_combined(combined: int) -> tuple:
    """Unpack combined id → (interface_id, component_id).

    Returns -1 for either field if it's 0xFFFF.
    """
    iface = (combined >> 16) & 0xFFFF
    comp = combined & 0xFFFF
    return (-1 if iface == 0xFFFF else iface, -1 if comp == 0xFFFF else comp)


def _g2_unsigned_or_minus1(value):
    return -1 if value == 0xffff else value


def decode_if_button(data: bytes) -> dict:
    combined = JagBuf(data).g4()
    iface, comp = unpack_combined(combined)
    return {"interface_id": iface, "component_id": comp, "combined_id": combined}


def _button_fields(buf):
    iface, comp = unpack_combined(buf.g4())
    return {
        "interface_id": iface,
        "component_id": comp,
        "sub": _g2_unsigned_or_minus1(buf.g2()),
        "obj": _g2_unsigned_or_minus1(buf.g2()),
        "op": buf.g1(),
    }


def decode_if_buttonx(data: bytes) -> dict:
    return _button_fields(JagBuf(data))


def decode_if_subop(data: bytes) -> dict:
    buf = JagBuf(data)
    info = _button_fields(buf)
    info["subop"] = buf.g1()
    return info


# --- IF_BUTTOND (rev 243, size 16) ---

def decode_if_buttond(data: bytes) -> dict:
    """Decode IF_BUTTOND (drag between components, 16 bytes).

    Revision 243 reads target component and slot first, followed by
    selected component, target item, selected slot and selected item.

    Returns: {sel_interface, sel_component, sel_sub, sel_obj,
              tgt_interface, tgt_component, tgt_sub, tgt_obj}
    """
    buf = JagBuf(data=data)
    tgt_combined = buf.g4_alt3()
    tgt_sub = buf.g2_alt2()
    sel_combined = buf.g4_alt1()
    tgt_obj = buf.g2_alt1()
    sel_sub = buf.g2_alt2()
    sel_obj = buf.g2_alt3()
    si, sc = unpack_combined(sel_combined)
    ti, tc = unpack_combined(tgt_combined)
    return {
        "sel_interface": si, "sel_component": sc,
        "sel_sub": _g2_unsigned_or_minus1(sel_sub),
        "sel_obj": _g2_unsigned_or_minus1(sel_obj),
        "tgt_interface": ti, "tgt_component": tc,
        "tgt_sub": _g2_unsigned_or_minus1(tgt_sub),
        "tgt_obj": _g2_unsigned_or_minus1(tgt_obj),
    }


# --- IF_SCRIPT_TRIGGER ---

def _g_varint2(data, pos):
    """Unsigned LEB128 varint (RSProt gVarInt2)."""
    value = 0
    bits = 0
    while pos < len(data):
        temp = data[pos]; pos += 1
        value |= (temp & 0x7F) << bits
        bits += 7
        if temp <= 0x7F:
            break
    return value, pos


def _g_varint2s(data, pos):
    """Signed zigzag varint (RSProt gVarInt2s)."""
    unsigned, pos = _g_varint2(data, pos)
    return (unsigned >> 1) ^ -(unsigned & 1), pos


def decode_if_script_trigger(data: bytes) -> dict:
    """Decode revision 243 IF_SCRIPT_TRIGGER and preserve the argument bytes."""

    buf = JagBuf(data)
    obj = buf.g2()
    sub = buf.g2_alt2()
    combined = buf.g4_alt3()
    crc = buf.g4_alt2()
    payload = data[buf.pos:]
    iface = (combined >> 16) & 0xFFFF
    comp = combined & 0xFFFF
    trigger_args = []
    pos = 0
    while pos < len(payload):
        val, pos = _g_varint2s(payload, pos)
        trigger_args.append(val)
    return {
        "interface_id": iface,
        "component_id": comp,
        "sub": sub if sub != 0xFFFF else -1,
        "crc": crc,
        "obj": obj if obj != 0xFFFF else -1,
        "payload": payload,
        "trigger_args": trigger_args,
    }


# --- IF_BUTTONT (rev 243, size 16) ---

def decode_if_buttont(data: bytes) -> dict:
    """Decode IF_BUTTONT (use item on component, 16 bytes).

    Revision 243 reads target slot and component, selected slot and
    component, then target and selected item IDs.

    Returns: {sel_interface, sel_component, sel_sub, sel_obj,
              tgt_interface, tgt_component, tgt_sub, tgt_obj}
    """
    buf = JagBuf(data=data)
    tgt_sub = buf.g2_alt3()
    tgt_combined = buf.g4_alt1()
    sel_sub = buf.g2_alt1()
    sel_combined = buf.g4()
    tgt_obj = buf.g2()
    sel_obj = buf.g2()
    si, sc = unpack_combined(sel_combined)
    ti, tc = unpack_combined(tgt_combined)
    return {
        "sel_interface": si, "sel_component": sc,
        "sel_sub": _g2_unsigned_or_minus1(sel_sub),
        "sel_obj": _g2_unsigned_or_minus1(sel_obj),
        "tgt_interface": ti, "tgt_component": tc,
        "tgt_sub": _g2_unsigned_or_minus1(tgt_sub),
        "tgt_obj": _g2_unsigned_or_minus1(tgt_obj),
    }


def decode_pause_button(payload):
    buf = JagBuf(payload)
    combined = buf.g4_alt1()
    sub = buf.g2_alt3()
    return (combined >> 16) & 0xffff, combined & 0xffff, -1 if sub == 0xffff else sub


def decode_string_dialog(payload):
    return JagBuf(payload).gjstr()


def decode_obj_dialog(payload):
    return int.from_bytes(payload[:2], "big")


def decode_count_dialog(payload):
    return int.from_bytes(payload[:4], "big", signed=True)
