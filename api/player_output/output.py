"""
output.py - server->client output wire helpers.

[OR: api/player/output/*.kt] Created at S5 with the UPDATE_INV_FULL
encoder (UpdateInventory.kt slice) and the shared 3-line _send. S3
lands the rest: combat_core's send helpers (chunk A, verbatim) and
game_server's _build_* wire builders (G2, verbatim). combat_core's
duplicate _send was byte-identical and is retired into this one;
batch 1 (move #3) retired the commands.py and loc_world copies too.
"""

__all__ = [
    "_build_if_opensub",
    "_build_message_game",
    "_build_midi_song_stop",
    "_build_midi_song_v2",
    "_build_runclientscript",
    "_build_set_player_op",
    "_build_update_stat",
    "clear_map_flag",
    "_coord_packed",
    "_flush_varps",
    "_msg",
    "_play_npc_anim",
    "_play_player_anim",
    "_send",
    "_send_inv",
    "_send_inv_partial",
    "_send_inv_stop",
    "_send_npc_spotanim",
    "_send_player_spotanim",
    "_send_map_anim",
    "_send_proj_anim",
    "_synth_sound",
]

import logging

from net.packet_framing import JagBuf as _JagBuf
from api.player_output.interfaces import build_if_open_sub

logger = logging.getLogger("rsprox.output")


def _send(session, prot, payload, ctx):
    pkt = session.packet_writer.send_raw(prot, payload, context=ctx)
    session.writer.write(pkt)


def clear_map_flag(session):
    """Send SET_MAP_FLAG_V2 RESET - clears the minimap destination flag.

    Mirrors OpenRune clearMapFlag() → SetMapFlagV2.RESET.  The client
    manages its own minimap flag on click; only this server packet can
    clear or move it.  Wire: p4(-1) = CoordGrid.INVALID."""
    import struct
    from net.protocol_defs_r239 import ServerProt
    _send(session, ServerProt.SET_MAP_FLAG_V2,
          struct.pack('>i', -1), "SET_MAP_FLAG_V2 RESET")


def _send_inv(session, inv_id, slots, other=False):
    """UPDATE_INV_FULL (rev-239 UpdateInvFullEncoder.kt):
    p4(combinedId) + p2(invId) + p2(capacity) + per slot:
    p1Alt3(min(count,255)) [+ p4Alt3(count) if >=255] + p2Alt1(objId+1);
    empty slot = p1Alt3(0) + p2Alt1(0).

    combinedId high word controls client-side cache routing:
      0xFFFF → inv cache (inv_getobj)    — player-owned invs
      0xFFFE → invother cache (invother_getobj) — shared/server invs
    """
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=8 + len(slots) * 7)
    # combinedId < -70000 routes to invother cache (rsprot mirrored flag).
    # Own invs: -(1234 + inv_id).  Other invs: -(70001 + inv_id).
    combined = -(70001 + inv_id) if other else -(1234 + inv_id)
    buf.p4(combined)
    buf.p2(inv_id)
    buf.p2(len(slots))
    for slot in slots:
        if slot is None:
            buf.p1_alt3(0)
            buf.p2_alt1(0)
            continue
        obj_id, count = slot
        buf.p1_alt3(min(count, 255))
        if count >= 255:
            buf.p4_alt3(count)
        buf.p2_alt1((obj_id + 1) & 0xFFFF)
    _send(session, ServerProt.UPDATE_INV_FULL, buf.to_bytes(),
          f"UPDATE_INV_FULL(inv={inv_id})")


