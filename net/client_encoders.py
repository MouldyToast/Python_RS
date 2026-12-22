"""Client payloads for revision 243 widget and world interactions."""
import struct

from net.interaction_codecs_r243 import OPPLAYER_FIELDS
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt


def opobj(op, obj_id, x, z, *, ctrl=False):
    payload = JagBuf()
    modifier = int(ctrl)
    packet = getattr(ClientProt, f"OPOBJ{op}_V2")
    if op == 1:
        payload.p2_alt2(x)
        payload.p1_alt1(0)
        payload.p2(z)
        payload.p1_alt3(modifier)
        payload.p2(obj_id)
    elif op == 2:
        payload.p2_alt3(x)
        payload.p1_alt1(modifier)
        payload.p2(z)
        payload.p2_alt2(obj_id)
        payload.p1_alt2(0)
    elif op == 3:
        payload.p2_alt2(x)
        payload.p1(modifier)
        payload.p2(obj_id)
        payload.p1(0)
        payload.p2_alt1(z)
    elif op == 4:
        payload.p1_alt1(modifier)
        payload.p2_alt3(x)
        payload.p1_alt1(0)
        payload.p2_alt1(obj_id)
        payload.p2_alt2(z)
    elif op == 5:
        payload.p1_alt1(0)
        payload.p1(modifier)
        payload.p2(x)
        payload.p2(obj_id)
        payload.p2(z)
    return packet, payload.to_bytes()


def examine_obj(obj_id, x, z):
    payload = JagBuf()
    payload.p2_alt3(x)
    payload.p2_alt3(z)
    payload.p2_alt1(obj_id)
    return ClientProt.EXAMINE_OBJ_V2, payload.to_bytes()


def opobjt(uid, slot, item_id, obj_id, x, z, *, ctrl=False):
    payload = JagBuf()
    payload.p2_alt2(z)
    payload.p2_alt3(item_id)
    payload.p2_alt3(x)
    payload.p1_alt3(int(ctrl))
    payload.p2(slot)
    payload.p4(uid)
    payload.p2_alt3(obj_id)
    return ClientProt.OPOBJT_V2, payload.to_bytes()


def opplayer(op, index, *, ctrl=False):
    payload = JagBuf()
    for field in OPPLAYER_FIELDS[op - 1]:
        getattr(payload, "p" + field[1:])(int(ctrl) if field.startswith("g1") else index)
    return getattr(ClientProt, f"OPPLAYER{op}"), payload.to_bytes()


def opplayert(uid, slot, item_id, index, *, ctrl=False):
    payload = JagBuf()
    payload.p2(slot)
    payload.p4(uid)
    payload.p2_alt1(index)
    payload.p2_alt3(item_id)
    payload.p1_alt3(int(ctrl))
    return ClientProt.OPPLAYERT_V2, payload.to_bytes()


def opnpc(op, index, *, ctrl=False):
    payload = JagBuf()
    modifier = int(ctrl)
    if op == 1:
        packet = ClientProt.OPNPC1_V2
        payload.p1_alt3(modifier)
        payload.p2_alt3(index)
        payload.p1_alt1(0)
    elif op == 2:
        packet = ClientProt.OPNPC2_V2
        payload.p1_alt1(0)
        payload.p2_alt1(index)
        payload.p1_alt2(modifier)
    elif op == 3:
        packet = ClientProt.OPNPC3_V2
        payload.p1_alt1(modifier)
        payload.p1_alt3(0)
        payload.p2_alt3(index)
    elif op == 4:
        packet = ClientProt.OPNPC4_V2
        payload.p1_alt2(0)
        payload.p1(modifier)
        payload.p2_alt3(index)
    elif op == 5:
        packet = ClientProt.OPNPC5_V2
        payload.p1_alt2(0)
        payload.p2_alt3(index)
        payload.p1_alt2(modifier)
    else:
        raise ValueError("NPC option must be between 1 and 5")
    return packet, payload.to_bytes()


def examine_npc(type_id):
    payload = JagBuf()
    payload.p2_alt3(type_id)
    return ClientProt.EXAMINE_NPC, payload.to_bytes()


def opnpct(uid, slot, item_id, index, *, ctrl=False):
    payload = JagBuf()
    payload.p2_alt1(index)
    payload.p2_alt1(slot)
    payload.p1_alt3(int(ctrl))
    payload.p4(uid)
    payload.p2(item_id)
    return ClientProt.OPNPCT_V2, payload.to_bytes()


