"""Revision 243 interaction payloads from the RSProx desktop decoders."""

from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt


def decode_oploc1_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2(),
        "z": buf.g2(),
        "id": buf.g2_alt3(),
        "subop": buf.g1_alt2(),
        "ctrl": buf.g1_alt2() == 1,
    }


def decode_oploc1_v3(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt3(),
        "x": buf.g2(),
        "id": buf.g3(),
        "ctrl": buf.g1() == 1,
        "z": buf.g2_alt3(),
    }


def decode_oploc2_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt1(),
        "id": buf.g2_alt2(),
        "z": buf.g2(),
        "x": buf.g2_alt1(),
        "ctrl": buf.g1() == 1,
    }


def decode_oploc2_v3(payload):
    buf = JagBuf(payload)
    return {
        "z": buf.g2_alt2(),
        "id": buf.g3(),
        "x": buf.g2_alt1(),
        "subop": buf.g1_alt1(),
        "ctrl": buf.g1_alt3() == 1,
    }


def decode_oploc3_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1(),
        "ctrl": buf.g1_alt3() == 1,
        "id": buf.g2_alt1(),
        "z": buf.g2_alt2(),
        "x": buf.g2_alt3(),
    }


def decode_oploc3_v3(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt2(),
        "x": buf.g2_alt3(),
        "z": buf.g2(),
        "ctrl": buf.g1() == 1,
        "id": buf.g3_alt3(),
    }


def decode_oploc4_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt2(),
        "subop": buf.g1_alt1(),
        "id": buf.g2_alt1(),
        "z": buf.g2_alt1(),
        "ctrl": buf.g1_alt2() == 1,
    }


def decode_oploc4_v3(payload):
    buf = JagBuf(payload)
    return {
        "id": buf.g3_alt3(),
        "x": buf.g2(),
        "ctrl": buf.g1_alt2() == 1,
        "z": buf.g2_alt3(),
        "subop": buf.g1_alt1(),
    }


def decode_oploc5_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1(),
        "x": buf.g2_alt1(),
        "z": buf.g2_alt1(),
        "ctrl": buf.g1_alt2() == 1,
        "id": buf.g2_alt3(),
    }


def decode_oploc5_v3(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt1(),
        "ctrl": buf.g1_alt2() == 1,
        "id": buf.g3_alt3(),
        "subop": buf.g1_alt3(),
        "z": buf.g2_alt2(),
    }


def decode_oploc6_v1(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g2_alt1()}


def decode_oploc6_v2(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g3_alt2()}


def decode_oploct_v1(payload):
    buf = JagBuf(payload)
    return {
        "obj": buf.g2_alt1(),
        "x": buf.g2_alt1(),
        "z": buf.g2_alt2(),
        "id": buf.g2_alt3(),
        "component": buf.g4_alt2(),
        "sub": buf.g2_alt1(),
        "ctrl": buf.g1_alt1() == 1,
    }


def decode_oploct_v2(payload):
    buf = JagBuf(payload)
    return {
        "z": buf.g2_alt1(),
        "component": buf.g4_alt1(),
        "obj": buf.g2(),
        "ctrl": buf.g1_alt2() == 1,
        "sub": buf.g2_alt3(),
        "x": buf.g2_alt1(),
        "id": buf.g3_alt2(),
    }


def decode_opnpc1_v2(payload):
    buf = JagBuf(payload)
    return {
        "ctrl": buf.g1_alt3() == 1,
        "index": buf.g2_alt3(),
        "subop": buf.g1_alt1(),
    }


def decode_opnpc2_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt1(),
        "index": buf.g2_alt1(),
        "ctrl": buf.g1_alt2() == 1,
    }


def decode_opnpc3_v2(payload):
    buf = JagBuf(payload)
    return {
        "ctrl": buf.g1_alt1() == 1,
        "subop": buf.g1_alt3(),
        "index": buf.g2_alt3(),
    }


def decode_opnpc4_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt2(),
        "ctrl": buf.g1() == 1,
        "index": buf.g2_alt3(),
    }


def decode_opnpc5_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt2(),
        "index": buf.g2_alt3(),
        "ctrl": buf.g1_alt2() == 1,
    }


def decode_opnpc6(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g2_alt3()}


def decode_opnpct(payload):
    buf = JagBuf(payload)
    return {
        "index": buf.g2_alt1(),
        "sub": buf.g2_alt1(),
        "ctrl": buf.g1_alt3() == 1,
        "component": buf.g4(),
        "obj": buf.g2(),
    }


def decode_opobj1_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt2(),
        "subop": buf.g1_alt1(),
        "z": buf.g2(),
        "ctrl": buf.g1_alt3() == 1,
        "id": buf.g2(),
    }


def decode_opobj2_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt3(),
        "ctrl": buf.g1_alt1() == 1,
        "z": buf.g2(),
        "id": buf.g2_alt2(),
        "subop": buf.g1_alt2(),
    }


def decode_opobj3_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt2(),
        "ctrl": buf.g1() == 1,
        "id": buf.g2(),
        "subop": buf.g1(),
        "z": buf.g2_alt1(),
    }


def decode_opobj4_v2(payload):
    buf = JagBuf(payload)
    return {
        "ctrl": buf.g1_alt1() == 1,
        "x": buf.g2_alt3(),
        "subop": buf.g1_alt1(),
        "id": buf.g2_alt1(),
        "z": buf.g2_alt2(),
    }


