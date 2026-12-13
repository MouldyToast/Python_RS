"""Revision 243 interaction payloads from the RSProx desktop decoders."""

from collections.abc import Callable
from typing import NamedTuple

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


def decode_examine_loc(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g2_alt1()}


def decode_examine_loc_v2(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g3_alt2()}


def decode_oploct_v2(payload):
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


def decode_oploct_v3(payload):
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


def decode_examine_npc(payload):
    buf = JagBuf(payload)
    return {"type_id": buf.g2_alt3()}


def decode_opnpct_v2(payload):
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


def decode_examine_obj_v2(payload):
    buf = JagBuf(payload)
    return {
        "x": buf.g2_alt3(),
        "z": buf.g2_alt3(),
        "type_id": buf.g2_alt1(),
    }


def decode_opobjt_v2(payload):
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


def decode_opplayert_v2(payload):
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


class InteractionBinding(NamedTuple):
    name: str
    kind: str
    op: int | str
    decode: Callable[[bytes], dict]


def _bindings():
    bindings = {}

    def bind(name, kind, op, decode):
        opcode = getattr(ClientProt, name)[0]
        if opcode in bindings:
            raise ValueError(f"Duplicate interaction opcode {opcode}")
        bindings[opcode] = InteractionBinding(name, kind, op, decode)

    bind("OPLOC1_V2", "loc", 1, decode_oploc1_v2)
    bind("OPLOC1_V3", "loc", 1, decode_oploc1_v3)
    bind("OPLOC2_V2", "loc", 2, decode_oploc2_v2)
    bind("OPLOC2_V3", "loc", 2, decode_oploc2_v3)
    bind("OPLOC3_V2", "loc", 3, decode_oploc3_v2)
    bind("OPLOC3_V3", "loc", 3, decode_oploc3_v3)
    bind("OPLOC4_V2", "loc", 4, decode_oploc4_v2)
    bind("OPLOC4_V3", "loc", 4, decode_oploc4_v3)
    bind("OPLOC5_V2", "loc", 5, decode_oploc5_v2)
    bind("OPLOC5_V3", "loc", 5, decode_oploc5_v3)
    bind("EXAMINE_LOC", "loc", "examine", decode_examine_loc)
    bind("EXAMINE_LOC_V2", "loc", "examine", decode_examine_loc_v2)
    bind("OPLOCT_V2", "loc", "t", decode_oploct_v2)
    bind("OPLOCT_V3", "loc", "t", decode_oploct_v3)
    bind("OPNPC1_V2", "npc", 1, decode_opnpc1_v2)
    bind("OPNPC2_V2", "npc", 2, decode_opnpc2_v2)
    bind("OPNPC3_V2", "npc", 3, decode_opnpc3_v2)
    bind("OPNPC4_V2", "npc", 4, decode_opnpc4_v2)
    bind("OPNPC5_V2", "npc", 5, decode_opnpc5_v2)
    bind("EXAMINE_NPC", "npc", "examine", decode_examine_npc)
    bind("OPNPCT_V2", "npc", "t", decode_opnpct_v2)
    bind("OPOBJ1_V2", "obj", 1, decode_opobj1_v2)
    bind("OPOBJ2_V2", "obj", 2, decode_opobj2_v2)
    bind("OPOBJ3_V2", "obj", 3, decode_opobj3_v2)
    bind("OPOBJ4_V2", "obj", 4, decode_opobj4_v2)
    bind("OPOBJ5_V2", "obj", 5, decode_opobj5_v2)
    bind("EXAMINE_OBJ_V2", "obj", "examine", decode_examine_obj_v2)
    bind("OPOBJT_V2", "obj", "t", decode_opobjt_v2)
    bind("OPPLAYERT_V2", "player", "t", decode_opplayert_v2)
    for op, fields in enumerate(OPPLAYER_FIELDS, 1):
        bind(f"OPPLAYER{op}", "player", op, player_option_decoder(fields))
    return bindings


INTERACTIONS = _bindings()
# Existing diagnostic tools consume (name, decoder) pairs.
INTERACTION_PACKETS = {opcode: (entry.name, entry.decode) for opcode, entry in INTERACTIONS.items()}
