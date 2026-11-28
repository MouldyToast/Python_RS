"""
npc_info.py — NPC_INFO_SMALL_V5 / NPC_INFO_LARGE_V5 payload encoder.

Every format detail below is transcribed from rsprot osrs-239 source
(NOT from memory):

  NpcInfo.kt compute():
      [bit access]
        high-resolution block
        low-resolution block
        if extended-info pending: pBits(16, 0xFFFF) terminator
      [byte access]
        extended-info blocks, one per flagged NPC, in flag order

  High-resolution block (NpcInfo.processHighResolution + NpcAvatar):
      pBits(8, count)                       count of currently-tracked NPCs
      per NPC, in the exact order the client tracks them:
        remove          : pBits(1,1) pBits(2,3)
        no update       : pBits(1,0)
        extended only   : pBits(1,1) pBits(2,0)
        walk            : pBits(1,1) pBits(2,1) pBits(3,dir) pBits(1,ext)
        crawl           : pBits(1,1) pBits(2,2) pBits(1,0) pBits(3,dir) pBits(1,ext)
        run             : pBits(1,1) pBits(2,2) pBits(1,1) pBits(3,d1) pBits(3,d2) pBits(1,ext)

  Low-resolution add (DesktopLowResolutionChangeEncoder):
      pBits(16, index)
      pBits(1, hasSpawnCycle)  [pBits(32, spawnCycle)]   — we always send 0
      pBits(1, extendedInfo)
      pBits(6|8, deltaX)        6 bits for SMALL (±32/31), 8 for LARGE
      pBits(3, direction)       initial facing (6 = south / angle 0)
      pBits(6|8, deltaZ)
      pBits(1, jump)            1 for fresh spawns
      pBits(14, npc type id)    RSProtFlags.npcInfoBitCount = 14

  Extended info (NpcAvatarExtendedInfoDesktopWriter, 239 desktop wire
  flags — these differ from rsprot's internal constants):
      flag p1; if flag&0x40: p1(flag>>8); if &0x800: p1(>>16); if &0x200000: p1(>>24)
      blocks in writer order — of the ones we support:
        SEQUENCE = 0x80  : p2(seq id, 0xFFFF resets) + p1Alt2(delay)
        SAY      = 0x2   : pjstr(text)
      (SEQUENCE is written before SAY in the writer order.)

  Client behaviour reference: rsprot's own test decoder NpcInfoClient.kt.
  test_npc_info.py ports that decoder to Python and round-trips this
  encoder against it.

Small vs large: the packet variant only changes the add-block delta width.
With renders capped at 15 tiles all deltas fit small; the encoder still
auto-promotes to LARGE if any delta exceeds ±31.

Per-player state: the client rebuilds its NPC slot list from the order the
server serves each tick (kept NPCs in order, adds appended). NpcInfoState
mirrors exactly that list; it must never be reordered independently.
"""

import logging

from net.protocol_defs_r239 import JagBuf, ServerProt
from engine.game.npc_world import MOVE_WALK

logger = logging.getLogger("rsprox.npcinfo")

# 239 desktop wire flags (NpcAvatarExtendedInfoDesktopWriter companion)
EXT_SAY = 0x2
EXT_SEQUENCE = 0x80
EXT_EXTENDED_SHORT = 0x40
EXT_EXTENDED_MEDIUM = 0x800
EXT_EXTENDED_INT = 0x200_000
# combat blocks (rev-239 NpcAvatarExtendedInfoDesktopWriter):
EXT_HITMARKS = 0x80_000         # hitsplats — 3rd flag byte
EXT_HEADBARS = 0x1_000_000      # health bar — 4th flag byte (needs INT)
EXT_FACING = 0x8                # face pathing entity — 1st flag byte
EXT_OPS = 0x1_000               # visible ops bitmask — 2nd flag byte

MAX_HIGH_RES = 250          # client updatedNpcSlot cap; count field is 8 bits
RENDER_DISTANCE = 30


