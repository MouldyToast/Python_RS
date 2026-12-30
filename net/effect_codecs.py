"""Revision 243 audiovisual and camera packets. Callers select recipients."""
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ServerProt


def coord_packed(level, x, z):
    return ((level & 0x3) << 28) | ((x & 0x3FFF) << 14) | (z & 0x3FFF)


def synth_sound(synth_id, loops=1, delay=0):
    buf = JagBuf(capacity=5)
    buf.p2(synth_id & 0xFFFF)
    buf.p1(loops & 0xFF)
    buf.p2(delay & 0xFFFF)
    return ServerProt.SYNTH_SOUND, buf.to_bytes()


def projectile(projectile):
    buf = JagBuf(capacity=27)
    buf.p4_alt1(coord_packed(*projectile.end_coord))
    buf.p4(coord_packed(*projectile.start_coord))
    buf.p1_alt1(projectile.angle & 0xFF)
    buf.p3_alt2(projectile.target_index & 0xFFFFFF)
    buf.p2(projectile.start_time & 0xFFFF)
    buf.p2_alt3(projectile.spotanim & 0xFFFF)
    buf.p2_alt3(projectile.start_height & 0xFFFF)
    buf.p3_alt1(projectile.source_index & 0xFFFFFF)
    buf.p2_alt3(projectile.end_time & 0xFFFF)
    buf.p2_alt3(projectile.end_height & 0xFFFF)
    buf.p2_alt2(projectile.progress & 0xFFFF)
    return ServerProt.PROJANIM_SPECIFIC_V5, buf.to_bytes()


def map_anim(spot_id, bx, bz, height, delay):
    packed = (((bx & 0xF8) << 16) | ((bz & 0xF8) << 8)
              | ((bx & 7) << 4) | (bz & 7))
    buf = JagBuf(capacity=8)
    buf.p3_alt3(packed & 0xFFFFFF)
    buf.p1(height & 0xFF)
    buf.p2(delay & 0xFFFF)
    buf.p2_alt3(spot_id & 0xFFFF)
    return ServerProt.MAP_ANIM_SPECIFIC, buf.to_bytes()


def npc_spot(npc_index, spot_id, height, delay, slot):
    buf = JagBuf(capacity=9)
    buf.p2_alt3(npc_index & 0xFFFF)
    buf.p4(((height & 0xFFFF) << 16) | (delay & 0xFFFF))
    buf.p2(spot_id & 0xFFFF)
    buf.p1_alt3(slot & 0xFF)
    return ServerProt.NPC_SPOTANIM_SPECIFIC_V2, buf.to_bytes()


def player_spot(player_index, spot_id, height, delay, slot):
    buf = JagBuf(capacity=9)
    buf.p1_alt3(slot & 0xFF)
    buf.p2_alt1(spot_id & 0xFFFF)
    buf.p4_alt3(((height & 0xFFFF) << 16) | (delay & 0xFFFF))
    buf.p2_alt1(player_index & 0xFFFF)
    return ServerProt.PLAYER_SPOTANIM_SPECIFIC_V2, buf.to_bytes()


def camera_move(x, z, height, rate, rate2, height_relative):
    buf = JagBuf(capacity=9)
    buf.p1_alt2(rate)
    buf.p1_alt2(rate2)
    buf.p1_alt1(1 if height_relative else 0)
    buf.p2_alt1(x)
    buf.p2_alt1(height)
    buf.p2_alt2(z)
    return ServerProt.CAM_MOVETO_V3, buf.to_bytes()


def camera_look(x, z, height, rate, rate2, height_relative):
    buf = JagBuf(capacity=9)
    buf.p2(z)
    buf.p2(x)
    buf.p2(height)
    buf.p1(rate2)
    buf.p1_alt1(rate)
    buf.p1_alt1(1 if height_relative else 0)
    return ServerProt.CAM_LOOKAT_V3, buf.to_bytes()


def camera_shake_reset(axis):
    b = JagBuf(capacity=4)
    b.p1(axis)
    b.p1(0)
    b.p1(0)
    b.p1(0)
    return ServerProt.CAM_SHAKE, b.to_bytes()


def camera_unlock(unlock):
    buf = JagBuf(capacity=1)
    buf.p1_alt2(int(unlock))
    return ServerProt.CAM_UNLOCK, buf.to_bytes()


def camera_target(index, *, world_entity=False):
    """Revision 243 actor target. RsProt calls opcode 93 CamTargetV3."""
    buf = JagBuf(capacity=5)
    buf.p1_alt2(2 if world_entity else 0)
    buf.p4_alt1(index)
    return ServerProt.CAM_TARGET_V4, buf.to_bytes()


def camera_reset():
    return ServerProt.CAM_RESET, b""


def midi_song(midi_id, fade_out_delay=0, fade_out_speed=0,
              fade_in_delay=0, fade_in_speed=0):
    """Build the revision 243 MIDI_SONG_V2 payload."""
    b = JagBuf(capacity=10)
    b.p2_alt1(midi_id & 0xFFFF)
    b.p2_alt3(fade_out_speed & 0xFFFF)
    b.p2_alt3(fade_in_delay & 0xFFFF)
    b.p2_alt3(fade_in_speed & 0xFFFF)
    b.p2_alt2(fade_out_delay & 0xFFFF)
    return ServerProt.MIDI_SONG_V2, b.to_bytes()


def midi_stop(fade_out_delay=0, fade_out_speed=20):
    """Build the revision 243 MIDI_SONG_STOP payload."""
    b = JagBuf(capacity=4)
    b.p2_alt1(fade_out_speed & 0xFFFF)
    b.p2_alt3(fade_out_delay & 0xFFFF)
    return ServerProt.MIDI_SONG_STOP, b.to_bytes()


def midi_jingle(midi_id, length_ms=0):
    buf = JagBuf(capacity=5)
    buf.p3_alt3(length_ms)
    buf.p2_alt1(midi_id)
    return ServerProt.MIDI_JINGLE, buf.to_bytes()
