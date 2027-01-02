"""Revision 243 PLAYER_INFO_V2 mask order, continuation flags and byte blocks."""
import struct

from net.packet_framing import JagBuf
from net.actor_codecs import player_headbar, player_hitmarks


# TSPS interaction indices are shared with the browser. Native FACE uses a
# separate entity type followed by the unmodified slot.
PLAYER_INTERACTION_OFFSET = 0x10000

EXT_SHORT = 0x2
EXT_MEDIUM = 0x400
EXT_APPEARANCE = 0x1
EXT_MOVE_SPEED = 0x4000
EXT_TEMP_SPEED = 0x1000
EXT_CHAT = 0x2000
EXT_SEQUENCE = 0x20
EXT_HITMARKS = 0x10000
EXT_HEADBARS = 0x20000
EXT_FACE = 0x80
EXT_EXACT_MOVE = 0x8000
EXT_BLOCK_ORDER = (
    EXT_APPEARANCE, EXT_CHAT, EXT_MOVE_SPEED, EXT_HEADBARS,
    EXT_HITMARKS, EXT_TEMP_SPEED, EXT_EXACT_MOVE, EXT_FACE, EXT_SEQUENCE,
)


def encode_face(face_target):
    b = JagBuf(capacity=8)
    if face_target is None or face_target < 0:
        b.p1(3 << 3)          # reset — stop face-locking
    else:
        b.p1(0)
        player = face_target >= PLAYER_INTERACTION_OFFSET
        b.p_smart_1or2(2 if player else 1)
        b.p_smart_2or4_null(face_target - PLAYER_INTERACTION_OFFSET if player else face_target)
        b.p_smart_1or2(0)
    return b.to_bytes()


def encode_face_angle(angle, instant=True):
    """FACE block, Kind.Angle (rsprot PlayerFacingEncoder.buildFlag:
    walkMode | kind<<3 | instant<<6).

    instant=True  → persistent/first-add buffers — a brand-new
                    observer sees the player ALREADY at this angle,
                    not watch them turn to it.
    instant=False → tick buffer — existing observers see a smooth
                    turn toward the loc (mirrors RspCycle.applyFaceAngle)."""
    b = JagBuf(capacity=4)
    flag = (2 << 3)
    if instant:
        flag |= (1 << 6)
    b.p1(flag)
    b.p_smart_1or2(angle)
    return b.to_bytes()


def encode_move_speed(speed):
    return bytes(((128 - speed) & 0xFF,))


def chat_pattern(colour, pattern):
    if 13 <= colour <= 20:
        length = colour - 12
        return bytes(pattern or ())[:length].ljust(length, b"\x00")
    return b""


def encode_chat(chat, codec):
    text, colour, effect, pattern = chat
    buf = JagBuf(capacity=96)
    buf.p2_alt1(((colour & 0xFF) << 8) | (effect & 0xFF))
    buf.p1_alt3(0)
    buf.p1_alt2(0)
    huffman = codec.encode(text)
    buf.p1_alt3(len(huffman))
    buf.pdata_alt2(huffman[::-1])
    if 13 <= colour <= 20:
        buf.pdata(chat_pattern(colour, pattern))
    return buf.to_bytes()


def encode_sequence(pending):
    sequence, delay = pending
    return struct.pack(">HB", sequence & 0xFFFF, (-delay) & 0xFF)


def encode_temp_speed(speed):
    return bytes(((speed + 128) & 0xFF,))


def encode_appearance(appearance):
    buf = JagBuf(capacity=len(appearance) + 2)
    buf.p1(len(appearance))
    buf.pdata_alt2(appearance[::-1])
    return buf.to_bytes()


def encode_exact_move(move):
    dx1, dz1, dx2, dz2, delay1, delay2, direction = move
    buf = JagBuf(capacity=10)
    buf.p1(dx1)
    buf.p1_alt3(dz1)
    buf.p1(dx2)
    buf.p1_alt3(dz2)
    buf.p2(delay1)
    buf.p2_alt3(delay2)
    buf.p2_alt3(direction & 0x7FF)
    return buf.to_bytes()


def assemble(blocks):
    """blocks: {flag_bit: data_bytes} → (content_flags, data) with the
    data concatenated in canonical block order."""
    flags = 0
    out = b''
    for bit in EXT_BLOCK_ORDER:
        data = blocks.get(bit)
        if data is not None:
            flags |= bit
            out += data
    return flags, out


