"""Revision 243 interface output. Callers own interface state and delivery."""
from net.interface_codecs import pack_combined
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def open_top(interface_id: int):
    buf = JagBuf(capacity=2)
    buf.p2_alt3(interface_id)
    return (ServerProt.IF_OPENTOP, buf.to_bytes())


def close_sub(interface_id: int, component_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=4)
    buf.p4(combined)
    return (ServerProt.IF_CLOSESUB, buf.to_bytes())


def move_sub(src_interface: int, src_component: int, dest_interface: int, dest_component: int):
    src_combined = pack_combined(src_interface, src_component)
    dest_combined = pack_combined(dest_interface, dest_component)
    buf = JagBuf(capacity=8)
    buf.pdata(dest_combined.to_bytes(4, 'big'))
    buf.pdata(src_combined.to_bytes(4, 'big'))
    return (ServerProt.IF_MOVESUB, buf.to_bytes())


def set_text(interface_id: int, component_id: int, text: str):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=len(text) + 5)
    buf.pdata(combined.to_bytes(4, 'big'))
    buf.pjstr(text)
    return (ServerProt.IF_SETTEXT, buf.to_bytes())


def set_hide(interface_id: int, component_id: int, hidden: bool):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=5)
    buf.p4_alt3(combined)
    buf.p1(1 if hidden else 0)
    return (ServerProt.IF_SETHIDE, buf.to_bytes())


def set_object(interface_id: int, component_id: int, obj_id: int, count: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=10)
    buf.p4_alt3(count)
    buf.pdata(combined.to_bytes(4, 'little'))
    buf.p2_alt2(obj_id)
    return (ServerProt.IF_SETOBJECT, buf.to_bytes())


def set_anim(interface_id: int, component_id: int, anim_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.pdata(combined.to_bytes(4, 'big'))
    buf.p2_alt1(anim_id)
    return (ServerProt.IF_SETANIM, buf.to_bytes())


def set_npc_head(interface_id: int, component_id: int, npc_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.pdata(combined.to_bytes(4, 'big'))
    buf.p2(npc_id)
    return (ServerProt.IF_SETNPCHEAD, buf.to_bytes())


def set_npc_head_active(interface_id: int, component_id: int, npc_index: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.p2_alt2(npc_index)
    buf.p4_alt2(combined)
    return (ServerProt.IF_SETNPCHEAD_ACTIVE, buf.to_bytes())


def set_player_head(interface_id: int, component_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=4)
    buf.p4_alt2(combined)
    return (ServerProt.IF_SETPLAYERHEAD, buf.to_bytes())


def set_model_v2(interface_id: int, component_id: int, model_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=8)
    buf.p4_alt2(model_id)
    buf.p4_alt1(combined)
    return (ServerProt.IF_SETMODEL_V2, buf.to_bytes())


def set_position(interface_id: int, component_id: int, x: int, y: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=8)
    buf.p2_alt1(x)
    buf.pdata(combined.to_bytes(4, 'little'))
    buf.p2_alt3(y)
    return (ServerProt.IF_SETPOSITION, buf.to_bytes())


def set_colour(interface_id: int, component_id: int, colour_15bit: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.p2(colour_15bit)
    buf.p4_alt2(combined)
    return (ServerProt.IF_SETCOLOUR, buf.to_bytes())


def set_angle(interface_id: int, component_id: int, angle_x: int, angle_y: int, zoom: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=10)
    buf.p4_alt3(combined)
    buf.p2(zoom)
    buf.p2(angle_x)
    buf.p2_alt3(angle_y)
    return (ServerProt.IF_SETANGLE, buf.to_bytes())


def set_scroll_pos(interface_id: int, component_id: int, scroll_pos: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.p4_alt3(combined)
    buf.p2(scroll_pos)
    return (ServerProt.IF_SETSCROLLPOS, buf.to_bytes())


def set_rotate_speed(interface_id: int, component_id: int, x_speed: int, y_speed: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=8)
    buf.p2(y_speed)
    buf.p2_alt2(x_speed)
    buf.p4_alt3(combined)
    return (ServerProt.IF_SETROTATESPEED, buf.to_bytes())


def clear_inv(interface_id: int, component_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=4)
    buf.p4_alt2(combined)
    return (ServerProt.IF_CLEARINV, buf.to_bytes())


def set_player_model_self(interface_id: int, component_id: int, copy_objs: bool = True):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=5)
    buf.p1_alt3(1 if copy_objs else 0)
    buf.p4(combined)
    return (ServerProt.IF_SETPLAYERMODEL_SELF, buf.to_bytes())


def set_player_model_base_colour(interface_id: int, component_id: int, index: int, colour: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=6)
    buf.p1(index)
    buf.p1(colour)
    buf.p4(combined)
    return (ServerProt.IF_SETPLAYERMODEL_BASECOLOUR, buf.to_bytes())


def set_player_model_body_type(interface_id: int, component_id: int, body_type: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=5)
    buf.p4_alt2(combined)
    buf.p1(body_type)
    return (ServerProt.IF_SETPLAYERMODEL_BODYTYPE, buf.to_bytes())


def set_player_model_obj(interface_id: int, component_id: int, obj_id: int):
    combined = pack_combined(interface_id, component_id)
    buf = JagBuf(capacity=8)
    buf.p4_alt2(combined)
    buf.p4_alt3(obj_id)
    return (ServerProt.IF_SETPLAYERMODEL_OBJ, buf.to_bytes())


def resync_v2(top_level: int, sub_interfaces: list, events: list):
    sub_size = 7 * len(sub_interfaces)
    evt_size = 16 * len(events)
    buf = JagBuf(capacity=4 + sub_size + evt_size)
    buf.p2(top_level)
    buf.p2(len(sub_interfaces))
    for dest_combined, iface_id, if_type in sub_interfaces:
        buf.p4(dest_combined)
        buf.p2(iface_id)
        buf.p1(if_type)
    for combined, start, end, ev1, ev2 in events:
        buf.p4(combined)
        buf.p2(start)
        buf.p2(end)
        buf.p4(ev1)
        buf.p4(ev2)
    return (ServerProt.IF_RESYNC_V2, buf.to_bytes())


def trigger_on_dialog_abort():
    return ServerProt.TRIGGER_ONDIALOGABORT, b""
