"""Revision 243 interface output. Callers own interface state and delivery."""
from net.interface_codecs import pack_combined
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def _word(value):
    """Combined IDs and event masks can set bit 31."""
    return (value & 0xffffffff).to_bytes(4, "big")


def open_top(interface_id: int):
    buf = JagBuf(capacity=32)
    buf.p2_alt3(interface_id)
    return ServerProt.IF_OPENTOP, buf.to_bytes()


def close_sub(interface_id: int, component_id: int):
    buf = JagBuf(capacity=32)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    return ServerProt.IF_CLOSESUB, buf.to_bytes()


def move_sub(src_interface: int, src_component: int, dest_interface: int, dest_component: int):
    buf = JagBuf(capacity=32)
    buf.pdata(_word(pack_combined(dest_interface, dest_component)))
    buf.pdata(_word(pack_combined(src_interface, src_component)))
    return ServerProt.IF_MOVESUB, buf.to_bytes()


def set_text(interface_id: int, component_id: int, text: str):
    buf = JagBuf(capacity=32)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    buf.pjstr(text)
    return ServerProt.IF_SETTEXT, buf.to_bytes()


def set_hide(interface_id: int, component_id: int, hidden: bool):
    buf = JagBuf(capacity=32)
    buf.p4_alt3(pack_combined(interface_id, component_id))
    buf.p1(int(bool(hidden)))
    return ServerProt.IF_SETHIDE, buf.to_bytes()


def set_object(interface_id: int, component_id: int, obj_id: int, count: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt3(count)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p2_alt2(obj_id)
    return ServerProt.IF_SETOBJECT, buf.to_bytes()


def set_anim(interface_id: int, component_id: int, anim_id: int):
    buf = JagBuf(capacity=32)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    buf.p2_alt1(anim_id)
    return ServerProt.IF_SETANIM, buf.to_bytes()


def set_npc_head(interface_id: int, component_id: int, npc_id: int):
    buf = JagBuf(capacity=32)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    buf.p2(npc_id)
    return ServerProt.IF_SETNPCHEAD, buf.to_bytes()


def set_npc_head_active(interface_id: int, component_id: int, npc_index: int):
    buf = JagBuf(capacity=32)
    buf.p2_alt2(npc_index)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    return ServerProt.IF_SETNPCHEAD_ACTIVE, buf.to_bytes()


def set_player_head(interface_id: int, component_id: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt2(pack_combined(interface_id, component_id))
    return ServerProt.IF_SETPLAYERHEAD, buf.to_bytes()


def set_model_v2(interface_id: int, component_id: int, model_id: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt2(pack_combined(interface_id, component_id))
    buf.p4_alt3(model_id)
    return ServerProt.IF_SETMODEL_V2, buf.to_bytes()


def set_position(interface_id: int, component_id: int, x: int, y: int):
    buf = JagBuf(capacity=32)
    buf.p2_alt1(x)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p2_alt3(y)
    return ServerProt.IF_SETPOSITION, buf.to_bytes()


def set_colour(interface_id: int, component_id: int, colour_15bit: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt3(pack_combined(interface_id, component_id))
    buf.p2(colour_15bit)
    return ServerProt.IF_SETCOLOUR, buf.to_bytes()


def set_angle(interface_id: int, component_id: int, angle_x: int, angle_y: int, zoom: int):
    buf = JagBuf(capacity=32)
    buf.p2(angle_y)
    buf.pdata(_word(pack_combined(interface_id, component_id)))
    buf.p2_alt2(angle_x)
    buf.p2(zoom)
    return ServerProt.IF_SETANGLE, buf.to_bytes()


def set_scroll_pos(interface_id: int, component_id: int, scroll_pos: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt3(pack_combined(interface_id, component_id))
    buf.p2_alt3(scroll_pos)
    return ServerProt.IF_SETSCROLLPOS, buf.to_bytes()


def set_rotate_speed(interface_id: int, component_id: int, x_speed: int, y_speed: int):
    buf = JagBuf(capacity=32)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p2_alt1(y_speed)
    buf.p2_alt1(x_speed)
    return ServerProt.IF_SETROTATESPEED, buf.to_bytes()


def clear_inv(interface_id: int, component_id: int):
    buf = JagBuf(capacity=32)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    return ServerProt.IF_CLEARINV, buf.to_bytes()


def set_player_model_self(interface_id: int, component_id: int, copy_objs: bool = True):
    buf = JagBuf(capacity=32)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p1_alt2(int(bool(copy_objs)))
    return ServerProt.IF_SETPLAYERMODEL_SELF, buf.to_bytes()


def set_player_model_base_colour(interface_id: int, component_id: int, index: int, colour: int):
    buf = JagBuf(capacity=32)
    buf.p1_alt1(colour)
    buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))
    buf.p1_alt3(index)
    return ServerProt.IF_SETPLAYERMODEL_BASECOLOUR, buf.to_bytes()


def set_player_model_body_type(interface_id: int, component_id: int, body_type: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt2(pack_combined(interface_id, component_id))
    buf.p1_alt2(body_type)
    return ServerProt.IF_SETPLAYERMODEL_BODYTYPE, buf.to_bytes()


def set_player_model_obj(interface_id: int, component_id: int, obj_id: int):
    buf = JagBuf(capacity=32)
    buf.p4_alt3(obj_id)
    buf.p4_alt2(pack_combined(interface_id, component_id))
    return ServerProt.IF_SETPLAYERMODEL_OBJ, buf.to_bytes()


def resync_v2(top_level: int, sub_interfaces: list, events: list):
    """Build IF_RESYNC_V2 payload.

    Bulk sync of all open interfaces and their events.
    sub_interfaces: [(dest_combined, interface_id, type), ...]
    events:         [(combined, start, end, events1, events2), ...]

    Wire (@Consistent — no alt encoding):
        p2(topLevel) + p2(subCount)
        + N × [p4(destCombined) + p2(interfaceId) + p1(type)]
        + M × [p4(combined) + p2(start) + p2(end) + p4(events1) + p4(events2)]
    """
    sub_size = 7 * len(sub_interfaces)
    evt_size = 16 * len(events)
    buf = JagBuf(capacity=4 + sub_size + evt_size)
    buf.p2(top_level)
    buf.p2(len(sub_interfaces))
    for dest_combined, iface_id, if_type in sub_interfaces:
        buf.pdata(_word(dest_combined))
        buf.p2(iface_id)
        buf.p1(if_type)
    for combined, start, end, ev1, ev2 in events:
        buf.pdata(_word(combined))
        buf.p2(start)
        buf.p2(end)
        buf.pdata(_word(ev1))
        buf.pdata(_word(ev2))
    return ServerProt.IF_RESYNC_V2, buf.to_bytes()


def trigger_on_dialog_abort():
    return ServerProt.TRIGGER_ONDIALOGABORT, b""
