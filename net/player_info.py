"""
PLAYER_INFO avatar state + per-tick packet orchestration.

Extracted verbatim from net/protocol_defs_r239.py (architecture audit
move #4). Two residents:

  PlayerInfoState    — per-observer PLAYER_INFO 4-pass bitstream
                       encoder AND the per-tick pending game state
                       (walk/run dirs, chat, seq, teleport, face,
                       combat hooks). rsprot ships PlayerInfo inside
                       the protocol library; accumulating pending_*
                       state here is the accepted rsprot avatar
                       pattern.
  build_tick_packets — the SET_ACTIVE_WORLD → NPC_ORIGIN →
                       PLAYER_INFO → NPC_INFO → TICK_END per-tick
                       packet sequence.

Companion: net/player_registry.py (rsprot
GlobalLowResolutionPositionRepository + PlayerInfoRepository port) —
the shared low-res position state PlayerInfoState.encode_tick() reads.

Source: protocol/osrs-239/ in https://github.com/blurite/rsprot
Licence: MIT (RSProt)
"""

import struct
import logging
import math as _math

from net.protocol_defs_r243 import ServerProt as ServerProt243, server_prot_for_revision
from net.packet_framing import JagBuf, PROTOCOL_CAPACITY, WAS_STATIONARY, IS_STATIONARY
from net.protocol_defs_r239 import ServerProt, encode_npc_info_empty
from net.rebuild_r243 import encode_rebuild_normal_v2

# Same logger name as protocol_defs_r239 — existing log filtering and
# grep habits over "rsprox.gameserver" keep seeing tick traffic.
logger = logging.getLogger("rsprox.gameserver")


# ===================================================================
#  PLAYER INFO STATE — 4-pass bitstream with cross-tick tracking
#  (algorithm is revision-independent)
# ===================================================================