def oploc(op, loc_id, x, z, *, ctrl=False):
    # The V3 packets carry the full revision-243 loc ID.
    payload = JagBuf()
    modifier = int(ctrl)
    if op == 1:
        packet = ClientProt.OPLOC1_V3
        payload.p1_alt3(0)
        payload.p2(x)
        payload.p3(loc_id)
        payload.p1(modifier)
        payload.p2_alt3(z)
    elif op == 2:
        packet = ClientProt.OPLOC2_V3
        payload.p2_alt2(z)
        payload.p3(loc_id)
        payload.p2_alt1(x)
        payload.p1_alt1(0)
        payload.p1_alt3(modifier)
    elif op == 3:
        packet = ClientProt.OPLOC3_V3
        payload.p1_alt2(0)
        payload.p2_alt3(x)
        payload.p2(z)
        payload.p1(modifier)
        payload.p3_alt3(loc_id)
    elif op == 4:
        packet = ClientProt.OPLOC4_V3
        payload.p3_alt3(loc_id)
        payload.p2(x)
        payload.p1_alt2(modifier)
        payload.p2_alt3(z)
        payload.p1_alt1(0)
    elif op == 5:
        packet = ClientProt.OPLOC5_V3
        payload.p2_alt1(x)
        payload.p1_alt2(modifier)
        payload.p3_alt3(loc_id)
        payload.p1_alt3(0)
        payload.p2_alt2(z)
    else:
        raise ValueError("Scenery option must be between 1 and 5")
    return packet, payload.to_bytes()


def examine_loc(loc_id):
    payload = JagBuf()
    payload.p3_alt2(loc_id)
    return ClientProt.EXAMINE_LOC_V2, payload.to_bytes()


def oploct(uid, slot, item_id, loc_id, x, z, *, ctrl=False):
    payload = JagBuf()
    payload.p2_alt1(z)
    payload.p4_alt1(uid)
    payload.p2(item_id)
    payload.p1_alt2(int(ctrl))
    payload.p2_alt3(slot)
    payload.p2_alt1(x)
    payload.p3_alt2(loc_id)
    return ClientProt.OPLOCT_V3, payload.to_bytes()


def close_modal():
    return ClientProt.CLOSE_MODAL, b""


def resume_countdialog(amount):
    return ClientProt.RESUME_P_COUNTDIALOG, struct.pack(">i", amount)


def resume_namedialog(name):
    buf = JagBuf()
    buf.pjstr(name)
    return ClientProt.RESUME_P_NAMEDIALOG, buf.to_bytes()


def resume_pause_button(uid, slot):
    buf = JagBuf(capacity=6)
    buf.p4_alt1(uid)
    buf.p2_alt3(slot)
    return ClientProt.RESUME_PAUSEBUTTON, buf.to_bytes()


def if_script_trigger(uid, slot, crc, args):
    buf = JagBuf()
    buf.p2(0xffff)
    buf.p2_alt2(slot)
    buf.p4_alt3(uid)
    buf.p4_alt2(crc)
    for value in args:
        encoded = (value << 1) ^ (value >> 31)
        while encoded >= 128:
            buf.p1(128 | (encoded & 127))
            encoded >>= 7
        buf.p1(encoded)
    return ClientProt.IF_SCRIPT_TRIGGER, buf.to_bytes()


def if_buttonx(uid, op, slot=-1, item_id=-1):
    payload = struct.pack(">IHHB", uid, slot & 0xFFFF, item_id & 0xFFFF, op)
    return ClientProt.IF_BUTTONX, payload


def if_subop(uid, op, slot, item_id, sub_op_id):
    payload = struct.pack(">IHHBB", uid, slot & 0xFFFF, item_id & 0xFFFF, op, sub_op_id - 1)
    return ClientProt.IF_SUBOP, payload


def if_buttond(uid, source_slot, target_slot, source_item, target_item, *, target_uid=None):
    payload = JagBuf()
    payload.p4_alt3(uid if target_uid is None else target_uid)
    payload.p2_alt2(target_slot)
    payload.p4_alt1(uid)
    payload.p2_alt1(target_item)
    payload.p2_alt2(source_slot)
    payload.p2_alt3(source_item)
    return ClientProt.IF_BUTTOND, payload.to_bytes()


def if_buttont(uid, source_slot, target_slot, source_item, target_item):
    payload = JagBuf()
    payload.p2_alt3(target_slot)
    payload.p4_alt1(uid)
    payload.p2_alt1(source_slot)
    payload.p4(uid)
    payload.p2(target_item)
    payload.p2(source_item)
    return ClientProt.IF_BUTTONT, payload.to_bytes()