def _send_inv_partial(session, inv_id, inv, slots, other=False):
    """UPDATE_INV_PARTIAL (rev-239 UpdateInvPartialEncoder.kt):
    p4(combinedId) + p2(invId) + per slot in `slots`:
    pSmart1or2(slot) + p2(objId+1) + p1(min(count,255))
    [+ p4(count) if >=255];  empty slot = pSmart1or2(slot) + p2(0).

    NOT UPDATE_INV_FULL minus the untouched slots.  Field order is
    reversed (FULL is count-then-obj, PARTIAL is obj-then-count),
    there is no capacity field, and no field uses an alt encoding -
    rsprot marks the encoder @Consistent, which is what that means.
    """
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=8 + len(slots) * 9)
    combined = -(70001 + inv_id) if other else -(1234 + inv_id)
    buf.p4(combined)
    buf.p2(inv_id)
    for slot in slots:
        buf.p_smart_1or2(slot)
        entry = inv[slot]
        if entry is None:
            buf.p2(0)
            continue
        obj_id, count = entry
        buf.p2((obj_id + 1) & 0xFFFF)
        buf.p1(min(count, 255))
        if count >= 255:
            buf.p4(count)
    _send(session, ServerProt.UPDATE_INV_PARTIAL, buf.to_bytes(),
          f"UPDATE_INV_PARTIAL(inv={inv_id}, slots={len(slots)})")


def _send_inv_stop(session, inv_id):
    """UPDATE_INV_STOPTRANSMIT (rev-239 UpdateInvStopTransmitEncoder.kt):
    p2Alt2(invId), nothing else.  Fixed length 2.

    The client WIPES its cache of this inv on receipt (rsprot
    UpdateInvStopTransmit kdoc), so the next transmit for the container
    must be a full one.
    """
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=2)
    buf.p2_alt2(inv_id)
    _send(session, ServerProt.UPDATE_INV_STOPTRANSMIT, buf.to_bytes(),
          f"UPDATE_INV_STOPTRANSMIT(inv={inv_id})")


# ===========================================================================
# Send helpers moved verbatim from combat_core.py (S3 chunk A)
# ===========================================================================

def _msg(session, text):
    """Send a chatbox line, split into multiple MESSAGE_GAME packets if
    long. MESSAGE_GAME is VAR_BYTE (1-byte length prefix, max 255B
    payload) - a longer payload wraps the prefix and permanently
    desyncs the client's packet stream. Payload overhead is ~3 bytes
    (type smart + hasName + null terminator), so chunks of 200 chars
    leave comfortable headroom.

    Canonical chunking body, moved here from api/cheat/commands.py
    (batch 1, move #2) - commands.py re-exports it for its five
    importers."""
    from net.protocol_defs_r239 import ServerProt
    text = str(text)
    chunks = []
    while len(text) > 200:
        cut = text.rfind(" ", 100, 200)     # prefer a word boundary
        if cut == -1:
            cut = 200
        chunks.append(text[:cut])
        text = text[cut:].lstrip()
    chunks.append(text)
    for chunk in chunks:
        _send(session, ServerProt.MESSAGE_GAME,
              _build_message_game(chunk), "MESSAGE_GAME")


def _synth_sound(session, synth_id, loops=1, delay=0):
    """SYNTH_SOUND (opcode 77, 5B) - rsprot SynthSoundEncoder."""
    if synth_id is None:
        return
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=5)
    buf.p2(synth_id & 0xFFFF)
    buf.p1(loops & 0xFF)
    buf.p2(delay & 0xFFFF)
    _send(session, ServerProt.SYNTH_SOUND, buf.to_bytes(),
          f"SYNTH_SOUND({synth_id})")


def _flush_varps(session):
    for prot, payload, desc in session.varps.flush_changed():
        _send(session, prot, payload, desc)


def _coord_packed(level, x, z):
    """rsprot internal CoordGrid.packed: (level << 28) | (x << 14) | z."""
    return ((level & 0x3) << 28) | ((x & 0x3FFF) << 14) | (z & 0x3FFF)


# --- World-visible FX broadcast -------------------------------------
# The three *_SPECIFIC FX packets below (projectile, npc spotanim,
# player spotanim) are observer-agnostic: they carry entity indices
# and absolute packed coords, so the same payload renders on any
# client whose build area covers the scene. Historically they were
# written to the acting session only - which looked correct in
# solo+bot testing (bots have _Null writers; nothing ever watched
# from a second real client) but made every cast gfx, arrow, and
# spec effect invisible to other players. Player ANIMATIONS were
# never affected: they ride the GPI ext-info tick buffer
# (player_info._write_other_extended_info), which observers copy.