class PlayerInfoState:
    """
    Tracks per-observer PLAYER_INFO state and encodes the 4-pass bitstream
    plus extended info (appearance, etc.) appended as byte data.

    Wire format (from PlayerInfoClient.kt):
      [4 byte-aligned bit passes]    — stationary/active flags per player
      [extended info byte blocks]    — flag + data for each flagged player

    Extended info flags (from PlayerAvatarExtendedInfoDesktopWriter.kt):
      0x20 = APPEARANCE — player model, name, animations
      0x08 = flag continuation to 2nd byte
      0x800 = flag continuation to 3rd byte
    """

    # identKitSlotList[wearpos] → identKit index, or -1 if no kit for that slot.
    # Source: Appearance.kt companion object
    IDENTKIT_SLOT_LIST = [-1, -1, -1, -1, 2, -1, 3, 5, 0, 4, 6, 1]

    # Default male identKit values: hair,beard,body,arms,gloves,legs,boots
    DEFAULT_IDENTKIT = [0, 10, 18, 26, 33, 36, 42]

    # Default base animations for a human player
    DEFAULT_ANIMS = [808, 823, 819, 820, 821, 822, 824]
    #                ready turn walk  back  left  right run

    def __init__(self, local_player_index, username="Player", registry=None):
        self.local_index = local_player_index
        self.stationary = bytearray(PROTOCOL_CAPACITY)
        self.tick_count = 0
        self.username = username
        self.combat_level = 3
        self.needs_appearance = True   # send on first tick
        self._extended_info_indices = []
        self.pending_walk_dir = -1     # -1 = no movement, 0-7 = walk direction
        self.pending_run_dir = -1      # -1 = no movement, 0-15 = run direction
        self.pending_move_speed = -1   # -1 = no change, 1 = walk, 2 = run
        self.pending_temp_move_speed = -1  # -1 = no override, 1 = walk, 2 = run
        self.pending_chat = None       # (text, colour, effect, pattern|None)
        self.pending_seq = None        # (seq_id, delay)
        self.pending_teleport = None   # (large: bool, dx, dz, dlevel)
        self.pending_exact_move = None # (dx1, dz1, dx2, dz2, d1cc,
                                       # d2cc, dir) — deltas relative
                                       # to the SYNCED (post-telejump)
                                       # coordinate; delays in 20ms
                                       # client cycles.
        self.bas_override = None       # {bas_slot: seq_id} merged over
                                       # resolve_bas in
                                       # _build_appearance (agility
                                       # balance walks); set via
                                       # set_bas_override so
                                       # needs_appearance flips.
        # combat (combat.py):
        self.pending_hitsplats = []    # [(hitmark_type, value, delay)]
        self.pending_headbar = None    # (headbar_type, fill 0..30)
        self.pending_face_entity = None
        self.active_face_entity = None     # persistent face-lock (survives clear_pending)
            # FACE_PATHINGENTITY (Session B): None = no block this tick,
            # -1 = reset (stop face-locking), >= 0 = NPC world slot to
            # face-lock onto. The lock persists client-side until reset.
        self.active_face_angle = 0     # persistent face angle (0-2047,
                                       # 0=S 512=W 1024=N 1536=E — rsprot
                                       # setFaceAngle convention). Updated
                                       # from walk/run direction; survives
                                       # clear_pending. Sent ONLY in the
                                       # persistent buffer so late joiners
                                       # see the true facing (rsprot
                                       # Face.syncAngle semantics).
        self.pending_face_square = None # (tx, tz, tw, tl) from set_face_square;
                                       # resolved to pending_face_angle in
                                       # prepare_tick when player is stationary
                                       # (mirrors PlayerFaceSquareProcessor).
        self.pending_face_angle = None  # integer 0-2047; one-shot Kind.Angle
        self._carry_face_angle = None   # angle that lost the FACE slot
                                        # to an entity un-face this tick;
                                        # replayed next tick
                                       # emission for the tick buffer.
        self.worn_objs = [None] * 12   # obj id per rendered wearpos 0-11
        self.hidden_wearpos = set()    # identkit slots hidden by worn
                                       # items' wearpos2/wearpos3
        self.overhead_icon = None      # prayer headicon id (0-5) or
                                       # None — written into the
                                       # appearance block; setters must
                                       # also set needs_appearance
                                       # (PrayerTabScript._set_overhead)

        # --- Multi-player state (rsprot PlayerInfo) ---
        self.registry = registry       # shared PlayerRegistry
        self._high_res_set = set()     # indices currently in our high-res
        self._high_res_set.add(local_player_index)
        # Pre-computed movement buffer: (opcode_bits, value_bits) or None
        # Built by prepare_tick(), consumed by other observers.
        self._high_res_movement = None
        # Cached appearance bytes — rebuilt when needs_appearance is True,
        # shared across all observers who need to render us.
        self._cached_appearance = None
        # Track which observed players have had their appearance sent.
        # index → True means we've successfully sent their appearance.
        self._appearance_synced = {}
        # Per-player coordinate tracking for movement encoding.
        # index → (x, z) at end of last tick (used to compute deltas).
        self._known_coords = {}

        # --- Pre-computed extended info buffers (rsprot precompute pattern) ---
        # Built once per tick by _compute_ext_info() in prepare_tick().
        # Observers copy raw bytes instead of re-reading pending_* state,
        # which eliminates consumed-before-read ordering bugs.
        # Flags stored here are CONTENT flags only — the _EXT_SHORT /
        # _EXT_MEDIUM continuation bits are structural and are computed
        # at write time by _write_flag_bytes().
        self._ext_tick_flags = 0        # one-shot effects active THIS tick
        self._ext_tick_data = b''
        self._ext_persistent_flags = 0  # full state a NEW observer needs
        self._ext_persistent_data = b''
        self._ext_first_add_flags = 0   # persistent + tick, block-deduped
        self._ext_first_add_data = b''

        # --- Diff tracking (OpenRune RspCycle known* pattern) ---
        # Last values actually emitted to observers. Persistent state is
        # only re-sent to existing observers when it changes.
        self._known_move_speed = -1     # -1 = never sent
        self._known_face_entity = None  # None = never sent; -1 = reset sent

    # HuffmanCodec used by the CHAT extended-info block. Set once at
    # server startup (game_server loads it from osrs-dumps/binary/huffman).
    # Class attribute — shared by every player's info state.
    huffman = None

    # (dx,dz) → 3-bit walk direction used by the client.
    # Source: PlayerInfoClient.kt getHighResolutionPlayerPosition, opcode 1
    _WALK_DIR = {
        (-1, -1): 0,   # SW
        ( 0, -1): 1,   # S
        ( 1, -1): 2,   # SE
        (-1,  0): 3,   # W
        ( 1,  0): 4,   # E
        (-1,  1): 5,   # NW
        ( 0,  1): 6,   # N
        ( 1,  1): 7,   # NE
    }

    # (dx,dz) → 4-bit run direction. At least one axis has |delta|=2.
    # Source: PlayerInfoClient.kt opcode 2, CellOpcodes.kt dualCellMovementOpcodes
    _RUN_DIR = {
        (-2, -2): 0,  (-1, -2): 1,  ( 0, -2): 2,  ( 1, -2): 3,  ( 2, -2): 4,
        (-2, -1): 5,                                               ( 2, -1): 6,
        (-2,  0): 7,                                               ( 2,  0): 8,
        (-2,  1): 9,                                               ( 2,  1): 10,
        (-2,  2): 11, (-1,  2): 12, ( 0,  2): 13, ( 1,  2): 14,  ( 2,  2): 15,
    }

    @staticmethod
    def _movement_angle(dx, dz):
        """Jagex face angle (0-2047) for a movement delta. Convention
        from rsprot setFaceAngle: 0=south, 512=west, 1024=north,
        1536=east (interpolated between). Exact for the 8 walk octants
        and for non-45° run deltas like (1,2)."""
        return round(_math.atan2(-dx, -dz) * 1024 / _math.pi) & 2047

    def set_walk(self, dx, dz):
        """Queue a 1-tile walk for the next encode_tick(). dx,dz each in {-1,0,1}."""
        d = self._WALK_DIR.get((dx, dz))
        if d is not None:
            self.pending_walk_dir = d
            self.active_face_angle = self._movement_angle(dx, dz)

    def set_run(self, dx, dz):
        """Queue a 2-tile run for the next encode_tick(). At least one of |dx|,|dz| must be 2."""
        d = self._RUN_DIR.get((dx, dz))
        if d is not None:
            self.pending_run_dir = d
            self.active_face_angle = self._movement_angle(dx, dz)

    def set_move_speed(self, speed):
        """Queue a persistent MOVE_SPEED update (sent as extended info).
        speed: 1 = walk, 2 = run.  Tells the client what interpolation
        rate to use for the character model between ticks."""
        self.pending_move_speed = speed

    def set_temp_move_speed(self, speed):
        """Queue a one-tick TEMP_MOVE_SPEED override (forceWalk etc.).
        speed: 1 = walk, 2 = run."""
        self.pending_temp_move_speed = speed

    def set_chat(self, text, colour=0, effect=0, pattern=None):
        """Queue a public-chat CHAT extended-info block (overhead text +
        chatbox line). colour/effect are the values from MESSAGE_PUBLIC;
        pattern is the raw colour-pattern bytes when colour is 13..20."""
        self.pending_chat = (text, colour, effect, pattern)

    def set_sequence(self, seq_id, delay=0):
        """Queue a SEQUENCE extended-info block — plays a player
        animation (emotes, skilling anims, ...). seq_id -1 clears."""
        self.pending_seq = (seq_id, delay)

    def set_face_entity(self, npc_index):
        """Queue a FACE (FacePathingEntity) extended-info block — the
        player model turns toward and tracks the NPC in world slot
        `npc_index` until reset with -1. (rsmod faces the target at
        OPNPC click time: api/net OpNpcHandler `player.faceNpc(npc)`.)"""
        self.pending_face_entity = npc_index
        # Invalidate the diff tracker: an explicit set_face_entity call
        # is a one-shot request (rsmod faceNpc at click time) and must
        # ALWAYS encode — the client drops its face-target on movement,
        # so suppressing a same-value re-face (e.g. casting at an NPC
        # you fought before) leaves the player never turning. The diff
        # check still dedupes the bare `pending_face_entity = -1`
        # cancel writes, which bypass this setter on purpose.
        self._known_face_entity = None
        # Track persistent state so late-joining observers can see it
        self.active_face_entity = npc_index if npc_index >= 0 else None

    def set_face_square(self, tx, tz, tw=1, tl=1):
        """Queue a FACE_SQUARE request — the player turns to face the
        centre of the target footprint when they stop moving.

        Mirrors OpenRune PathingEntity.faceLoc / faceSquare.  Stores
        the target coords+size; prepare_tick() resolves to an angle
        when the player is stationary (PlayerFaceSquareProcessor)."""
        self.pending_face_square = (tx, tz, tw, tl)

    def set_teleport(self, dx, dz, dlevel=0):
        """Queue a GPI teleport movement block (opcode 3) for the local
        player. Deltas are from the position ALREADY SENT to the client.
        Small form fits 5-bit two's-complement deltas (-16..15); larger
        moves use the 14-bit wrapped form (rsprot pSmallTeleport /
        pLargeTeleport). Takes priority over walk/run this tick."""
        large = not (-16 <= dx <= 15 and -16 <= dz <= 15)
        self.pending_teleport = (large, dx, dz, dlevel)

    def set_exact_move(self, dx1, dz1, dx2, dz2, delay1, delay2,
                       direction):
        """Queue an EXACT_MOVE extended-info block — the forced-move
        visual arc (agility obstacles, boss knockbacks).

        Deltas are relative to the coordinate the client is SYNCED to
        this tick (i.e. AFTER the accompanying telejump): the avatar
        renders at synced+delta1, holds until `delay1`, then arrives
        at synced+delta2 at `delay2`.  Delays are client cycles (20ms;
        1 game tick = 30cc).  direction 0-2047, 0=S 512=W 1024=N
        1536=E.  rsprot osrs-239 PlayerExactMoveEncoder / rsmod
        PathingEntityCommon.exactMove."""
        self.pending_exact_move = (dx1, dz1, dx2, dz2,
                                   delay1, delay2, direction)

    def set_bas_override(self, override):
        """Set/clear the BAS override map ({bas_slot: seq_id} or
        None).  Slots: 0=ready 1=turn 2=walk_f 3=walk_b 4=walk_l
        5=walk_r 6=run.  Flips needs_appearance so the new set goes
        out in the next appearance block (Zenyte RenderAnimation
        equivalent — agility balance obstacles)."""
        self.bas_override = override
        self.needs_appearance = True

    def prepare_tick(self):
        """Pre-compute this player's high-res movement buffer.

        Called once per tick BEFORE any observer's encode_tick().
        Other observers copy this buffer when encoding us in
        their high-res pass. Mirrors rsprot prepareBitcodes().
        """
        self._high_res_movement = None
        if self.pending_teleport is not None:
            large, dx, dz, dlevel = self.pending_teleport
            if large:
                # 2-bit opcode(3) + 1-bit large + 2-bit level + 14+14 coord = 33 bits
                val = (3 << 31) | (1 << 30) | ((dlevel & 0x3) << 28) | ((dx & 0x3FFF) << 14) | (dz & 0x3FFF)
                self._high_res_movement = (33, val)
            else:
                val = (3 << 10) | (0 << 9) | ((dlevel & 0x3) << 7) | ((dx & 0x1F) << 5) | (dz & 0x1F) # wrong
                # Actually build it bit by bit for clarity:
                self._high_res_movement = ('tp_small', dx, dz, dlevel)
        elif self.pending_run_dir >= 0:
            # 2-bit opcode(2) + 4-bit direction = 6 bits
            val = (2 << 4) | self.pending_run_dir
            self._high_res_movement = (6, val)
        elif self.pending_walk_dir >= 0:
            # 2-bit opcode(1) + 3-bit direction = 5 bits
            val = (1 << 3) | self.pending_walk_dir
            self._high_res_movement = (5, val)
        # Cache appearance if dirty
        if self.needs_appearance or self._cached_appearance is None:
            self._cached_appearance = self._build_appearance()
        # Angle carried from last tick (lost the FACE slot to a
        # legitimate un-face) — replay unless something newer is
        # pending this tick.
        if (self._carry_face_angle is not None
                and self.pending_face_angle is None
                and self.pending_face_square is None):
            self.pending_face_angle = self._carry_face_angle
        self._carry_face_angle = None
        # --- FaceSquare resolution (OpenRune PlayerFaceSquareProcessor) ---
        # Convert pending_face_square → pending_face_angle when the player
        # is stationary.  Entity face takes priority over angle face
        # (rsmod: lastFaceEntity != currentMapClock).
        if self.pending_face_square is not None:
            has_moved = (self.pending_walk_dir >= 0 or
                         self.pending_run_dir >= 0)
            if not has_moved:
                # Only a REAL pending entity face (>= 0) outranks an
                # angle face. A pending UN-face (-1 — the face-lock
                # reset the dispatcher sends on every loc click) must
                # not block it: -1 is "stop facing an entity", which
                # is exactly when an angle face should apply.
                if (self.pending_face_entity is None
                        or self.pending_face_entity < 0):
                    tx, tz, tw, tl = self.pending_face_square
                    px = getattr(self, '_cur_x', 0)
                    pz = getattr(self, '_cur_z', 0)
                    # rsmod Direction.angleBetween: doubled coords avoid
                    # floats for centre-of-footprint → centre-of-player.
                    dx = (tx * 2 + tw) - (px * 2 + 1)
                    dz = (tz * 2 + tl) - (pz * 2 + 1)
                    if dx != 0 or dz != 0:
                        self.pending_face_angle = self._movement_angle(dx, dz)
                self.pending_face_square = None
            # If still moving, keep pending_face_square for next tick.

        # Pre-compute the extended info byte buffers observers will copy.
        self._compute_ext_info()

    def encode_tick(self):
        self.tick_count += 1
        self._extended_info_indices = []
        buf = JagBuf(capacity=40000)
        high_res = sorted(self._high_res_set)
        low_res = [i for i in range(1, PROTOCOL_CAPACITY) if i not in self._high_res_set]

        # Each of the 4 passes must be individually byte-aligned.
        # The client creates a new BitBuf (toBitBuf().use {}) per pass,
        # and close() pads the writer to the next byte boundary.
        # Pass 1: high-res players that were NOT stationary last tick
        buf.init_bit_access()
        self._process_high_res(buf, high_res, skip_stationary=True)
        buf.finish_bit_access()

        # Pass 2: high-res players that WERE stationary last tick
        buf.init_bit_access()
        self._process_high_res(buf, high_res, skip_stationary=False)
        buf.finish_bit_access()

        # Pass 3: low-res players that WERE stationary last tick
        buf.init_bit_access()
        self._process_low_res(buf, low_res, skip_stationary=False)
        buf.finish_bit_access()

        # Pass 4: low-res players that were NOT stationary last tick
        buf.init_bit_access()
        self._process_low_res(buf, low_res, skip_stationary=True)
        buf.finish_bit_access()

        # Extended info blocks (byte data, AFTER all bit passes)
        self._write_extended_info(buf)

        for i in range(1, PROTOCOL_CAPACITY):
            self.stationary[i] = (self.stationary[i] >> 1) & 0xFF
        # NOTE: pending_* fields are NOT cleared here — other observers
        # read them during their encode_tick() later in Phase 2.
        # Call clear_pending() after ALL Phase 2 encoding is done.
        return buf.to_bytes()

    def clear_pending(self):
        """Clear one-shot state after ALL observers have encoded.
        Called once per tick after Phase 2 completes."""
        self.pending_walk_dir = -1
        self.pending_run_dir = -1
        self.pending_move_speed = -1
        self.pending_temp_move_speed = -1
        self.pending_chat = None
        self.pending_seq = None
        self.pending_teleport = None
        self.pending_exact_move = None
        self.pending_hitsplats = []
        self.pending_headbar = None
        self.pending_face_entity = None
        self.pending_face_angle = None
        self._high_res_movement = None
        self.needs_appearance = False
        # One-shot buffer is dead after this tick (OpenRune
        # cleanUpPendingUpdates). Persistent + first-add buffers survive
        # so a between-tick first-add still has valid appearance bytes.
        self._ext_tick_flags = 0
        self._ext_tick_data = b''

    # ----- Pre-computed extended info (built once per tick) -----

    def _enc_hitmarks(self):
        b = JagBuf(capacity=64)
        b.p1_alt3(len(self.pending_hitsplats) & 0xFF)
        for h_type, h_value, h_delay in self.pending_hitsplats:
            b.p_smart_1or2(h_type)
            b.p_smart_1or2(h_value)
            b.p_smart_1or2(h_delay)
            b.p_smart_1or2(4)
        return b.to_bytes()

    @staticmethod
    def _enc_face(face_target):
        b = JagBuf(capacity=8)
        if face_target is None or face_target < 0:
            b.p1_alt2(3 << 3)          # reset — stop face-locking
        else:
            b.p1_alt2(0)
            b.p_smart_1or2(1)
            b.p_smart_2or4_null(face_target)
            b.p_smart_1or2(0)
        return b.to_bytes()

    @staticmethod
    def _enc_face_angle(angle, instant=True):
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
        b.p1_alt2(flag)
        b.p_smart_1or2(angle)
        return b.to_bytes()

    @staticmethod
    def _enc_move_speed(speed):
        b = JagBuf(capacity=1)
        b.p1_alt2(speed)
        return b.to_bytes()

    def _enc_chat(self):
        text, colour, effect, pattern = self.pending_chat
        b = JagBuf(capacity=96)
        b.p2_alt2(((colour & 0xFF) << 8) | (effect & 0xFF))
        b.p1_alt2(0)                   # mod icon
        b.p1_alt1(0)                   # auto-typer
        huff = self.huffman.encode(text)
        b.p1_alt2(len(huff))
        for byt in reversed(huff):
            b.p1(byt)
        if pattern and 13 <= colour <= 20:
            for byt in pattern[:colour - 12]:
                b.p1_alt2(byt)
        return b.to_bytes()

    def _enc_headbar(self):
        bar_type, fill = self.pending_headbar
        b = JagBuf(capacity=8)
        b.p1_alt1(1)                   # count
        b.p_smart_1or2(bar_type)
        b.p_smart_1or2(0)              # start time
        b.p_smart_1or2(0)              # end time
        b.p1_alt1(fill & 0xFF)
        return b.to_bytes()

    def _enc_sequence(self):
        seq_id, seq_delay = self.pending_seq
        b = JagBuf(capacity=3)
        b.p2_alt2(seq_id & 0xFFFF)
        b.p1(seq_delay & 0xFF)
        return b.to_bytes()

    def _enc_temp_speed(self):
        b = JagBuf(capacity=1)
        b.p1(self.pending_temp_move_speed)
        return b.to_bytes()

    def _enc_appearance(self):
        app = self._cached_appearance
        b = JagBuf(capacity=len(app) + 2)
        b.p1_alt3(len(app))
        b.pdata_alt2(app)
        return b.to_bytes()

    def _enc_exact_move(self):
        """EXACT_MOVE payload — rsprot osrs-239
        PlayerExactMoveEncoder.kt (10 bytes)."""
        dx1, dz1, dx2, dz2, d1, d2, direction = self.pending_exact_move
        b = JagBuf(capacity=10)
        b.p1(dx1 & 0xFF)
        b.p1_alt1(dz1 & 0xFF)
        b.p1_alt2(dx2 & 0xFF)
        b.p1_alt3(dz2 & 0xFF)
        b.p2(d1 & 0xFFFF)
        b.p2_alt1(d2 & 0xFFFF)
        b.p2_alt3(direction & 0x7FF)
        return b.to_bytes()

    def _assemble_ext(self, blocks):
        """blocks: {flag_bit: data_bytes} → (content_flags, data) with the
        data concatenated in canonical block order."""
        flags = 0
        out = b''
        for bit in self._EXT_BLOCK_ORDER:
            data = blocks.get(bit)
            if data is not None:
                flags |= bit
                out += data
        return flags, out

    def _compute_ext_info(self):
        """Build the three observer-facing extended-info buffers.

        Mirrors OpenRune RspCycle.update() + rsprot's per-avatar
        precomputation: diff-track persistent state (face lock, move
        speed) against known* fields, encode each active block ONCE,
        then assemble:
          tick       — one-shot effects for existing observers
          persistent — full state a brand-new observer needs
          first_add  — persistent + tick, deduped at block level
        """
        tick = {}
        persist = {}

        # --- One-shot blocks (this tick only) ---
        if self.pending_hitsplats:
            tick[self._EXT_HITMARKS] = self._enc_hitmarks()
        if self.pending_headbar is not None:
            tick[self._EXT_HEADBARS] = self._enc_headbar()
        if self.pending_seq is not None:
            tick[self._EXT_SEQUENCE] = self._enc_sequence()
        if self.pending_temp_move_speed >= 0:
            tick[self._EXT_TEMP_SPEED] = self._enc_temp_speed()
        if self.pending_exact_move is not None:
            tick[self._EXT_EXACT_MOVE] = self._enc_exact_move()
        if self.pending_chat is not None and self.huffman is not None:
            tick[self._EXT_CHAT] = self._enc_chat()
        if self.needs_appearance:
            tick[self._EXT_APPEARANCE] = self._enc_appearance()

        # --- Diff-tracked persistent state (RspCycle known* pattern) ---
        if (self.pending_face_entity is not None
                and self.pending_face_entity != self._known_face_entity):
            tick[self._EXT_FACE] = self._enc_face(self.pending_face_entity)
            self._known_face_entity = self.pending_face_entity
        if self.pending_face_angle is not None:
            if self._EXT_FACE not in tick:
                tick[self._EXT_FACE] = self._enc_face_angle(
                    self.pending_face_angle, instant=False)
                self.active_face_angle = self.pending_face_angle
            else:
                # Slot went to a (legitimate) entity un-face this
                # tick — carry the angle so next tick's frame turns
                # the player.
                self._carry_face_angle = self.pending_face_angle
        if (self.pending_move_speed >= 0
                and self.pending_move_speed != self._known_move_speed):
            tick[self._EXT_MOVE_SPEED] = self._enc_move_speed(
                self.pending_move_speed)
            self._known_move_speed = self.pending_move_speed

        # --- Persistent buffer (what a first-add observer must get) ---
        persist[self._EXT_APPEARANCE] = self._enc_appearance()
        speed = self._known_move_speed
        if speed < 0:
            speed = 2 if getattr(self, '_running', False) else 1
        persist[self._EXT_MOVE_SPEED] = self._enc_move_speed(speed)
        if self.active_face_entity is not None:
            # Combat lock takes priority over walk-direction facing
            persist[self._EXT_FACE] = self._enc_face(self.active_face_entity)
        else:
            # rsprot Face.syncAngle semantics: new observers see the
            # entity at its true angle. NOT added to the tick buffer —
            # existing observers derive facing from movement bitcodes
            # client-side, so sending it every walk tick is redundant.
            persist[self._EXT_FACE] = self._enc_face_angle(
                self.active_face_angle)

        self._ext_tick_flags, self._ext_tick_data = self._assemble_ext(tick)
        self._ext_persistent_flags, self._ext_persistent_data = \
            self._assemble_ext(persist)
        # First-add = union; the tick version of a block wins so a new
        # observer never receives the same block twice in one payload.
        merged = dict(persist)
        merged.update(tick)
        self._ext_first_add_flags, self._ext_first_add_data = \
            self._assemble_ext(merged)

    def _process_high_res(self, buf, indices, skip_stationary):
        skips = -1
        for idx in indices:
            was = (self.stationary[idx] & WAS_STATIONARY) != 0
            if skip_stationary == was:
                continue

            if idx == self.local_index:
                # --- LOCAL PLAYER ---
                has_ext = (self.needs_appearance or
                           self.pending_move_speed >= 0 or
                           self.pending_temp_move_speed >= 0 or
                           self.pending_chat is not None or
                           self.pending_seq is not None or
                           bool(self.pending_hitsplats) or
                           self.pending_headbar is not None or
                           self.pending_face_entity is not None or
                           self.pending_face_angle is not None)
                has_walk = self.pending_walk_dir >= 0
                has_run = self.pending_run_dir >= 0
                has_tp = self.pending_teleport is not None

                if has_ext or has_walk or has_run or has_tp:
                    if skips > -1:
                        self._p_stationary(buf, skips)
                        skips = -1
                    buf.p_bits(1, 1)
                    buf.p_bits(1, 1 if has_ext else 0)
                    if has_ext:
                        self._extended_info_indices.append(idx)
                    if has_tp:
                        large, dx, dz, dlevel = self.pending_teleport
                        buf.p_bits(2, 3)
                        buf.p_bits(1, 1 if large else 0)
                        buf.p_bits(2, dlevel & 0x3)
                        if large:
                            buf.p_bits(14, dx & 0x3FFF)
                            buf.p_bits(14, dz & 0x3FFF)
                        else:
                            buf.p_bits(5, dx & 0x1F)
                            buf.p_bits(5, dz & 0x1F)
                    elif has_run:
                        buf.p_bits(2, 2)
                        buf.p_bits(4, self.pending_run_dir)
                    elif has_walk:
                        buf.p_bits(2, 1)
                        buf.p_bits(3, self.pending_walk_dir)
                    else:
                        buf.p_bits(2, 0)
                else:
                    skips += 1
                    self.stationary[idx] = self.stationary[idx] | IS_STATIONARY
            else:
                # --- OTHER PLAYER (rsprot processHighResolution) ---
                other = self.registry.get_info(idx) if self.registry else None
                if other is None:
                    # Player logged out — transition high→low
                    if skips > -1:
                        self._p_stationary(buf, skips)
                        skips = -1
                    self._p_high_to_low(buf, idx)
                    continue

                # Range check EVERY tick (rsprot shouldStayInHighResolution
                # — the stay criterion is the same visibility check as the
                # add path). Without this, a player who teleports out of
                # range stays in our high-res forever: no re-add ever
                # fires, so when we meet them again the client re-renders
                # their model with default facing (south) and stale
                # appearance sync. Demoting here makes the next encounter
                # a fresh low→high first-add carrying the persistent
                # buffer (appearance + move speed + face angle).
                if not self._should_add_to_high_res(other):
                    if skips > -1:
                        self._p_stationary(buf, skips)
                        skips = -1
                    self._p_high_to_low(buf, idx)
                    continue

                # Check: need extended info?  Pre-computed buffers
                # (built in the other player's prepare_tick) replace the
                # old multi-field inspection — new flags never require
                # touching this check again.
                has_ext = (not self._appearance_synced.get(idx, False)
                           or other._ext_tick_flags != 0)
                # Check: has movement?
                movement = other._high_res_movement

                if not has_ext and movement is None:
                    skips += 1
                    self.stationary[idx] = self.stationary[idx] | IS_STATIONARY
                else:
                    if skips > -1:
                        self._p_stationary(buf, skips)
                        skips = -1
                    buf.p_bits(1, 1)            # active
                    if has_ext:
                        self._extended_info_indices.append(idx)
                        buf.p_bits(1, 1)        # has extended info
                    else:
                        buf.p_bits(1, 0)
                    if movement is not None:
                        self._write_movement_bits(buf, movement)
                    else:
                        buf.p_bits(2, 0)        # no movement
        if skips > -1:
            self._p_stationary(buf, skips)

    def _write_movement_bits(self, buf, movement):
        """Write a pre-computed high-res movement buffer."""
        if isinstance(movement[0], str) and movement[0] == 'tp_small':
            _, dx, dz, dlevel = movement
            buf.p_bits(2, 3)
            buf.p_bits(1, 0)
            buf.p_bits(2, dlevel & 0x3)
            buf.p_bits(5, dx & 0x1F)
            buf.p_bits(5, dz & 0x1F)
        else:
            bit_count, val = movement
            buf.p_bits(bit_count, val)

    def _p_high_to_low(self, buf, index):
        """Transition another player from high-res to low-res.
        rsprot pHighToLowResChange."""
        self._high_res_set.discard(index)
        self._appearance_synced.pop(index, None)
        self._known_coords.pop(index, None)
        # opcode: active=1, ext=0, movement=0,0 = 4 bits
        buf.p_bits(1, 1)
        buf.p_bits(1, 0)
        buf.p_bits(2, 0)
        # low-res update bit
        low_buf = self.registry.get_low_res_buf(index) if self.registry else None
        if low_buf is not None:
            buf.p_bits(1, 1)
            bit_count, val = low_buf
            buf.p_bits(bit_count, val)
        else:
            buf.p_bits(1, 0)

    def _process_low_res(self, buf, indices, skip_stationary):
        skips = -1
        for idx in indices:
            was = (self.stationary[idx] & WAS_STATIONARY) != 0
            if skip_stationary == was:
                continue

            # Check if another player exists at this slot and is nearby
            other = self.registry.get_info(idx) if self.registry else None

            # Low-res movement buffer (coordinate changed even if not adding)
            low_buf = self.registry.get_low_res_buf(idx) if self.registry else None

            if other is None:
                # Slot empty — write low-res delta if it changed, else skip
                if low_buf is not None:
                    if skips > -1:
                        self._p_stationary(buf, skips)
                        skips = -1
                    buf.p_bits(1, 1)
                    bit_count, val = low_buf
                    buf.p_bits(bit_count, val)
                else:
                    skips += 1
                    self.stationary[idx] = self.stationary[idx] | IS_STATIONARY
                continue

            # Player exists — should we add them to high-res?
            if self._should_add_to_high_res(other):
                if skips > -1:
                    self._p_stationary(buf, skips)
                    skips = -1
                self._p_low_to_high(buf, idx, other)
            elif low_buf is not None:
                # Not adding but their low-res coord changed
                if skips > -1:
                    self._p_stationary(buf, skips)
                    skips = -1
                buf.p_bits(1, 1)
                bit_count, val = low_buf
                buf.p_bits(bit_count, val)
            else:
                skips += 1
                self.stationary[idx] = self.stationary[idx] | IS_STATIONARY
        if skips > -1:
            self._p_stationary(buf, skips)

    # Visibility range — tiles within this Chebyshev distance are visible.
    # rsprot default resizeRange starts at 15 tiles.
    _VIEW_DISTANCE = 15

    def _should_add_to_high_res(self, other):
        """Visibility check — the rsprot rev-239
        WorldEntityInfo.isVisible port (sailing SL6b: pure inclusion
        logic, zero wire changes — sl6b_playerinfo_findings_v1).
        World membership is resolved per cycle from coord
        containment (boat_at), exactly like
        avatarRepository.getByCoordGrid:

          rule 2 — same boat:     level equality, no distance.
          rule 3 — target aboard: visible iff WE track that boat
                   (_we_tracked, published by select_boats this
                   tick) AND the target is on the entity's active
                   level (1 — every SET_ACTIVE_WORLD(entity) we
                   send declares the deck plane). No coordinate
                   math on riders at all.
          rules 1/4 — target in the root world: Chebyshev distance
                   from OUR root presence (_root_x/_root_z — the
                   worldentity_ride anchor while riding, cur coords
                   ashore). rsprot's extra rootBuildArea.contains()
                   is omitted: SL4/ashore rebuild discipline keeps
                   the observer within ~32 tiles of centre, so a
                   15-tile target cannot leave the 104-tile area.

        Non-boat instances (TOA/KBD/Jad): boat_at() is None on both
        sides and _root == _cur, so two players in one instance see
        each other by plain distance and mainland players never see
        instance coords — the pre-SL6b behaviour, preserved."""
        if other.local_index == self.local_index:
            return False
        ox = getattr(other, '_cur_x', -1)
        oz = getattr(other, '_cur_z', -1)
        mx = getattr(self, '_cur_x', -1)
        mz = getattr(self, '_cur_z', -1)
        if ox < 0 or mx < 0:
            return False
        from net.worldentity_info import boat_at
        target_boat = boat_at(ox, oz)
        source_boat = boat_at(mx, mz)
        if source_boat is not None and source_boat is target_boat:
            # rule 2 — crewmates: same deck level renders.
            return (getattr(self, '_cur_level', 0)
                    == getattr(other, '_cur_level', 0))
        if target_boat is not None:
            # rule 3 — "If we can see the target worldentity itself,
            # we should also be able to see everything and anyone
            # on it." (rsprot source comment)
            return (target_boat.we_index
                    in getattr(self, '_we_tracked', ())
                    and getattr(other, '_cur_level', 0) == 1)
        # rules 1/4 — root-world target, distance from our root
        # presence.
        rx = getattr(self, '_root_x', mx)
        rz = getattr(self, '_root_z', mz)
        return max(abs(rx - ox), abs(rz - oz)) <= self._VIEW_DISTANCE

    def _p_low_to_high(self, buf, index, other):
        """Transition from low-res to high-res.
        rsprot pLowResToHighRes: writes coords + flags appearance."""
        self._high_res_set.add(index)
        # Bits: active(1)=1, movement_opcode(2)=0 → 3 bits = 0b100
        buf.p_bits(3, 1 << 2)
        # Low-res update
        low_buf = self.registry.get_low_res_buf(index) if self.registry else None
        if low_buf is not None:
            buf.p_bits(1, 1)
            bit_count, val = low_buf
            buf.p_bits(bit_count, val)
        else:
            buf.p_bits(1, 0)
        # Absolute coordinates (13 bits each — full tile x and z)
        ox = getattr(other, '_cur_x', 0)
        oz = getattr(other, '_cur_z', 0)
        buf.p_bits(13, ox & 0x1FFF)
        buf.p_bits(13, oz & 0x1FFF)
        # Extended info (appearance) — always needed on first add
        self._extended_info_indices.append(index)
        buf.p_bits(1, 1)
        self.stationary[index] = self.stationary[index] | IS_STATIONARY

    def _p_stationary(self, buf, count):
        buf.p_bits(1, 0)
        if count == 0:
            buf.p_bits(2, 0)
        elif count <= 0x1F:
            buf.p_bits(2, 1)
            buf.p_bits(5, count)
        elif count <= 0xFF:
            buf.p_bits(2, 2)
            buf.p_bits(8, count)
        else:
            buf.p_bits(2, 3)
            buf.p_bits(11, count)

    # ----- Extended info (byte data appended after bit passes) -----

    # Rev-239 client-side extended info flag constants
    # (from rsprot osrs-239 PlayerAvatarExtendedInfoDesktopWriter)
    _EXT_SHORT      = 0x08     # continuation: read 2nd flag byte
    _EXT_MEDIUM     = 0x800    # continuation: read 3rd flag byte
    _EXT_APPEARANCE = 0x20
    _EXT_MOVE_SPEED = 0x400
    _EXT_TEMP_SPEED = 0x1000
    _EXT_CHAT       = 0x100
    _EXT_SEQUENCE   = 0x40
    _EXT_HITMARKS   = 0x40000   # combat hitsplats — 3rd flag byte
    _EXT_HEADBARS   = 0x10000   # health bar — 3rd flag byte
    _EXT_FACE       = 0x1       # face pathing entity — 1st flag byte
    _EXT_EXACT_MOVE = 0x4000    # forced-movement visual arc — 2nd flag
                                # byte (rsprot osrs-239 DesktopWriter)

    # Canonical rev-239 block WRITE order (rsprot DesktopWriter
    # pExtendedInfo, restricted to the blocks we emit). _assemble_ext
    # concatenates data in this order so it always matches the client's
    # flag-driven read order.
    _EXT_BLOCK_ORDER = (_EXT_HITMARKS, _EXT_FACE, _EXT_MOVE_SPEED,
                        _EXT_CHAT, _EXT_HEADBARS, _EXT_SEQUENCE,
                        _EXT_TEMP_SPEED, _EXT_APPEARANCE,
                        _EXT_EXACT_MOVE)

    def _write_extended_info(self, buf):
        """Append extended info blocks for all flagged players.

        Rev-239 write order (rsprot DesktopWriter.pExtendedInfo):
          HITMARKS, PLAYER_RESET, FACE, *MOVE_SPEED*, SPOTANIM, CHAT,
          TRANSPARENCY, TINTING, HEADBARS, SAY, SEQUENCE,
          *TEMP_MOVE_SPEED*, *APPEARANCE*, EXACT_MOVE, FREEZE
        """
        for idx in self._extended_info_indices:
            if idx == self.local_index:
                self._write_local_extended_info(buf)
            else:
                self._write_other_extended_info(buf, idx)

    def _write_local_extended_info(self, buf):
        """Write extended info for the LOCAL player (existing logic)."""
        flag = 0
        if self.pending_move_speed >= 0:
            flag |= self._EXT_MOVE_SPEED
        if self.pending_temp_move_speed >= 0:
            flag |= self._EXT_TEMP_SPEED
        if self.needs_appearance:
            flag |= self._EXT_APPEARANCE
        if self.pending_chat is not None and self.huffman is not None:
            flag |= self._EXT_CHAT
        if self.pending_seq is not None:
            flag |= self._EXT_SEQUENCE
        if self.pending_exact_move is not None:
            flag |= self._EXT_EXACT_MOVE
        if self.pending_hitsplats:
            flag |= self._EXT_HITMARKS
        if self.pending_headbar is not None:
            flag |= self._EXT_HEADBARS
        if self.pending_face_entity is not None:
            flag |= self._EXT_FACE
        elif self.pending_face_angle is not None:
            flag |= self._EXT_FACE   # Kind.Angle (face-square resolution)

        if flag == 0:
            return

        if flag & ~0xFF:
            flag |= self._EXT_SHORT
        if flag & ~0xFFFF:
            flag |= self._EXT_MEDIUM

        buf.p1(flag & 0xFF)
        if flag & self._EXT_SHORT:
            buf.p1((flag >> 8) & 0xFF)
        if flag & self._EXT_MEDIUM:
            buf.p1((flag >> 16) & 0xFF)

        if flag & self._EXT_HITMARKS:
            buf.p1_alt3(len(self.pending_hitsplats) & 0xFF)
            for h_type, h_value, h_delay in self.pending_hitsplats:
                buf.p_smart_1or2(h_type)
                buf.p_smart_1or2(h_value)
                buf.p_smart_1or2(h_delay)
                buf.p_smart_1or2(4)

        if flag & self._EXT_FACE:
            if self.pending_face_entity is None:
                # Kind.Angle, smooth turn — the tick-path twin of
                # _compute_ext_info's angle emission (observers copy
                # that buffer; the LOCAL writer re-encodes inline).
                buf.p1_alt2(2 << 3)
                buf.p_smart_1or2(self.pending_face_angle)
            elif self.pending_face_entity < 0:
                buf.p1_alt2(3 << 3)
            else:
                buf.p1_alt2(0)
                buf.p_smart_1or2(1)
                buf.p_smart_2or4_null(self.pending_face_entity)
                buf.p_smart_1or2(0)

        if self.pending_move_speed >= 0:
            buf.p1_alt2(self.pending_move_speed)

        if flag & self._EXT_CHAT:
            text, colour, effect, pattern = self.pending_chat
            buf.p2_alt2(((colour & 0xFF) << 8) | (effect & 0xFF))
            buf.p1_alt2(0)
            buf.p1_alt1(0)
            huff = self.huffman.encode(text)
            buf.p1_alt2(len(huff))
            for b in reversed(huff):
                buf.p1(b)
            if pattern and 13 <= colour <= 20:
                for b in pattern[:colour - 12]:
                    buf.p1_alt2(b)

        if flag & self._EXT_HEADBARS:
            bar_type, fill = self.pending_headbar
            buf.p1_alt1(1)
            buf.p_smart_1or2(bar_type)
            buf.p_smart_1or2(0)
            buf.p_smart_1or2(0)
            buf.p1_alt1(fill & 0xFF)

        if self.pending_seq is not None:
            seq_id, seq_delay = self.pending_seq
            buf.p2_alt2(seq_id & 0xFFFF)
            buf.p1(seq_delay & 0xFF)

        if self.pending_temp_move_speed >= 0:
            buf.p1(self.pending_temp_move_speed)

        if self.needs_appearance:
            appearance_data = self._build_appearance()
            self._cached_appearance = appearance_data
            buf.p1_alt3(len(appearance_data))
            buf.pdata_alt2(appearance_data)
            # NOTE: do NOT clear needs_appearance here — other observers
            # check it to know they need to re-send appearance.
            # Cleared in clear_pending() after all Phase 2 encoding.

        if self.pending_exact_move is not None:
            buf.pdata(self._enc_exact_move())

    def _write_other_extended_info(self, buf, idx):
        """Write extended info for ANOTHER player by copying their
        pre-computed buffers (built in their prepare_tick()).

        First add (low→high transition): copy the first-add buffer —
        full persistent state (appearance, move speed, face lock)
        merged with this tick's one-shot effects.
        Subsequent ticks: copy the tick buffer if any one-shot effects
        or diff-tracked changes are active.
        rsprot: putExtendedInfo copies cached blocks from each other
        player's avatar.extendedInfo."""
        other = self.registry.get_info(idx) if self.registry else None
        if other is None:
            buf.p1(0)  # empty flag — player vanished mid-encode
            return

        first_add = not self._appearance_synced.get(idx, False)

        if first_add:
            flags = other._ext_first_add_flags
            data = other._ext_first_add_data
            if flags == 0:
                # prepare_tick hasn't run for them yet this tick —
                # fall back to the persistent buffer from last tick.
                flags = other._ext_persistent_flags
                data = other._ext_persistent_data
            if flags == 0:
                buf.p1(0)
                return
            self._write_flag_bytes(buf, flags)
            buf.pdata(data)
            if flags & self._EXT_APPEARANCE:
                self._appearance_synced[idx] = True
        elif other._ext_tick_flags:
            self._write_flag_bytes(buf, other._ext_tick_flags)
            buf.pdata(other._ext_tick_data)
        else:
            buf.p1(0)

    def _write_flag_bytes(self, buf, flag):
        """Write the 1-3 flag bytes for a content flag set, adding the
        structural _EXT_SHORT / _EXT_MEDIUM continuation bits as needed."""
        if flag & ~0xFF:
            flag |= self._EXT_SHORT
        if flag & ~0xFFFF:
            flag |= self._EXT_MEDIUM
        buf.p1(flag & 0xFF)
        if flag & self._EXT_SHORT:
            buf.p1((flag >> 8) & 0xFF)
        if flag & self._EXT_MEDIUM:
            buf.p1((flag >> 16) & 0xFF)

    def _build_appearance(self):
        """
        Build the raw (unwrapped) appearance data block.
        Format from PlayerAppearanceEncoder.kt + PlayerInfoClient.decodeAppearance.
        """
        ab = JagBuf(capacity=128)
        # Gender / body type (0=male, 1=female)
        ab.p1(0)
        # Skull icon (-1 = none, written as signed byte 0xFF)
        ab.p1(0xFF)
        # Overhead icon (-1 = none) — prayer headicon: 0=melee,
        # 1=missiles, 2=magic, 3=retribution, 4=smite, 5=redemption
        ab.p1(0xFF if self.overhead_icon is None
              else self.overhead_icon & 0xFF)

        # --- Equipment slots (12) ---
        # rsprot PlayerAppearanceEncoder pEquipment, per wearpos 0-11:
        #   hidden by a worn item's wearpos2/3 → p1(0)
        #   worn obj                           → p2(obj + 0x800)
        #   identkit slot                      → p2(kit + 0x100)
        #   else                               → p1(0)
        for wearpos in range(12):
            if wearpos in self.hidden_wearpos:
                ab.p1(0)
                continue
            worn = self.worn_objs[wearpos]
            if worn is not None:
                ab.p2((worn + 0x800) & 0xFFFF)
                continue
            slot = self.IDENTKIT_SLOT_LIST[wearpos]
            if slot == -1:
                ab.p1(0)
            else:
                ab.p2(self.DEFAULT_IDENTKIT[slot] + 0x100)

        # --- IdentKit slots (12) — second pass, same format ---
        for wearpos in range(12):
            slot = self.IDENTKIT_SLOT_LIST[wearpos]
            if slot == -1:
                ab.p1(0)
            else:
                ab.p2(self.DEFAULT_IDENTKIT[slot] + 0x100)

        # --- Colours (5) ---
        for _ in range(5):
            ab.p1(0)

        # --- Base animation set (7 × u16) ---
        # OpenRune RspCycle.kt: reads bas params from the righthand
        # weapon item.  Priority: explicit BAS override > transmog >
        # weapon params > default human.  Only weapon params are
        # implemented here (no transmog/prayer overrides yet).
        from api.combat.combat_commons.bas_anim_data import resolve_bas
        _righthand = self.worn_objs[3]  # wearpos 3 = RightHand
        _bas = resolve_bas(_righthand)
        if self.bas_override:
            _bas = tuple(self.bas_override.get(i, a)
                         for i, a in enumerate(_bas))
        for anim in _bas:
            ab.p2(anim)

        # --- Name (null-terminated) ---
        ab.pjstr(self.username)

        # --- Combat level ---
        ab.p1(self.combat_level & 0xFF)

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