def decode_opobj5_v2(payload):
    buf = JagBuf(payload)
    return {
        "subop": buf.g1_alt1(),
        "ctrl": buf.g1() == 1,
        "x": buf.g2(),
        "id": buf.g2(),
        "z": buf.g2(),
    }


def decode_opobj6(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt3(),
        "z": buf.g2_alt3(),
        "type_id": buf.g2_alt1(),
    }


def decode_opobjt(payload):
    buf = JagBuf(payload)
    return {
        "z": buf.g2_alt2(),
        "obj": buf.g2_alt3(),
        "x": buf.g2_alt3(),
        "ctrl": buf.g1_alt3() == 1,
        "sub": buf.g2(),
        "component": buf.g4(),
        "id": buf.g2_alt3(),
    }


def decode_opplayert(payload):
    buf = JagBuf(payload)
    return {
        "sub": buf.g2(),
        "component": buf.g4(),
        "index": buf.g2_alt1(),
        "obj": buf.g2_alt3(),
        "ctrl": buf.g1_alt3() == 1,
    }


# RSProx v243 OpPlayer1Decoder through OpPlayer8Decoder. A leading ctrl
# field is distinguished by width, leaving the slot in ClientProt.
OPPLAYER_FIELDS = (
    ("g1", "g2_alt3"), ("g1_alt3", "g2_alt3"),
    ("g2_alt3", "g1_alt1"), ("g2_alt2", "g1_alt2"),
    ("g2_alt3", "g1"), ("g2_alt3", "g1_alt1"),
    ("g1_alt3", "g2_alt3"), ("g1", "g2_alt2"),
)


def player_option_decoder(fields):
    def decode(payload):
        buf = JagBuf(payload)
        info = {}
        for field in fields:
            value = getattr(buf, field)()
            if field.startswith("g1"):
                info["ctrl"] = value == 1
            else:
                info["index"] = value
        return info
    return decode


# Route each decoded wire variant to its existing gameplay operation.
INTERACTION_PACKETS = {
    ClientProt.OPLOC1_V2[0]: ("OPLOC1_V2", decode_oploc1_v2),
    ClientProt.OPLOC1_V3[0]: ("OPLOC1_V3", decode_oploc1_v3),
    ClientProt.OPLOC2_V2[0]: ("OPLOC2_V2", decode_oploc2_v2),
    ClientProt.OPLOC2_V3[0]: ("OPLOC2_V3", decode_oploc2_v3),
    ClientProt.OPLOC3_V2[0]: ("OPLOC3_V2", decode_oploc3_v2),
    ClientProt.OPLOC3_V3[0]: ("OPLOC3_V3", decode_oploc3_v3),
    ClientProt.OPLOC4_V2[0]: ("OPLOC4_V2", decode_oploc4_v2),
    ClientProt.OPLOC4_V3[0]: ("OPLOC4_V3", decode_oploc4_v3),
    ClientProt.OPLOC5_V2[0]: ("OPLOC5_V2", decode_oploc5_v2),
    ClientProt.OPLOC5_V3[0]: ("OPLOC5_V3", decode_oploc5_v3),
    ClientProt.OPLOC6_V1[0]: ("OPLOC6_V1", decode_oploc6_v1),
    ClientProt.OPLOC6_V2[0]: ("OPLOC6_V2", decode_oploc6_v2),
    ClientProt.OPLOCT_V1[0]: ("OPLOCT_V1", decode_oploct_v1),
    ClientProt.OPLOCT_V2[0]: ("OPLOCT_V2", decode_oploct_v2),
    ClientProt.OPNPC1_V2[0]: ("OPNPC1_V2", decode_opnpc1_v2),
    ClientProt.OPNPC2_V2[0]: ("OPNPC2_V2", decode_opnpc2_v2),
    ClientProt.OPNPC3_V2[0]: ("OPNPC3_V2", decode_opnpc3_v2),
    ClientProt.OPNPC4_V2[0]: ("OPNPC4_V2", decode_opnpc4_v2),
    ClientProt.OPNPC5_V2[0]: ("OPNPC5_V2", decode_opnpc5_v2),
    ClientProt.OPNPC6[0]: ("OPNPC6", decode_opnpc6),
    ClientProt.OPNPCT[0]: ("OPNPCT", decode_opnpct),
    ClientProt.OPOBJ1_V2[0]: ("OPOBJ1_V2", decode_opobj1_v2),
    ClientProt.OPOBJ2_V2[0]: ("OPOBJ2_V2", decode_opobj2_v2),
    ClientProt.OPOBJ3_V2[0]: ("OPOBJ3_V2", decode_opobj3_v2),
    ClientProt.OPOBJ4_V2[0]: ("OPOBJ4_V2", decode_opobj4_v2),
    ClientProt.OPOBJ5_V2[0]: ("OPOBJ5_V2", decode_opobj5_v2),
    ClientProt.OPOBJ6[0]: ("OPOBJ6", decode_opobj6),
    ClientProt.OPOBJT[0]: ("OPOBJT", decode_opobjt),
    ClientProt.OPPLAYERT[0]: ("OPPLAYERT", decode_opplayert),
}


for _op, _fields in enumerate(OPPLAYER_FIELDS, 1):
    _name = f"OPPLAYER{_op}"
    INTERACTION_PACKETS[getattr(ClientProt, _name)[0]] = (_name, player_option_decoder(_fields))