_SESSIONS = None   # game_server wires its live _players dict here at
                   # boot (same pattern as PlayerInfoState.huffman).


def _observers_of(x, z, level):
    """Sessions whose 104x104 build area contains (x, z) on `level`.

    Zone math mirrors player_zone_update_processor: build area = 13
    zones per axis, anchored 6 zones back from build_center. Returns
    () when the registry isn't wired (tests / early boot) - the FX
    senders fall back to the acting session alone.
    """
    if _SESSIONS is None:
        return ()
    zx, zz = x >> 3, z >> 3
    out = []
    for s in _SESSIONS.values():
        if not getattr(s, "fully_ready", False):
            continue
        if s.packet_writer is None or s.cur_level != level:
            continue
        ba_zx = (s.build_center_x >> 3) - 6
        ba_zz = (s.build_center_z >> 3) - 6
        if ba_zx <= zx < ba_zx + 13 and ba_zz <= zz < ba_zz + 13:
            out.append(s)
    return out


def _send_proj_anim(session, travel_spot, cfg, end_time,
                    src_index, src_x, src_z, dst_index, dst_x, dst_z,
                    level=0):
    """PROJANIM_SPECIFIC_V4 (opcode 48, 27B) - broadcast to every
    session in visual range of the launch tile. `session` is the
    acting/anchor session; delivery filters on ITS plane (callers do
    not reliably pass `level`, which only feeds the packed coords)."""
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    start_h, end_h, delay, angle, _adj, progress, _mult = cfg
    buf = JagBuf(capacity=27)
    buf.p2_alt2(delay & 0xFFFF)
    buf.p2_alt2(end_time & 0xFFFF)
    buf.p2_alt3(start_h & 0xFFFF)
    buf.p2_alt3(end_h & 0xFFFF)
    buf.p1_alt3(angle & 0xFF)
    buf.p4_alt1(_coord_packed(level, src_x, src_z))
    buf.p2_alt3(progress & 0xFFFF)
    buf.p2_alt1(travel_spot & 0xFFFF)
    buf.p4_alt1(_coord_packed(level, dst_x, dst_z))
    buf.p3_alt3(src_index & 0xFFFFFF)
    buf.p3(dst_index & 0xFFFFFF)
    payload = buf.to_bytes()
    for s in (_observers_of(src_x, src_z, session.cur_level)
              or (session,)):
        _send(s, ServerProt.PROJANIM_SPECIFIC_V4, payload,
              f"PROJANIM(spot {travel_spot})")


def _send_map_anim(session, spot_id, x, z, height=0, delay=0):
    """MAP_ANIM_SPECIFIC (opcode 90, 8B) - spotanim anchored on a TILE
    (telegrab catch, splash-on-ground, ...). Broadcast to every
    session whose build area contains the tile on the acting session's
    plane. Wire format from rsprot osrs-239 MapAnimSpecificEncoder:
    p1Alt2(height) + p2Alt2(id) + p3Alt2(coordInBuildAreaPacked) +
    p2Alt2(delay). The coord is BUILD-AREA-relative and therefore
    packed PER OBSERVER (CoordInBuildArea.packedMedium:
    (x&0xF8)<<16 | (z&0xF8)<<8 | (x&7)<<4 | (z&7)); the build-area
    origin is 6 zones back from build_center - the _observers_of
    contract."""
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    for s in (_observers_of(x, z, session.cur_level) or (session,)):
        bx = x - ((((s.build_center_x >> 3) - 6) << 3))
        bz = z - ((((s.build_center_z >> 3) - 6) << 3))
        if not (0 <= bx < 104 and 0 <= bz < 104):
            continue
        packed = (((bx & 0xF8) << 16) | ((bz & 0xF8) << 8)
                  | ((bx & 7) << 4) | (bz & 7))
        buf = JagBuf(capacity=8)
        buf.p1_alt2(height & 0xFF)
        buf.p2_alt2(spot_id & 0xFFFF)
        buf.p3_alt2(packed & 0xFFFFFF)
        buf.p2_alt2(delay & 0xFFFF)
        _send(s, ServerProt.MAP_ANIM_SPECIFIC, buf.to_bytes(),
              f"MAP_ANIM(spot {spot_id})")