class PlayerInfoState243(PlayerInfoState):
    """Revision 243 desktop extended info (RSProx PlayerInfoClient)."""

    _EXT_SHORT = 0x2
    _EXT_MEDIUM = 0x400
    _EXT_APPEARANCE = 0x1
    _EXT_MOVE_SPEED = 0x4000
    _EXT_TEMP_SPEED = 0x1000
    _EXT_CHAT = 0x2000
    _EXT_SEQUENCE = 0x20
    _EXT_HITMARKS = 0x10000
    _EXT_HEADBARS = 0x20000
    _EXT_FACE = 0x80
    _EXT_EXACT_MOVE = 0x8000
    _EXT_BLOCK_ORDER = (
        _EXT_APPEARANCE, _EXT_CHAT, _EXT_MOVE_SPEED, _EXT_HEADBARS,
        _EXT_HITMARKS, _EXT_TEMP_SPEED, _EXT_EXACT_MOVE, _EXT_FACE, _EXT_SEQUENCE,
    )

    def _enc_appearance(self):
        appearance = self._cached_appearance
        buf = JagBuf(capacity=len(appearance) + 2)
        buf.p1(len(appearance))
        buf.pdata_alt2(appearance[::-1])
        return buf.to_bytes()

    @staticmethod
    def _enc_move_speed(speed):
        return bytes(((128 - speed) & 0xFF,))

    def _enc_temp_speed(self):
        return bytes(((self.pending_temp_move_speed + 128) & 0xFF,))

    def _enc_sequence(self):
        sequence, delay = self.pending_seq
        return struct.pack(">HB", sequence & 0xFFFF, (-delay) & 0xFF)

    @staticmethod
    def _enc_face(face_target):
        old = PlayerInfoState._enc_face(face_target)
        return bytes(((-old[0]) & 0xFF,)) + old[1:]

    @staticmethod
    def _enc_face_angle(angle, instant=True):
        old = PlayerInfoState._enc_face_angle(angle, instant)
        return bytes(((-old[0]) & 0xFF,)) + old[1:]

    def _enc_headbar(self):
        bar_type, fill = self.pending_headbar
        buf = JagBuf(capacity=8)
        buf.p1_alt3(1)
        buf.p_smart_1or2(bar_type)
        buf.p_smart_1or2(0)
        buf.p_smart_1or2(0)
        buf.p1(fill & 0xFF)
        return buf.to_bytes()

    def _enc_chat(self):
        text, colour, effect, pattern = self.pending_chat
        buf = JagBuf(capacity=96)
        buf.p2_alt1(((colour & 0xFF) << 8) | (effect & 0xFF))
        buf.p1_alt3(0)
        buf.p1_alt2(0)
        huffman = self.huffman.encode(text)
        buf.p1_alt3(len(huffman))
        buf.pdata_alt2(huffman[::-1])
        if 13 <= colour <= 20:
            length = colour - 12
            buf.pdata(bytes(pattern or ())[:length].ljust(length, b"\x00"))
        return buf.to_bytes()

    def _enc_exact_move(self):
        dx1, dz1, dx2, dz2, delay1, delay2, direction = self.pending_exact_move
        buf = JagBuf(capacity=10)
        buf.p1(dx1)
        buf.p1_alt3(dz1)
        buf.p1(dx2)
        buf.p1_alt3(dz2)
        buf.p2(delay1)
        buf.p2_alt3(delay2)
        buf.p2_alt3(direction & 0x7FF)
        return buf.to_bytes()

    def _write_local_extended_info(self, buf):
        blocks = {}
        if self.needs_appearance:
            self._cached_appearance = self._build_appearance()
            blocks[self._EXT_APPEARANCE] = self._enc_appearance()
        if self.pending_chat is not None and self.huffman is not None:
            blocks[self._EXT_CHAT] = self._enc_chat()
        if self.pending_move_speed >= 0:
            blocks[self._EXT_MOVE_SPEED] = self._enc_move_speed(self.pending_move_speed)
        if self.pending_headbar is not None:
            blocks[self._EXT_HEADBARS] = self._enc_headbar()
        if self.pending_hitsplats:
            blocks[self._EXT_HITMARKS] = self._enc_hitmarks()
        if self.pending_temp_move_speed >= 0:
            blocks[self._EXT_TEMP_SPEED] = self._enc_temp_speed()
        if self.pending_exact_move is not None:
            blocks[self._EXT_EXACT_MOVE] = self._enc_exact_move()
        if self.pending_face_entity is not None:
            blocks[self._EXT_FACE] = self._enc_face(self.pending_face_entity)
        elif self.pending_face_angle is not None:
            blocks[self._EXT_FACE] = self._enc_face_angle(self.pending_face_angle, instant=False)
        if self.pending_seq is not None:
            blocks[self._EXT_SEQUENCE] = self._enc_sequence()
        flags, payload = self._assemble_ext(blocks)
        self._write_flag_bytes(buf, flags)
        buf.pdata(payload)


