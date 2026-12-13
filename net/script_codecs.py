"""Revision 243 RUNCLIENTSCRIPT argument encoding."""
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def run_client_script(script_id, *args):
    """Write types in call order, values in reverse order and the script ID last."""
    buf = JagBuf(capacity=256)
    buf.pjstr("".join("s" if isinstance(value, str) else "i" for value in args))
    for value in reversed(args):
        if isinstance(value, str):
            buf.pjstr(value)
        else:
            buf.p4(value)
    buf.p4(script_id)
    return ServerProt.RUNCLIENTSCRIPT, buf.to_bytes()