def _send_npc_spotanim(session, npc_index, spot_id, height=0, delay=0,
                       slot=0):
    """NPC_SPOTANIM_SPECIFIC (opcode 101, 9B) - broadcast to every
    session in visual range, anchored on the acting session's tile
    (the NPC is within combat range of it at every call site).
    `slot` selects which of the client's 256 spotanim slots to write;
    two spotanims on different slots render simultaneously."""
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=9)
    buf.p1_alt1(slot & 0xFF)
    buf.p2(npc_index & 0xFFFF)
    buf.p2(spot_id & 0xFFFF)
    buf.p4_alt2(((height & 0xFFFF) << 16) | (delay & 0xFFFF))
    payload = buf.to_bytes()
    for s in (_observers_of(session.cur_x, session.cur_z,
                            session.cur_level)
              or (session,)):
        _send(s, ServerProt.NPC_SPOTANIM_SPECIFIC, payload,
              f"NPC_SPOTANIM({spot_id} npc {npc_index})")


def _send_player_spotanim(session, spot_id, height=0, delay=0, slot=0):
    """PLAYER_SPOTANIM_SPECIFIC (opcode 72, 9B) - spotanim ON
    `session`'s player, broadcast to every session in visual range.
    `slot` selects which of the client's 256 spotanim slots to write;
    two spotanims on different slots render simultaneously."""
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    buf = JagBuf(capacity=9)
    buf.p2_alt2(spot_id & 0xFFFF)
    buf.p4(((height & 0xFFFF) << 16) | (delay & 0xFFFF))
    buf.p1_alt3(slot & 0xFF)
    buf.p2(session.player_index & 0xFFFF)
    payload = buf.to_bytes()
    for s in (_observers_of(session.cur_x, session.cur_z,
                            session.cur_level)
              or (session,)):
        _send(s, ServerProt.PLAYER_SPOTANIM_SPECIFIC, payload,
              f"PLAYER_SPOTANIM({spot_id})")


def _play_player_anim(session, st, seq_id, prio, delay=0):
    """Set the player's animation for this tick.

    rsmod: last write wins - npcMain runs before playerMain, so
    the player's attack anim naturally overwrites any defend anim
    the NPC set earlier in the same tick.  The `prio` parameter is
    kept for the caller signature but no longer gates the call.
    """
    session.player_info_state.set_sequence(seq_id, delay)


def _play_npc_anim(st, npc, seq_id, prio, delay=0):
    """Same-tick anim arbitration for an NPC - rsmod
    PathingEntityCommon.anim: a higher-priority anim replaces a lower
    one, a lower one is dropped.

    INVARIANT: st.npc_anim_prio is SAME-TICK state and is cleared in
    PlayerPostTickProcess.clean_up_pending_updates, alongside the
    npc.anim_id it guards. Do not let the two drift apart - rsmod
    packs the priority into pendingSequence precisely so it cannot
    outlive its animation, and without the reset this dict silently
    becomes a permanent per-npc floor that locks out every lower
    priority (attack 2 permanently suppressing defend 1).

    Tie-break note (unchanged, documented deviation): this uses
    `prio >= stored`, so the LAST writer wins at equal priority; rsmod
    uses `otherPriority > priority`, so the FIRST writer wins. Only
    reachable when two anims of the same priority land in one tick
    (two hits landing on one NPC), so it is cosmetic - flagged rather
    than changed to keep this patch to the reset.
    """
    if prio >= st.npc_anim_prio.get(npc.index, 0):
        st.npc_anim_prio[npc.index] = prio
        npc.anim_id = seq_id
        npc.anim_delay = delay


# ===========================================================================
# Wire builders moved verbatim from game_server.py (S3 rider G2)
# ===========================================================================

