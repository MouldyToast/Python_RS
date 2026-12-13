"""Revision 243 NPC update packets. Selection and target history belong to each observer."""
from net.packet_framing import JagBuf
from net.actor_codecs import write_npc_hitmarks, write_npc_headbar
from net.protocol_defs_r243 import ServerProt

# Revision 243 flags and block order from RSProx's NpcInfoClient.
V6_EXT_EXACT_MOVE = 0x400
V6_EXT_OPS = 0x800
V6_EXT_SAY = 0x80
V6_EXT_FACING = 0x8
V6_EXT_SEQUENCE = 0x2
V6_EXT_HITMARKS = 0x10000
V6_EXT_HEADBARS = 0x1000000
V6_EXTENDED_SHORT = 0x4
V6_EXTENDED_MEDIUM = 0x2000
V6_EXTENDED_INT = 0x200000
V6_TYPE_WIDTHS = (12, 14, 17, 24)

EMPTY_NPC_INFO = b"\x00"


def encode_updates(player_x, player_z, tracked, additions):
    """Write tracked slots in client order, then new NPCs, then the queued masks."""
    large = any(not (-32 <= npc.cur_x - player_x <= 31 and -32 <= npc.cur_z - player_z <= 31)
                for npc, _ in additions)
    delta_bits = 8 if large else 6
    delta_mask = (1 << delta_bits) - 1
    buf = JagBuf(capacity=64 + 8 * (len(tracked) + len(additions)))
    buf.init_bit_access()
    ext_queue = []
    buf.p_bits(8, len(tracked))
    for update in tracked:
        if update is None:
            buf.p_bits(1, 1)
            buf.p_bits(2, 3)
            continue
        npc, face_index, walk_dir = update
        ext = npc.has_extended_info() or face_index is not None
        if walk_dir is not None:
            buf.p_bits(1, 1)
            buf.p_bits(2, 1)
            buf.p_bits(3, walk_dir)
            buf.p_bits(1, int(ext))
        elif ext:
            buf.p_bits(1, 1)
            buf.p_bits(2, 0)
        else:
            buf.p_bits(1, 0)
        if ext:
            ext_queue.append((npc, face_index))

    for npc, face_index in additions:
        ext = npc.has_extended_info() or face_index is not None
        _write_add(
            buf, npc.index, npc.type_id,
            (npc.cur_x - player_x) & delta_mask,
            (npc.cur_z - player_z) & delta_mask,
            npc.last_direction, npc.teleport_jump is not False, ext, delta_bits,
        )
        if ext:
            ext_queue.append((npc, face_index))
    if ext_queue:
        buf.p_bits(16, 0xffff)
    buf.finish_bit_access()
    for npc, face_index in ext_queue:
        _p_extended_v6(buf, npc, face_index)
    prot = ServerProt.NPC_INFO_LARGE_V6 if large else ServerProt.NPC_INFO_SMALL_V6
    return buf.to_bytes(), prot


def empty_update():
    return EMPTY_NPC_INFO, ServerProt.NPC_INFO_SMALL_V6


def _p_extended_v6(buf, npc, face_index):
    ops = npc.visible_ops is not None
    say = npc.say_text is not None
    facing = (face_index is not None or npc.face_angle is not None
              or npc.pending_face_tile is not None)
    sequence = npc.anim_id is not None
    hits = bool(npc.hitsplats)
    headbar = npc.headbar is not None
    flag = (
        V6_EXT_EXACT_MOVE * (npc.pending_exact_move is not None) | V6_EXT_OPS * ops | V6_EXT_SAY * say | V6_EXT_FACING * facing
        | V6_EXT_SEQUENCE * sequence | V6_EXT_HITMARKS * hits
        | V6_EXT_HEADBARS * headbar
    )
    _write_extended_flags(buf, flag, V6_EXTENDED_SHORT, V6_EXTENDED_MEDIUM, V6_EXTENDED_INT)
    if ops:
        buf.p1_alt1(npc.visible_ops & 0x1F)
    if say:
        buf.pjstr(npc.say_text)
    if npc.pending_exact_move is not None:
        dx, dz, start, end, angle = npc.pending_exact_move
        buf.p1(dx)
        buf.p1_alt1(dz)
        buf.p1_alt2(0)
        buf.p1_alt1(0)
        buf.p2_alt3(start)
        buf.p2(end)
        buf.p2_alt3(angle)
    if face_index is not None:
        _write_facing(buf, face_index)
    elif npc.face_angle is not None:
        angle, instant = npc.face_angle
        buf.p1_alt1((2 << 3) | (int(instant) << 6))
        buf.p_smart_1or2(angle)
    elif npc.pending_face_tile is not None:
        x, z = npc.pending_face_tile
        buf.p1_alt1(1 << 3)  # Kind.Loc, gradual, cancel on walk
        buf.p_smart_1or2(x)
        buf.p_smart_1or2(z)
        buf.p_smart_1or2(0x11)  # 1x1 target (setFaceCoordGrid)
    if sequence:
        buf.p2_alt3(npc.anim_id & 0xFFFF)
        buf.p1(npc.anim_delay & 0xFF)
    if hits:
        write_npc_hitmarks(buf, npc.hitsplats)
    if headbar:
        write_npc_headbar(buf, npc.headbar)