def write_flags(buf, flag):
    """Insert continuation bits only when writing the final flags."""
    if flag & ~0xFF:
        flag |= EXT_SHORT
    if flag & ~0xFFFF:
        flag |= EXT_MEDIUM
    buf.p1(flag & 0xFF)
    if flag & EXT_SHORT:
        buf.p1((flag >> 8) & 0xFF)
    if flag & EXT_MEDIUM:
        buf.p1((flag >> 16) & 0xFF)


def build_appearance(player):
    """
    Build the raw (unwrapped) appearance data block.
    Format from PlayerAppearanceEncoder.kt + PlayerInfoClient.decodeAppearance.
    """
    ab = JagBuf(capacity=128)
    # Gender / body type (0=male, 1=female)
    ab.p1(player.gender)
    # Skull icon (-1 = none, written as signed byte 0xFF)
    ab.p1(0xFF)
    # Overhead icon (-1 = none) — prayer headicon: 0=melee,
    # 1=missiles, 2=magic, 3=retribution, 4=smite, 5=redemption
    ab.p1(0xFF if player.overhead_icon is None
          else player.overhead_icon & 0xFF)

    if player.npc_transformation is not None:
        ab.p2(0xffff)
        ab.p2(player.npc_transformation.id)
    else:
        _write_equipment(player, ab)

    # --- Colours (5) ---
    for color in player.colors:
        ab.p1(color)

    # --- Base animation set (7 × u16) ---
    for anim in player.render_animations():
        ab.p2(anim)

    # --- Name (null-terminated) ---
    ab.pjstr(player.username)

    # --- Combat level ---
    ab.p1(player.combat_level & 0xFF)

    # --- Skill level (total level) ---
    ab.p2(0)

    # --- Hidden ---
    ab.p1(0)

    # --- ObjType customisation flag (0 = none) ---
    ab.p2(0)

    # --- Name extras (3 empty strings) ---
    ab.pjstr("")
    ab.pjstr("")
    ab.pjstr("")

    # --- Pronoun (0=male) ---
    ab.p1(0)

    return ab.to_bytes()


def _write_equipment(player, ab):
    # --- Equipment slots (12) ---
    # rsprot PlayerAppearanceEncoder pEquipment, per wearpos 0-11:
    #   hidden by a worn item's wearpos2/3 → p1(0)
    #   worn obj                           → p2(obj + 0x800)
    #   identkit slot                      → p2(kit + 0x100)
    #   else                               → p1(0)
    for wearpos in range(12):
        if wearpos in player.hidden_wearpos:
            ab.p1(0)
            continue
        worn = player.worn_objs[wearpos]
        if worn is not None:
            ab.p2((worn + 0x800) & 0xFFFF)
            continue
        slot = player.IDENTKIT_SLOT_LIST[wearpos]
        if slot == -1 or player.kits[slot] < 0:
            ab.p1(0)
        else:
            ab.p2(player.kits[slot] + 0x100)

    # --- IdentKit slots (12) — second pass, same format ---
    for wearpos in range(12):
        slot = player.IDENTKIT_SLOT_LIST[wearpos]
        if slot == -1 or player.kits[slot] < 0:
            ab.p1(0)
        else:
            ab.p2(player.kits[slot] + 0x100)


def pending_blocks(player, appearance):
    """One-shot effects and dirty appearance shared by local and remote updates."""
    blocks = {}
    if player.pending_hitsplats:
        blocks[EXT_HITMARKS] = player_hitmarks(player.pending_hitsplats)
    if player.pending_headbar is not None:
        blocks[EXT_HEADBARS] = player_headbar(player.pending_headbar)
    if player.pending_seq is not None:
        blocks[EXT_SEQUENCE] = encode_sequence(player.pending_seq)
    if player.pending_temp_move_speed >= 0:
        blocks[EXT_TEMP_SPEED] = encode_temp_speed(player.pending_temp_move_speed)
    if player.pending_exact_move is not None:
        blocks[EXT_EXACT_MOVE] = encode_exact_move(player.pending_exact_move)
    if player.pending_chat is not None and player.huffman is not None:
        blocks[EXT_CHAT] = encode_chat(player.pending_chat, player.huffman)
    if player.needs_appearance:
        blocks[EXT_APPEARANCE] = encode_appearance(appearance)
    return blocks


def local_update(player, appearance):
    blocks = pending_blocks(player, appearance)
    if player.pending_move_speed >= 0:
        blocks[EXT_MOVE_SPEED] = encode_move_speed(player.pending_move_speed)
    if player.pending_face_entity is not None:
        blocks[EXT_FACE] = encode_face(player.pending_face_entity)
    elif player.pending_face_angle is not None:
        blocks[EXT_FACE] = encode_face_angle(player.pending_face_angle, instant=False)
    return assemble(blocks)