# ===================================================================
#  TICK PACKETS — SET_ACTIVE_WORLD + SET_NPC_UPDATE_ORIGIN +
#                 PLAYER_INFO + NPC_INFO + SERVER_TICK_END
#  (Same structure as r239, just using updated opcode tuples)
# ===================================================================

def build_tick_packets(writer, player_info_state, coord_x, coord_z, level=0,
                        build_center_x=None, build_center_z=None,
                        tick_context: str = "TICK",
                        npc_info=None,
                        worldentity_packets=None,
                        root_rebuild=None):
    """npc_info: optional (payload, ServerProt) pair from
    npc_info.encode_npc_info_for(). None keeps the empty-world packet.
    worldentity_packets: optional list of (ServerProt, payload, context)
    from worldentity_info.build_worldentity_packets(). Encoded after
    SET_NPC_UPDATE_ORIGIN, before PLAYER_INFO — the capture order on
    every riding tick — maintaining ISAAC order.
    root_rebuild: optional (tile_x, tile_z) — mid-sail root
    recentre (sailing SL4). Encodes REBUILD_NORMAL_V2 in the
    capture slot: after this tick's root SET_ACTIVE_WORLD,
    before SET_NPC_UPDATE_ORIGIN."""
    revision = getattr(writer, "revision", 239)
    tick_prot = server_prot_for_revision(revision)
    small_npc_prot = tick_prot.NPC_INFO_SMALL_V6 if revision == 243 else tick_prot.NPC_INFO_SMALL_V5
    large_npc_prot = tick_prot.NPC_INFO_LARGE_V6 if revision == 243 else tick_prot.NPC_INFO_LARGE_V5
    packets = bytearray()
    logger.info(
        f"[{tick_context}] build_tick_packets start "
        f"(player_info tick_count_before={player_info_state.tick_count})"
    )

    # 1. SET_ACTIVE_WORLD — root world (index=0, level=0)
    saw_payload = bytearray(3)
    struct.pack_into(">H", saw_payload, 0, 0)
    saw_payload[2] = level & 0xFF
    packets.extend(writer.send_raw(tick_prot.SET_ACTIVE_WORLD_V2, saw_payload,
                                    context=f"{tick_context}:SET_ACTIVE_WORLD"))

    # 1b. REBUILD_NORMAL_V2 (sailing SL4) — mid-sail root recentre.
    #     Capture slot (loading capture ticks 54/75): after this
    #     tick's root SET_ACTIVE_WORLD, before SET_NPC_UPDATE_ORIGIN.
    #     6-byte footer, no GPI block. The ORIGIN below already
    #     encodes against the rolled centre: integrate_boats updated
    #     session.build_center before this encode, and the caller
    #     passes that as build_center_x/z.
    if root_rebuild is not None:
        packets.extend(writer.send_raw(
            ServerProt243.REBUILD_NORMAL_V2,
            encode_rebuild_normal_v2(*root_rebuild),
            context=f"{tick_context}:REBUILD_NORMAL_MIDSAIL"))

    # 2. WORLDENTITY_INFO — if a world entity was added this tick (boarding).
    #    Must come BEFORE player_info (capture: line 1641 INFO → 1643 PLAYER_INFO).
    we_pending = getattr(player_info_state, '_we_pending', None)
    if we_pending is not None:
        we_info_payload = we_pending[0]
        packets.extend(writer.send_raw(tick_prot.WORLDENTITY_INFO_V7,
                        we_info_payload, context=f"{tick_context}:WORLDENTITY_INFO"))

    # 3. SET_NPC_UPDATE_ORIGIN — player position relative to the build area.
    #    The build area is anchored at the last REBUILD center, NOT recalculated
    #    from the player's current position each tick.
    bcx = build_center_x if build_center_x is not None else coord_x
    bcz = build_center_z if build_center_z is not None else coord_z
    build_x = ((bcx >> 3) - 6) << 3
    build_z = ((bcz >> 3) - 6) << 3
    origin_x = coord_x - build_x
    origin_z = coord_z - build_z
    nuo_payload = bytes([origin_x & 0xFF, origin_z & 0xFF])
    packets.extend(writer.send_raw(tick_prot.SET_NPC_UPDATE_ORIGIN, nuo_payload,
                                    context=f"{tick_context}:NPC_UPDATE_ORIGIN"))

    # 2b. Per-tick WORLDENTITY_INFO (sailing SL1) — capture order on
    #     every riding tick: SAW(root) → ORIGIN → WORLDENTITY_INFO_V7
    #     → PLAYER_INFO. The embark tick's one-shot ADD above keeps
    #     its proven pre-ORIGIN slot; build_worldentity_packets
    #     returns [] that tick so the paths never double-send.
    if worldentity_packets:
        for we_prot, we_payload, we_ctx in worldentity_packets:
            packets.extend(writer.send_raw(we_prot, we_payload,
                            context=f"{tick_context}:{we_ctx}"))

    # 3. PLAYER_INFO
    pi_payload = player_info_state.encode_tick()
    packets.extend(writer.send_raw(tick_prot.PLAYER_INFO, pi_payload,
                                    context=f"{tick_context}:PLAYER_INFO"))

    # 4. NPC_INFO (small or large V5, payload from npc_info.py)
    if npc_info is not None:
        ni_payload, ni_prot = npc_info
    else:
        ni_payload, ni_prot = encode_npc_info_empty(), small_npc_prot
    packets.extend(writer.send_raw(ni_prot, ni_payload,
                                    context=f"{tick_context}:NPC_INFO"))

    # 5. WORLD ENTITY SECTION — context switch, rebuild, entity NPC_INFO.
    #    Capture (login.txt Tick 12) shows this comes after root NPC_INFO:
    #      SET_ACTIVE_WORLD(entity, 1) + SET_NPC_UPDATE_ORIGIN(FF,FF)
    #      REBUILD_WORLDENTITY_V4
    #      NPC_INFO_LARGE (world entity — boat HP NPC)
    if we_pending is not None:
        (we_info_payload, we_rebuild_payload, we_index,
         we_npc_payload, we_zone_packets) = we_pending

        if we_rebuild_payload is not None:
            # 5a. SET_ACTIVE_WORLD — switch to world entity context
            saw_entity = bytearray(3)
            struct.pack_into(">H", saw_entity, 0, we_index)
            saw_entity[2] = 1  # level (boat deck is plane 1)
            packets.extend(writer.send_raw(tick_prot.SET_ACTIVE_WORLD_V2,
                            saw_entity, context=f"{tick_context}:SET_ACTIVE_WORLD_ENTITY"))

            # 5b. SET_NPC_UPDATE_ORIGIN — wire bytes (0x00, 0x00). The
            #     transcript's "(-1, -1)" is a DISPLAY artifact: the
            #     COORDGRID formatter shows 0x3FFF as -1, and the entity
            #     world's build-area SW is CoordGrid.INVALID (16383) until
            #     the REBUILD lands, so 16383 + 0 prints as -1. Byte 255
            #     would crash the transcriber (16383+255 > 16384). Decode:
            #     base = fresh world's (0,0) + origin → NPC add deltas are
            #     entity-local coords.
            packets.extend(writer.send_raw(tick_prot.SET_NPC_UPDATE_ORIGIN,
                            bytes([0x00, 0x00]),
                            context=f"{tick_context}:NPC_ORIGIN_ENTITY"))

            # 5c. REBUILD_WORLDENTITY — zone data (NOW in entity context)
            packets.extend(writer.send_raw(tick_prot.REBUILD_WORLDENTITY_V4,
                            we_rebuild_payload,
                            context=f"{tick_context}:REBUILD_WORLDENTITY"))

            # 5d. NPC_INFO_LARGE — the boat HP NPC add (or empty if the
            #     producer supplied none). Capture tick 18: the add sits
            #     exactly here, after REBUILD, before the zone updates.
            ni_entity = (we_npc_payload if we_npc_payload is not None
                         else encode_npc_info_empty())
            packets.extend(writer.send_raw(large_npc_prot,
                            ni_entity,
                            context=f"{tick_context}:NPC_INFO_ENTITY"))

            # 5d2. Zone updates for the entity's zones (deck locs) —
            #      capture Tick 12 places these in the entity section,
            #      after the entity NPC_INFO. Headers are relative to the
            #      REBUILD baseX/baseZ (see _build_we_deck_loc_packets).
            for we_prot, we_payload, we_ctx in we_zone_packets:
                packets.extend(writer.send_raw(we_prot, we_payload,
                                context=f"{tick_context}:{we_ctx}"))

            # 5e. Switch back to root world before TICK_END — zone resets
            #     after TICK_END are processed in the active world context.
            packets.extend(writer.send_raw(tick_prot.SET_ACTIVE_WORLD_V2,
                            saw_payload,  # reuse root world payload from step 1
                            context=f"{tick_context}:SET_ACTIVE_WORLD_ROOT"))

        player_info_state._we_pending = None  # one-shot

    # 5f. OBSERVER ENTITY SECTIONS (sailing SL6a) — new-boat sections
    #     plus deck choreography for foreign boats, queued by
    #     select_boats() this tick. Capture shape (Second_player
    #     Tick 235 / found Tick 373): each new boat gets the
    #     embark-shaped section — SAW(entity,1) → ORIGIN(00,00) →
    #     REBUILD_WORLDENTITY_V4 → entity NPC_INFO_LARGE → deck zone
    #     packets — at the tick-group tail; choreography blocks
    #     chain after WITHOUT intermediate root switches; ONE
    #     trailing SAW(root) closes the slot (handover fact 5).
    #     Mutually exclusive with the own-embark we_pending above by
    #     construction (select_boats skips the embark tick).
    we_sections = getattr(player_info_state, '_we_sections', None)
    we_events = getattr(player_info_state, '_we_events', None)
    if we_sections or we_events:
        cur_entity = None
        for (sec_rebuild, sec_index, sec_npc,
             sec_zone_packets) in (we_sections or ()):
            saw_sec = bytearray(3)
            struct.pack_into(">H", saw_sec, 0, sec_index)
            saw_sec[2] = 1  # boat deck plane
            packets.extend(writer.send_raw(
                tick_prot.SET_ACTIVE_WORLD_V2, saw_sec,
                context=f"{tick_context}:SET_ACTIVE_WORLD_OBS"))
            cur_entity = sec_index
            packets.extend(writer.send_raw(
                tick_prot.SET_NPC_UPDATE_ORIGIN, bytes([0x00, 0x00]),
                context=f"{tick_context}:NPC_ORIGIN_OBS"))
            packets.extend(writer.send_raw(
                tick_prot.REBUILD_WORLDENTITY_V4, sec_rebuild,
                context=f"{tick_context}:REBUILD_WORLDENTITY_OBS"))
            ni_obs = (sec_npc if sec_npc is not None
                      else encode_npc_info_empty())
            packets.extend(writer.send_raw(
                large_npc_prot, ni_obs,
                context=f"{tick_context}:NPC_INFO_OBS"))
            for we_prot, we_payload, we_ctx in sec_zone_packets:
                packets.extend(writer.send_raw(we_prot, we_payload,
                                context=f"{tick_context}:{we_ctx}"))
        for ev_index, ev_packets in (we_events or ()):
            if ev_index != cur_entity:
                saw_ev = bytearray(3)
                struct.pack_into(">H", saw_ev, 0, ev_index)
                saw_ev[2] = 1
                packets.extend(writer.send_raw(
                    tick_prot.SET_ACTIVE_WORLD_V2, saw_ev,
                    context=f"{tick_context}:SET_ACTIVE_WORLD_OBS"))
                cur_entity = ev_index
            for we_prot, we_payload, we_ctx in ev_packets:
                packets.extend(writer.send_raw(we_prot, we_payload,
                                context=f"{tick_context}:{we_ctx}"))
        player_info_state._we_sections = []
        player_info_state._we_events = []
        packets.extend(writer.send_raw(tick_prot.SET_ACTIVE_WORLD_V2,
                        saw_payload,
                        context=f"{tick_context}:SET_ACTIVE_WORLD_ROOT"))

    # 6. SERVER_TICK_END
    packets.extend(writer.send_raw(tick_prot.SERVER_TICK_END, b"",
                                    context=f"{tick_context}:TICK_END"))

    return bytes(packets)