def _write_add(buf, index, type_id, dx, dz, direction, jump, extended, delta_bits):
    buf.p_bits(16, index)
    if not 0 <= type_id < (1 << 24):
        raise ValueError(f"NPC type ID out of range: {type_id}")
    for code, width in enumerate(V6_TYPE_WIDTHS):
        if type_id < (1 << width):
            break
    buf.p_bits(2, code)
    buf.p_bits(width, type_id)
    buf.p_bits(1, int(jump))
    buf.p_bits(1, int(extended))
    buf.p_bits(3, direction)
    buf.p_bits(delta_bits, dx)
    buf.p_bits(1, 0)  # no spawn clock
    buf.p_bits(delta_bits, dz)


def _write_extended_flags(buf, flag, short_flag, medium_flag, int_flag):
    if flag & ~0xFF:
        flag |= short_flag
    if flag & ~0xFFFF:
        flag |= medium_flag
    if flag & ~0xFFFFFF:
        flag |= int_flag

    buf.p1(flag & 0xFF)
    if flag & short_flag:
        buf.p1((flag >> 8) & 0xFF)
    if flag & medium_flag:
        buf.p1((flag >> 16) & 0xFF)
    if flag & int_flag:
        buf.p1((flag >> 24) & 0xFF)


def _write_facing(buf, face_index):
    if face_index < 0:
        buf.p1_alt1(3 << 3)  # reset facing
    else:
        buf.p1_alt1(0)  # face an entity, cancel on walk
        buf.p_smart_1or2(2)  # player
        buf.p_smart_2or4_null(face_index)
        buf.p_smart_1or2(0)  # fallback angle


def encode_npc_info_we_add(npc_index, type_id, local_x, local_z,
                           direction=6, jump=True):
    """NPC_INFO_LARGE_V6 payload adding ONE npc in a WORLD ENTITY
    context section (client-only add — no server-side NPC).

    SET_NPC_UPDATE_ORIGIN in the entity section is (0x00, 0x00) and the
    fresh entity world's baseX/baseZ are 0 (origin decodes BEFORE the
    REBUILD), so the client's npc base coord is (0, 0) at the level set
    by SET_ACTIVE_WORLD(entity, level). Add deltas are therefore the
    npc's ENTITY-LOCAL coords directly — (3, 3) for the raft HP NPC —
    and the level rides the active world, not this payload.

    LARGE (8-bit signed deltas) because entity-local coords reach 63 in
    an 8x8-zone subscene, past SMALL's +31; also matches the capture.

    The spawn clock flag is 0: the real game sends creationcycle=map_clock but
    rsprot documents spawnCycle as C++-client-only; RuneLite ignores it.
    direction 6 = jag angle 0 = south (capture spawnangle). jump=1 on
    fresh spawns per rsprot's low-resolution change encoder.
    """
    buf = JagBuf(capacity=16)
    buf.init_bit_access()
    buf.p_bits(8, 0)                     # high-res count: none tracked
    _write_add(buf, npc_index, type_id, local_x & 0xFF, local_z & 0xFF,
               direction, jump, False, 8)
    buf.finish_bit_access()
    return buf.to_bytes()