class NpcInfoState:
    """Per-player NPC tracking state. Create one per session at login."""

    def __init__(self, render_distance=RENDER_DISTANCE):
        self.high_res = []          # [npc_index] in client slot order
        self.render_distance = render_distance

    def reset(self):
        """After REBUILD teleports etc. — next packet re-adds everything."""
        self.high_res = []

    # ------------------------------------------------------------------
    def encode_tick(self, player_x, player_z, player_level, npc_world):
        """Build this player's NPC info payload for the current tick.

        Returns (payload_bytes, server_prot) where server_prot is
        NPC_INFO_SMALL_V5 or NPC_INFO_LARGE_V5.
        """
        rd = self.render_distance
        in_range = npc_world.npcs_in_range(player_x, player_z,
                                           player_level, rd)
        in_range_ids = {n.index for n in in_range}

        # --- decide adds & removals -----------------------------------
        kept, removals = [], set()
        for idx in self.high_res:
            npc = npc_world.get(idx)
            if npc is None or idx not in in_range_ids:
                removals.add(idx)
            else:
                kept.append(idx)

        adds = []
        budget = MAX_HIGH_RES - len(kept)
        for npc in in_range:
            if budget <= 0:
                break
            if npc.index not in self.high_res:
                adds.append(npc)
                budget -= 1

        # LARGE only needed if an add delta falls outside 6-bit range
        large = any(
            not (-32 <= (n.cur_x - player_x) <= 31)
            or not (-32 <= (n.cur_z - player_z) <= 31)
            for n in adds
        )
        delta_bits = 8 if large else 6
        delta_mask = 0xFF if large else 0x3F

        buf = JagBuf(capacity=64 + 8 * (len(self.high_res) + len(adds)))
        buf.init_bit_access()

        ext_queue = []   # NPCs whose byte blocks follow, in flag order

        # --- high resolution block -------------------------------------
        buf.p_bits(8, len(self.high_res))
        for idx in self.high_res:
            if idx in removals:
                buf.p_bits(1, 1)
                buf.p_bits(2, 3)
                continue
            npc = npc_world.get(idx)
            ext = npc.has_extended_info()
            if npc.moved == MOVE_WALK:
                buf.p_bits(1, 1)
                buf.p_bits(2, 1)
                buf.p_bits(3, npc.move_dir)
                buf.p_bits(1, 1 if ext else 0)
            elif ext:
                buf.p_bits(1, 1)
                buf.p_bits(2, 0)
            else:
                buf.p_bits(1, 0)
            if ext:
                ext_queue.append(npc)
        self.high_res = kept

        # --- low resolution adds ----------------------------------------
        for npc in adds:
            ext = npc.has_extended_info()
            buf.p_bits(16, npc.index)
            buf.p_bits(1, 0)                      # no spawn cycle
            buf.p_bits(1, 1 if ext else 0)
            buf.p_bits(delta_bits, (npc.cur_x - player_x) & delta_mask)
            buf.p_bits(3, npc.last_direction)   # true facing on first-add
                                                # (last walk step, or spawn
                                                # default south)
            buf.p_bits(delta_bits, (npc.cur_z - player_z) & delta_mask)
            buf.p_bits(1, 1)                      # jump on spawn
            buf.p_bits(14, npc.type_id & 0x3FFF)
            self.high_res.append(npc.index)
            if ext:
                ext_queue.append(npc)

        if ext_queue:
            buf.p_bits(16, 0xFFFF)                # low-res terminator
        buf.finish_bit_access()

        # --- extended info byte blocks ----------------------------------
        for npc in ext_queue:
            self._p_extended(buf, npc)

        prot = (ServerProt.NPC_INFO_LARGE_V5 if large
                else ServerProt.NPC_INFO_SMALL_V5)
        return buf.to_bytes(), prot

    # ------------------------------------------------------------------
    @staticmethod
    def _p_extended(buf, npc):
        flag = 0
        if npc.visible_ops is not None:
            flag |= EXT_OPS
        if npc.hitsplats:
            flag |= EXT_HITMARKS
        if npc.headbar is not None:
            flag |= EXT_HEADBARS
        if npc.anim_id is not None:
            flag |= EXT_SEQUENCE
        if npc.say_text is not None:
            flag |= EXT_SAY
        if npc.face_index is not None:
            flag |= EXT_FACING
        if flag & ~0xFF:
            flag |= EXT_EXTENDED_SHORT
        if flag & ~0xFFFF:
            flag |= EXT_EXTENDED_MEDIUM
        if flag & ~0xFFFFFF:
            flag |= EXT_EXTENDED_INT

        buf.p1(flag & 0xFF)
        if flag & EXT_EXTENDED_SHORT:
            buf.p1((flag >> 8) & 0xFF)
        if flag & EXT_EXTENDED_MEDIUM:
            buf.p1((flag >> 16) & 0xFF)
        if flag & EXT_EXTENDED_INT:
            buf.p1((flag >> 24) & 0xFF)

        # writer order (rev-239 NpcAvatarExtendedInfoDesktopWriter):
        # OPS → HITMARKS → HEADBARS → SEQUENCE → SAY → FACING
        if flag & EXT_OPS:
            # NpcVisibleOpsEncoder: p1Alt2(ops) — 5-bit bitmask
            buf.p1_alt2(npc.visible_ops & 0x1F)
        if flag & EXT_HITMARKS:
            # NpcHitmarkEncoder: p1Alt1(count); per hit
            # pSmart1or2(type) + pSmart1or2(value) + pSmart1or2(delay)
            # + pSmart1or2(limit). limit = max hitmarks renderable at
            # once (rsprot HitMark default 4). type 0x7FFF = skip.
            buf.p1_alt1(len(npc.hitsplats) & 0xFF)
            for h_type, h_value, h_delay in npc.hitsplats:
                buf.p_smart_1or2(h_type)
                buf.p_smart_1or2(h_value)
                buf.p_smart_1or2(h_delay)
                buf.p_smart_1or2(4)
        if flag & EXT_HEADBARS:
            # NpcHeadbarEncoder: p1Alt2(count); per bar pSmart1or2(type)
            # + pSmart1or2(endTime); if endTime != 0x7FFF: pSmart1or2(
            # startTime) + p1Alt1(startFill); if endTime > 0: p1Alt3(
            # endFill). Static bar: endTime = 0 → NO endFill byte.
            bar_type, fill = npc.headbar
            buf.p1_alt2(1)
            buf.p_smart_1or2(bar_type)
            buf.p_smart_1or2(0)          # endTime 0 = static bar
            buf.p_smart_1or2(0)          # startTime 0 = show now
            buf.p1_alt1(fill & 0xFF)     # 0..30 segments (hp*30//maxhp)
        if flag & EXT_SEQUENCE:
            buf.p2(npc.anim_id & 0xFFFF)
            buf.p1_alt2(npc.anim_delay & 0xFF)
        if flag & EXT_SAY:
            buf.pjstr(npc.say_text)
        if flag & EXT_FACING:
            # NpcFaceEncoder: p1Alt1(flag) where flag = walkMode |
            # kind<<3 | instant<<6 (Face.kt). kind Entity(0) body:
            # pSmart1or2(entityType) + pSmart2or4null(index) +
            # pSmart1or2(fallbackAngle); kind Reset(3): no body.
            # Our NPCs only ever face the PLAYER -> entityType
            # Player = 2. FACING is written LAST (rev-239
            # NpcAvatarExtendedInfoDesktopWriter block order).
            if npc.face_index < 0:
                buf.p1_alt1(3 << 3)             # kind Reset(3)
            else:
                buf.p1_alt1(0)                  # Entity(0), walkMode 0
                buf.p_smart_1or2(2)             # EntityType.Player = 2
                buf.p_smart_2or4_null(npc.face_index)
                buf.p_smart_1or2(0)             # fallback angle