def _build_if_opensub(sub_if_id, dest_if_id, dest_child_id, if_type=1, *, revision=239):
    """Build IF_OPENSUB payload - delegates to interfaces.build_if_open_sub."""
    return build_if_open_sub(sub_if_id, dest_if_id, dest_child_id, if_type, revision=revision)


def _build_update_stat(stat_id, current_level, xp, invisible_boost=0, *, revision=239):
    """Build UPDATE_STAT_V2 for the selected game revision."""
    buf = _JagBuf(capacity=7)
    if revision == 243:
        buf.p1_alt3(stat_id)
        buf.p4(xp)
        buf.p1_alt3(invisible_boost)
        buf.p1_alt2(current_level)
    else:
        buf.p1(invisible_boost)
        buf.p1(current_level)
        buf.p1_alt1(stat_id)
        buf.p4_alt2(xp)
    return buf.to_bytes()


def _build_set_player_op(slot, op_text, priority=False, *, revision=239):
    """Build SET_PLAYER_OP for the selected game revision."""
    buf = _JagBuf(capacity=64)
    if revision == 243:
        buf.p1_alt3(slot)
        buf.pjstr(op_text if op_text else "null")
        buf.p1_alt3(1 if priority else 0)
    else:
        buf.p1(1 if priority else 0)
        buf.p1_alt1(slot)
        buf.pjstr(op_text if op_text else "null")
    return buf.to_bytes()


def _build_runclientscript(script_id, *args):
    """Build RUNCLIENTSCRIPT payload (rev 239 wire format).

    Wire: pjstr(types_reversed) + args_reversed + p4(script_id)
    Types: 'i' for int, 's' for string.
    Args are written in REVERSE order.
    """
    # Build type string from args
    types_chars = []
    for a in args:
        if isinstance(a, str):
            types_chars.append('s')
        else:
            types_chars.append('i')
    type_str = ''.join(types_chars)

    buf = _JagBuf(capacity=256)
    buf.pjstr(type_str)
    # Args written in reverse order
    for a in reversed(args):
        if isinstance(a, str):
            buf.pjstr(a)
        else:
            buf.p4(a)
    buf.p4(script_id)
    return buf.to_bytes()


def _build_midi_song_v2(midi_id, fade_out_delay=0, fade_out_speed=0,
                        fade_in_delay=0, fade_in_speed=0):
    """MIDI_SONG_V2 (opcode 35, 10 bytes). Wire order from rsprot
    MidiSongV2Encoder: p2Alt1(fadeInDelay) p2(fadeOutDelay)
    p2Alt3(id) p2(fadeInSpeed) p2Alt3(fadeOutSpeed)."""
    b = _JagBuf(capacity=10)
    b.p2_alt1(fade_in_delay & 0xFFFF)
    b.p2(fade_out_delay & 0xFFFF)
    b.p2_alt3(midi_id & 0xFFFF)
    b.p2(fade_in_speed & 0xFFFF)
    b.p2_alt3(fade_out_speed & 0xFFFF)
    return b.to_bytes()


def _build_midi_song_stop(fade_out_delay=0, fade_out_speed=20):
    """MIDI_SONG_STOP (opcode 0, 4 bytes). Wire from rsprot
    MidiSongStopEncoder: p2Alt3(fadeOutDelay) p2Alt3(fadeOutSpeed)."""
    b = _JagBuf(capacity=4)
    b.p2_alt3(fade_out_delay & 0xFFFF)
    b.p2_alt3(fade_out_speed & 0xFFFF)
    return b.to_bytes()


def _build_message_game(msg, msg_type=0, name=None):
    """Build MESSAGE_GAME payload (rev 239 wire format).

    Wire: pSmart1or2(type) + p1(hasName) + [pjstr(name)] + pjstr(msg)
    """
    buf = _JagBuf(capacity=256)
    buf.p_smart_1or2(msg_type)
    if name:
        buf.p1(1)
        buf.pjstr(name)
    else:
        buf.p1(0)
    buf.pjstr(msg)
    return buf.to_bytes()
