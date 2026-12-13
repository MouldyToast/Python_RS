"""Revision 243 combat blocks shared by player and NPC update writers."""
from net.packet_framing import JagBuf


def _write_hits(buf, hits):
    for hit_type, value, delay in hits:
        buf.p_smart_1or2(hit_type)
        buf.p_smart_1or2(value)
        buf.p_smart_1or2(delay)
        buf.p_smart_1or2(4)  # Maximum simultaneous hitmarks.


def _write_static_bar(buf, headbar):
    bar_type, fill = headbar
    buf.p_smart_1or2(bar_type)
    buf.p_smart_1or2(0)  # Static bar.
    buf.p_smart_1or2(0)  # No delay.
    buf.p1(fill)


def player_hitmarks(hits):
    buf = JagBuf(capacity=64)
    buf.p1_alt3(len(hits))
    _write_hits(buf, hits)
    return buf.to_bytes()


def player_headbar(headbar):
    buf = JagBuf(capacity=8)
    buf.p1_alt3(1)
    _write_static_bar(buf, headbar)
    return buf.to_bytes()


def write_npc_hitmarks(buf, hits):
    buf.p1(len(hits))
    _write_hits(buf, hits)


def write_npc_headbar(buf, headbar):
    buf.p1(1)
    _write_static_bar(buf, headbar)