# ===================================================================
#  SELF-TEST — the PlayerInfoState ticks from protocol_defs_r239's old
#  __main__, updated to the real per-tick lifecycle, plus a
#  build_tick_packets smoke test.
#
#  NOTE: the old protocol_defs __main__ asserted needs_appearance was
#  cleared by encode_tick() — single-player-era semantics. Since the
#  multi-observer refactor, one-shot state is cleared by
#  clear_pending() after ALL observers encode (the server path:
#  update_protocol_info → prepare_tick, process_post_tick →
#  encode_tick, clean_up_pending_updates → clear_pending). The old
#  test was failing on current code BEFORE this extraction; this
#  version mirrors the server lifecycle.
# ===================================================================

if __name__ == "__main__":
    print("=== net/player_info self-test ===\n")

    # Test player info — tick 1 (with appearance on first tick)
    pis = PlayerInfoState(local_player_index=1, username="TestBot")
    pis.prepare_tick()
    pi1 = pis.encode_tick()
    pis.clear_pending()
    print(f"PlayerInfo tick 1: {len(pi1)} bytes")
    assert len(pi1) > 3, f"Tick 1 must include appearance data, got {len(pi1)}B"
    assert not pis.needs_appearance, "needs_appearance should be False after clear_pending"
    assert pi1[3] == 0x20, f"Expected ext info flag 0x20 at byte 3, got 0x{pi1[3]:02x}"
    print(f"  {len(pi1)}B with appearance ✓")

    # Test player info — tick 2 (stationary, no appearance)
    pis.prepare_tick()
    pi2 = pis.encode_tick()
    pis.clear_pending()
    print(f"PlayerInfo tick 2: {len(pi2)} bytes, hex={pi2.hex()}")
    assert len(pi2) == 3

    # Test player info — tick 3 with walk north
    pis.set_walk(0, 1)
    pis.prepare_tick()
    pi3 = pis.encode_tick()
    pis.clear_pending()
    b0 = pi3[0]
    walk_dir = (b0 >> 1) & 7
    print(f"PlayerInfo tick 3 (walk N): {len(pi3)} bytes, dir={walk_dir}")
    assert walk_dir == 6, f"Expected walk dir 6 (N), got {walk_dir}"
    assert len(pi3) == 3

    # Test player info — tick 4 (stationary again)
    pis.prepare_tick()
    pi4 = pis.encode_tick()
    pis.clear_pending()
    print(f"PlayerInfo tick 4: {len(pi4)} bytes, hex={pi4.hex()}")
    assert len(pi4) == 3

    # Smoke test build_tick_packets — empty world, no ISAAC scrambling
    from net.packet_framing import PacketWriter

    class FakeIsaac:
        def next_int(self): return 0

    pw = PacketWriter(FakeIsaac())
    pis2 = PlayerInfoState(local_player_index=1, username="TestBot")
    pis2.prepare_tick()
    tick = build_tick_packets(pw, pis2, 3222, 3218, 0,
                              tick_context="SELFTEST")
    assert len(tick) > 0
    assert tick[0] == ServerProt.SET_ACTIVE_WORLD_V2[0]
    print(f"build_tick_packets: {len(tick)} bytes ✓")

    print("\nAll tests passed.")