def encode_npc_info_for(session, npc_world,
                        at_x=None, at_z=None, at_level=None):
    """Convenience for game_server: returns (payload, prot) for a session.

    Falls back to the empty small packet when the session has no state yet.

    at_x/at_z/at_level: optional selection/encode anchor overriding the
    session's cur position — the ROOT-relative presence. While the player
    rides a world entity their cur coords are entity-world values; the
    root NPC selection and add-delta base must anchor at the entity's
    root position instead (capture boarding.txt tick 18: crew_woman3
    at 16 tiles from the boat root is del'd — the real game selects from
    the boat root with the same render distance). The anchor MUST equal
    the coords sent in NPC_UPDATE_ORIGIN: the client reconstructs adds
    as build_area + origin + delta, so a mismatched base displaces every
    added NPC by the disagreement.
    """
    state = getattr(session, "npc_info_state", None)
    if state is None or npc_world is None:
        buf = JagBuf(capacity=8)
        buf.init_bit_access()
        buf.p_bits(8, 0)
        buf.finish_bit_access()
        return buf.to_bytes(), ServerProt.NPC_INFO_SMALL_V5
    return state.encode_tick(
        at_x if at_x is not None else session.cur_x,
        at_z if at_z is not None else session.cur_z,
        at_level if at_level is not None else session.cur_level,
        npc_world)


def encode_npc_info_we_add(npc_index, type_id, local_x, local_z,
                           direction=6, jump=True):
    """NPC_INFO_LARGE_V5 payload adding ONE npc in a WORLD ENTITY
    context section (client-only add — no server-side NPC).

    Decode chain (rsprox osrs-239, verified this sitting):
    SET_NPC_UPDATE_ORIGIN in the entity section is (0x00, 0x00) and the
    fresh entity world's baseX/baseZ are 0 (origin decodes BEFORE the
    REBUILD), so the client's npc base coord is (0, 0) at the level set
    by SET_ACTIVE_WORLD(entity, level). Add deltas are therefore the
    npc's ENTITY-LOCAL coords directly — (3, 3) for the raft HP NPC —
    and the level rides the active world, not this payload.

    LARGE (8-bit signed deltas) because entity-local coords reach 63 in
    an 8x8-zone subscene, past SMALL's +31; also matches the capture.

    hasSpawnCycle is 0: the real game sends creationcycle=map_clock but
    rsprot documents spawnCycle as C++-client-only; RuneLite ignores it.
    direction 6 = jag angle 0 = south (capture spawnangle). jump=1 on
    fresh spawns per rsprot's low-resolution change encoder.
    """
    buf = JagBuf(capacity=16)
    buf.init_bit_access()
    buf.p_bits(8, 0)                     # high-res count: none tracked
    buf.p_bits(16, npc_index)
    buf.p_bits(1, 0)                     # no spawn cycle
    buf.p_bits(1, 0)                     # no extended info
    buf.p_bits(8, local_x & 0xFF)        # deltaX from base (0,0)
    buf.p_bits(3, direction)
    buf.p_bits(8, local_z & 0xFF)        # deltaZ from base (0,0)
    buf.p_bits(1, 1 if jump else 0)
    buf.p_bits(14, type_id & 0x3FFF)
    buf.finish_bit_access()
    return buf.to_bytes()
