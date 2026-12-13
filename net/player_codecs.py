"""Player state, menu controls and exchange updates for the active protocol."""
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def update_stat(stat_id, current_level, xp, invisible_boost=0):
    buf = JagBuf(capacity=7)
    buf.p1_alt3(stat_id)
    buf.p4(xp)
    buf.p1_alt3(invisible_boost)
    buf.p1_alt2(current_level)
    return ServerProt.UPDATE_STAT_V2, buf.to_bytes()


def run_energy(units):
    return ServerProt.UPDATE_RUNENERGY_V2, units.to_bytes(2, "big")


def run_weight(kg):
    return ServerProt.UPDATE_RUNWEIGHT, (kg & 0xffff).to_bytes(2, "big")


def player_op(slot, op_text, priority=False):
    buf = JagBuf(capacity=64)
    buf.p1_alt3(slot)
    buf.pjstr(op_text or "null")
    buf.p1_alt3(int(bool(priority)))
    return ServerProt.SET_PLAYER_OP, buf.to_bytes()


def interaction_mode(world_id, tile_mode, entity_mode):
    buf = JagBuf(capacity=4)
    buf.p2(world_id)
    buf.p1(tile_mode)
    buf.p1(entity_mode)
    return ServerProt.SET_INTERACTION_MODE, buf.to_bytes()


def reset_interaction_mode(world_id):
    return ServerProt.RESET_INTERACTION_MODE, (world_id & 0xffff).to_bytes(2, "big")


def operation_visibility(hidden):
    payload = bytes([int(bool(hidden))])
    for name in ("HIDENPCOPS", "HIDELOCOPS", "HIDEOBJOPS"):
        yield getattr(ServerProt, name), payload, name


def minimap(state):
    return ServerProt.MINIMAP_TOGGLE, bytes([state & 255])


def reset_hint_arrow():
    return ServerProt.HINT_ARROW, bytes(6)


def reset_animations():
    return ServerProt.RESET_ANIMS, b""


def reset_map_flag():
    return ServerProt.SET_MAP_FLAG_V2, b"\xff" * 4


def stockmarket_slot(slot, status, obj, price, count, completed_count, completed_gold):
    buf = JagBuf(capacity=20)
    buf.p1(slot)
    buf.p1(status)
    buf.p2(obj)
    buf.p4(price)
    buf.p4(count)
    buf.p4(completed_count)
    buf.p4(completed_gold)
    return ServerProt.UPDATE_STOCKMARKET_SLOT, buf.to_bytes()
