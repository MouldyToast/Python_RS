"""Revision 243 RUNCLIENTSCRIPT argument encoding."""
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


class ScriptLong(int):
    """Select a signed 64-bit argument even when the value fits in 32 bits."""


class ScriptStrings(tuple):
    """Select a string array for an otherwise ambiguous empty sequence."""


def _kind(value):
    if isinstance(value, ScriptLong):
        return "Ï"
    if isinstance(value, int):
        return "i"
    if isinstance(value, str):
        return "s"
    if isinstance(value, (list, tuple)):
        if (value or isinstance(value, ScriptStrings)) and all(isinstance(x, str) for x in value):
            return "X"
        if not isinstance(value, ScriptStrings) and all(type(x) is int for x in value):
            return "W"
    raise TypeError("Expected a script integer, long, string or homogeneous array")


def _string(buf, value):
    if "\0" in value:
        raise ValueError("Embedded null in script string")
    buf.pjstr(value)


def run_client_script(script_id, *args):
    """Write types in call order, values in reverse order and the script ID last."""
    types = "".join(map(_kind, args))
    buf = JagBuf(capacity=256)
    buf.pjstr(types)
    for kind, value in zip(reversed(types), reversed(args)):
        if kind == "i":
            buf.p4(value)
        elif kind == "s":
            _string(buf, value)
        elif kind == "Ï":
            buf.pdata(value.to_bytes(8, "big", signed=True))
        elif kind == "W":
            buf.p_uleb128(len(value))
            for item in value:
                buf.p_zigzag(item)
        else:
            buf.p_uleb128(len(value))
            for item in value:
                _string(buf, item)
    buf.p4(script_id)
    return ServerProt.RUNCLIENTSCRIPT, buf.to_bytes()
