"""
PLAYER_INFO avatar state + per-tick packet orchestration.

  PlayerInfoState prepares shared avatar updates and owns observer state.
  player_masks encodes extended info. PlayerFrame stages the four passes.
  build_tick_packets — the SET_ACTIVE_WORLD → NPC_ORIGIN →
                       PLAYER_INFO → NPC_INFO → TICK_END per-tick
                       packet sequence.

Companion: net/player_registry.py (rsprot
GlobalLowResolutionPositionRepository + PlayerInfoRepository port) —
the shared low-res position state PlayerInfoState.encode_tick() reads.

Source: protocol/osrs-243/ in https://github.com/blurite/rsprot
Licence: MIT (RSProt)
"""

from net import player_masks as masks
import logging
import math as _math
from time import monotonic

from net.protocol_defs_r243 import ServerProt
from net.player_resolution import PlayerFrame, movement
from net.session_codecs import root_world, server_tick_end, set_active_world
from net.observer_updates import after_write
from net.packet_framing import PROTOCOL_CAPACITY, validate_packet_size
from net.npc_codecs import EMPTY_NPC_INFO
from net.rebuild import rebuild_normal, rebuild_world_entity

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

    Extended info flags and block order follow the RSProx 243 decoder.
    """

    # identKitSlotList[wearpos] → identKit index, or -1 if no kit for that slot.
    # Source: Appearance.kt companion object
    IDENTKIT_SLOT_LIST = [-1, -1, -1, -1, 2, -1, 3, 5, 0, 4, 6, 1]

    # Default male identKit values: hair,beard,body,arms,gloves,legs,boots
    DEFAULT_IDENTKIT = (0, 10, 18, 26, 33, 36, 42)
    DEFAULT_COLORS = (0, 0, 0, 0, 0)

    # Default base animations for a human player
    DEFAULT_ANIMS = [808, 823, 819, 820, 821, 822, 824]
    #                ready turn walk  back  left  right run

    def __init__(self, local_player_index, username="Player", registry=None):
        self.local_index = local_player_index
        self.stationary = bytearray(PROTOCOL_CAPACITY)
        self.tick_count = 0
        # Browser observers consume the confirmed CHAT blocks at the matching PLAYER_INFO packet.
        self.browser_chat_updates = None
        self.username = username
        self.npc_transformation = None
        self.gender = 0
        self.kits = self.DEFAULT_IDENTKIT
        self.colors = self.DEFAULT_COLORS
        self.combat_level = 3
        self.needs_appearance = True   # send on first tick
        self.pending_walk_dir = -1     # -1 = no movement, 0-7 = walk direction
        self.pending_run_dir = -1      # -1 = no movement, 0-15 = run direction
        self.pending_move_speed = -1   # -1 = no change, 1 = walk, 2 = run
        self.pending_temp_move_speed = -1  # -1 = no override, 1 = walk, 2 = run
        self.pending_chat = None       # (text, colour, effect, pattern|None)
        self.render_sequence = None
        self.last_sequence = None
        self.pending_seq = None        # (seq_id, delay)
        self.pending_teleport = None   # (large: bool, dx, dz, dlevel)
        self.render_exact_move = None
        self.pending_browser_traversal = None
        self.render_traversal = None
        self.render_teleport = False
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
        self.render_face_dir = None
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
        # Allocation observed at promotion. Reused indices must leave high
        # resolution before the new occupant can be added.
        self._observed_allocations = {}

        # --- Pre-computed extended info buffers (rsprot precompute pattern) ---
        # Built once per tick by _compute_ext_info() in prepare_tick().
        # Observers copy raw bytes instead of re-reading pending_* state,
        # which eliminates consumed-before-read ordering bugs.
        # Flags stored here are CONTENT flags only — the _EXT_SHORT /
        # _EXT_MEDIUM continuation bits are structural and are computed
        # at write time by masks.write_flags().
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
        # Retain the identity of the write across mask flushes. Two identical
        # casts still belong to different actions.
        self.last_sequence = self.pending_seq = (seq_id, delay)

    def release_sequence(self, sequence):
        if sequence is not None and self.last_sequence is sequence:
            self.set_sequence(-1)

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
        1536=E.  rsprot osrs-243 PlayerExactMoveEncoder / rsmod
        PathingEntityCommon.exactMove."""
        self.pending_exact_move = (dx1, dz1, dx2, dz2,
                                   delay1, delay2, direction)

    def set_npc_transformation(self, npc_type):
        self.npc_transformation = npc_type
        self.needs_appearance = True

    def render_animations(self):
        from api.combat.combat_commons.bas_anim_data import resolve_bas

        npc = self.npc_transformation
        base = (resolve_bas(self.worn_objs[3], self.gender) if npc is None else
                (npc.ready_anim, npc.turn_left_anim, npc.walk_anim, npc.walk_back_anim,
                 npc.walk_left_anim, npc.walk_right_anim, npc.run_anim))
        overrides = self.bas_override or {}
        return tuple(overrides.get(i, seq) for i, seq in enumerate(base))

    def set_design(self, gender, kits, colors):
        kits, colors = tuple(kits), tuple(colors)
        if gender not in (0, 1) or len(kits) != 7 or len(colors) != 5:
            raise ValueError("Invalid player design")
        if not all(type(kit) is int and -1 <= kit < 1792 for kit in kits):
            raise ValueError("Invalid composition kit id")
        if not all(type(color) is int and 0 <= color <= 255 for color in colors):
            raise ValueError("Invalid body colour index")
        if (self.gender, self.kits, self.colors) != (gender, kits, colors):
            self.gender, self.kits, self.colors = gender, kits, colors
            self.needs_appearance = True

    def set_bas_override(self, override):
        """Set/clear the BAS override map ({bas_slot: seq_id} or
        None).  Slots: 0=ready 1=turn 2=walk_f 3=walk_b 4=walk_l
        5=walk_r 6=run.  Flips needs_appearance so the new set goes
        out in the next appearance block (Zenyte RenderAnimation
        equivalent — agility balance obstacles)."""
        self.bas_override = override
        self.needs_appearance = True

    def prepare_tick(self):
        # Preparation replaces attributes and only reads pending containers.
        # Roll back partially resolved facing, appearance and browser snapshots.
        previous = vars(self).copy()
        try:
            self._prepare_tick()
        except Exception:
            self.__dict__ = previous
            raise

    def _prepare_tick(self):
        """Pre-compute this player's high-res movement buffer.

        Called once per tick BEFORE any observer's encode_tick().
        Other observers copy this buffer when encoding us in
        their high-res pass. Mirrors rsprot prepareBitcodes().
        """
        # Browser observers consume the prepared snapshot after native pending
        # updates have been cleared. Keep its synced coordinate with the deltas.
        if self.pending_seq is not None:
            self.render_sequence = (monotonic(), *self.pending_seq)
        if self.pending_exact_move is not None:
            self.render_exact_move = (monotonic(), self._cur_x, self._cur_z, self._cur_level,
                                      self.pending_exact_move)
        elif self.pending_teleport is not None:
            self.render_exact_move = None
        self.render_teleport = self.pending_teleport is not None or self.pending_temp_move_speed == 127
        self.render_traversal = None
        if not self.render_teleport and (self.pending_walk_dir >= 0 or self.pending_run_dir >= 0):
            if self.pending_temp_move_speed in (0, 1, 2):
                self.render_traversal = self.pending_temp_move_speed
            elif self.pending_browser_traversal is not None:
                self.render_traversal = self.pending_browser_traversal
            else:
                self.render_traversal = 2 if self.pending_run_dir >= 0 else 1
        self._high_res_movement = movement(self)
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

    def stage_tick(self):
        frame = PlayerFrame(self)
        return frame.encode(), frame.commit

    def encode_tick(self):
        payload, commit = self.stage_tick()
        commit()
        return payload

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
        self.pending_browser_traversal = None
        self.pending_exact_move = None
        self.pending_hitsplats = []
        self.pending_headbar = None
        self.pending_face_entity = None
        self.pending_face_angle = None
        self._high_res_movement = None
        self.needs_appearance = False
        # Between ticks a new observer gets only persistent state, never
        # the previous tick's chat, damage, animation or exact movement.
        self._ext_first_add_flags = self._ext_persistent_flags
        self._ext_first_add_data = self._ext_persistent_data
        self._ext_tick_flags = 0
        self._ext_tick_data = b''

    # ----- Pre-computed extended info (built once per tick) -----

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
        tick = masks.pending_blocks(self, self._cached_appearance)
        persist = {}

        # --- Diff-tracked persistent state (RspCycle known* pattern) ---
        if (self.pending_face_entity is not None
                and self.pending_face_entity != self._known_face_entity):
            tick[masks.EXT_FACE] = masks.encode_face(self.pending_face_entity)
            self._known_face_entity = self.pending_face_entity
            self.active_face_entity = self.pending_face_entity if self.pending_face_entity >= 0 else None
        if self.pending_face_angle is not None:
            if masks.EXT_FACE not in tick:
                tick[masks.EXT_FACE] = masks.encode_face_angle(
                    self.pending_face_angle, instant=False)
                self.active_face_angle = self.pending_face_angle
                self.render_face_dir = (monotonic(), self.pending_face_angle)
            else:
                # Slot went to a (legitimate) entity un-face this
                # tick — carry the angle so next tick's frame turns
                # the player.
                self._carry_face_angle = self.pending_face_angle
        if (self.pending_move_speed >= 0
                and self.pending_move_speed != self._known_move_speed):
            tick[masks.EXT_MOVE_SPEED] = masks.encode_move_speed(
                self.pending_move_speed)
            self._known_move_speed = self.pending_move_speed

        # --- Persistent buffer (what a first-add observer must get) ---
        persist[masks.EXT_APPEARANCE] = masks.encode_appearance(self._cached_appearance)
        speed = self._known_move_speed
        if speed < 0:
            speed = 2 if getattr(self, '_running', False) else 1
        persist[masks.EXT_MOVE_SPEED] = masks.encode_move_speed(speed)
        if self.active_face_entity is not None:
            # Combat lock takes priority over walk-direction facing
            persist[masks.EXT_FACE] = masks.encode_face(self.active_face_entity)
        else:
            # rsprot Face.syncAngle semantics: new observers see the
            # entity at its true angle. NOT added to the tick buffer —
            # existing observers derive facing from movement bitcodes
            # client-side, so sending it every walk tick is redundant.
            persist[masks.EXT_FACE] = masks.encode_face_angle(
                self.active_face_angle)

        self._ext_tick_flags, self._ext_tick_data = masks.assemble(tick)
        self._ext_persistent_flags, self._ext_persistent_data = \
            masks.assemble(persist)
        # First-add = union; the tick version of a block wins so a new
        # observer never receives the same block twice in one payload.
        merged = dict(persist)
        merged.update(tick)
        self._ext_first_add_flags, self._ext_first_add_data = \
            masks.assemble(merged)

    # Visibility range — tiles within this Chebyshev distance are visible.
    # rsprot default resizeRange starts at 15 tiles.
    _VIEW_DISTANCE = 15

    def _should_add_to_high_res(self, other):
        """Visibility check — the rsprot rev-243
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
        if getattr(self, "private_area", None) is not getattr(other, "private_area", None):
            return False
        if other.local_index == self.local_index or getattr(other, "_update_failed", False):
            return False
        ox = getattr(other, '_cur_x', -1)
        oz = getattr(other, '_cur_z', -1)
        mx = getattr(self, '_cur_x', -1)
        mz = getattr(self, '_cur_z', -1)
        if ox < 0 or mx < 0:
            return False
        from api.sailing.boat_manager import boat_at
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
        if source_boat is None and getattr(self, "_cur_level", 0) != getattr(other, "_cur_level", 0):
            return False
        return max(abs(rx - ox), abs(rz - oz)) <= self._VIEW_DISTANCE

    def _build_appearance(self):
        return masks.build_appearance(self)


# Keep the revision-specific import name for existing callers.
PlayerInfoState243 = PlayerInfoState


# ===================================================================
#  TICK PACKETS — SET_ACTIVE_WORLD + SET_NPC_UPDATE_ORIGIN +
#                 PLAYER_INFO + NPC_INFO + SERVER_TICK_END
# ===================================================================

def build_tick_packets(writer, player_info_state, coord_x, coord_z, level=0,
                        build_center_x=None, build_center_z=None,
                        tick_context: str = "TICK",
                        npc_info=None,
                        worldentity_packets=None,
                        root_rebuild=None, *, include_tick_end=True, pending=None):
    """npc_info: optional (payload, ServerProt) pair from
    npc_info.encode_npc_info_for(). None keeps the empty-world packet.
    worldentity_packets: optional list of (ServerProt, payload, context)
    from worldentity_info.build_worldentity_packets(). Encoded after
    SET_NPC_UPDATE_ORIGIN, before PLAYER_INFO — the capture order on
    every riding tick — maintaining ISAAC order.
    root_rebuild: optional (tile_x, tile_z) — mid-sail root
    recentre (sailing SL4). Encodes REBUILD_NORMAL_V3 in the
    capture slot: after this tick's root SET_ACTIVE_WORLD,
    before SET_NPC_UPDATE_ORIGIN. The live cycle writes the tick end
    after its zone output."""
    batch = []

    def queue(prot, payload, context):
        # Validate even the final deck packet before consuming any ISAAC words.
        validate_packet_size(*prot, payload, context)
        batch.append((prot, payload, context))

    logger.info(
        f"[{tick_context}] build_tick_packets start "
        f"(player_info tick_count_before={player_info_state.tick_count})"
    )

    # Restore this same root plane after each entity group.
    root_packet = root_world(level)
    queue(*root_packet, context=f"{tick_context}:SET_ACTIVE_WORLD")

    # 1b. REBUILD_NORMAL_V3 (sailing SL4) — mid-sail root recentre.
    #     Capture slot (loading capture ticks 54/75): after this
    #     tick's root SET_ACTIVE_WORLD, before SET_NPC_UPDATE_ORIGIN.
    #     6-byte footer, no GPI block. The ORIGIN below already
    #     encodes against the rolled centre: integrate_boats updated
    #     session.build_center before this encode, and the caller
    #     passes that as build_center_x/z.
    if root_rebuild is not None:
        queue(
            *rebuild_normal(*root_rebuild),
            context=f"{tick_context}:REBUILD_NORMAL_MIDSAIL")

    # 2. WORLDENTITY_INFO — if a world entity was added this tick (boarding).
    #    Must come BEFORE player_info (capture: line 1641 INFO → 1643 PLAYER_INFO).
    we_pending = getattr(player_info_state, '_we_pending', None)
    if we_pending is not None:
        we_info_payload = we_pending[0]
        queue(ServerProt.WORLDENTITY_INFO_V7,
                        we_info_payload, context=f"{tick_context}:WORLDENTITY_INFO")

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
    queue(ServerProt.SET_NPC_UPDATE_ORIGIN, nuo_payload,
          context=f"{tick_context}:NPC_UPDATE_ORIGIN")

    # 2b. Per-tick WORLDENTITY_INFO (sailing SL1) — capture order on
    #     every riding tick: SAW(root) → ORIGIN → WORLDENTITY_INFO_V7
    #     → PLAYER_INFO. The embark tick's one-shot ADD above keeps
    #     its proven pre-ORIGIN slot; build_worldentity_packets
    #     returns [] that tick so the paths never double-send.
    if worldentity_packets:
        for we_prot, we_payload, we_ctx in worldentity_packets:
            queue(we_prot, we_payload,
                  context=f"{tick_context}:{we_ctx}")

    # 3. PLAYER_INFO
    pi_payload, commit_player = player_info_state.stage_tick()
    queue(ServerProt.PLAYER_INFO_V2, pi_payload,
          context=f"{tick_context}:PLAYER_INFO")

    # 4. NPC_INFO (small or large V5, payload from npc_info.py)
    if npc_info is not None:
        ni_payload, ni_prot = npc_info
    else:
        ni_payload, ni_prot = EMPTY_NPC_INFO, ServerProt.NPC_INFO_SMALL_V6
    queue(ni_prot, ni_payload,
          context=f"{tick_context}:NPC_INFO")

    # 5. WORLD ENTITY SECTION — context switch, rebuild, entity NPC_INFO.
    #    Capture (login.txt Tick 12) shows this comes after root NPC_INFO:
    #      SET_ACTIVE_WORLD(entity, 1) + SET_NPC_UPDATE_ORIGIN(00,00)
    #      REBUILD_WORLDENTITY_V2
    #      NPC_INFO_LARGE (world entity — boat HP NPC)
    if we_pending is not None:
        (we_info_payload, we_rebuild_payload, we_index,
         we_npc_payload, we_zone_packets) = we_pending

        if we_rebuild_payload is not None:
            # 5a. SET_ACTIVE_WORLD — switch to world entity context
            queue(
                *set_active_world(we_index, 1), context=f"{tick_context}:SET_ACTIVE_WORLD_ENTITY")

            # 5b. SET_NPC_UPDATE_ORIGIN — wire bytes (0x00, 0x00). The
            #     transcript's "(-1, -1)" is a DISPLAY artifact: the
            #     COORDGRID formatter shows 0x3FFF as -1, and the entity
            #     world's build-area SW is CoordGrid.INVALID (16383) until
            #     the REBUILD lands, so 16383 + 0 prints as -1. Byte 255
            #     would crash the transcriber (16383+255 > 16384). Decode:
            #     base = fresh world's (0,0) + origin → NPC add deltas are
            #     entity-local coords.
            queue(ServerProt.SET_NPC_UPDATE_ORIGIN,
                            bytes([0x00, 0x00]),
                            context=f"{tick_context}:NPC_ORIGIN_ENTITY")

            # 5c. REBUILD_WORLDENTITY — zone data (NOW in entity context)
            queue(*rebuild_world_entity(we_rebuild_payload),
                  context=f"{tick_context}:REBUILD_WORLDENTITY")

            # 5d. NPC_INFO_LARGE — the boat HP NPC add (or empty if the
            #     producer supplied none). Capture tick 18: the add sits
            #     exactly here, after REBUILD, before the zone updates.
            ni_entity = (we_npc_payload if we_npc_payload is not None
                         else EMPTY_NPC_INFO)
            queue(ServerProt.NPC_INFO_LARGE_V6,
                            ni_entity,
                            context=f"{tick_context}:NPC_INFO_ENTITY")

            # 5d2. Zone updates for the entity's zones (deck locs) —
            #      capture Tick 12 places these in the entity section,
            #      after the entity NPC_INFO. Headers are relative to the
            #      REBUILD baseX/baseZ (see _build_we_deck_loc_packets).
            for we_prot, we_payload, we_ctx in we_zone_packets:
                queue(we_prot, we_payload,
                      context=f"{tick_context}:{we_ctx}")

            # 5e. Switch back to root world before TICK_END — zone resets
            #     after TICK_END are processed in the active world context.
            queue(*root_packet, context=f"{tick_context}:SET_ACTIVE_WORLD_ROOT")


    # 5f. OBSERVER ENTITY SECTIONS (sailing SL6a) — new-boat sections
    #     plus deck choreography for foreign boats, queued by
    #     select_boats() this tick. Capture shape (Second_player
    #     Tick 235 / found Tick 373): each new boat gets the
    #     embark-shaped section — SAW(entity,1) → ORIGIN(00,00) →
    #     REBUILD_WORLDENTITY_V2 → entity NPC_INFO_LARGE → deck zone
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
            queue(
                *set_active_world(sec_index, 1), context=f"{tick_context}:SET_ACTIVE_WORLD_OBS")
            cur_entity = sec_index
            queue(
                ServerProt.SET_NPC_UPDATE_ORIGIN, bytes([0x00, 0x00]),
                context=f"{tick_context}:NPC_ORIGIN_OBS")
            queue(
                *rebuild_world_entity(sec_rebuild),
                context=f"{tick_context}:REBUILD_WORLDENTITY_OBS")
            ni_obs = (sec_npc if sec_npc is not None
                      else EMPTY_NPC_INFO)
            queue(
                ServerProt.NPC_INFO_LARGE_V6, ni_obs,
                context=f"{tick_context}:NPC_INFO_OBS")
            for we_prot, we_payload, we_ctx in sec_zone_packets:
                queue(we_prot, we_payload,
                      context=f"{tick_context}:{we_ctx}")
        for ev_index, ev_packets in (we_events or ()):
            if ev_index != cur_entity:
                queue(
                    *set_active_world(ev_index, 1), context=f"{tick_context}:SET_ACTIVE_WORLD_OBS")
                cur_entity = ev_index
            for we_prot, we_payload, we_ctx in ev_packets:
                queue(we_prot, we_payload,
                      context=f"{tick_context}:{we_ctx}")
        queue(*root_packet, context=f"{tick_context}:SET_ACTIVE_WORLD_ROOT")

    # 6. SERVER_TICK_END
    if include_tick_end:
        queue(*server_tick_end(),
              context=f"{tick_context}:TICK_END")

    packets = b"".join(writer.send_raw(prot, payload, context=context)
                       for prot, payload, context in batch)

    def commit():
        commit_player()
        if we_pending is not None:
            player_info_state._we_pending = None
        if we_sections or we_events:
            player_info_state._we_sections = []
            player_info_state._we_events = []

    after_write(pending, commit)
    return packets


# ===================================================================
#  SELF-TEST — PlayerInfoState tick encoding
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
    assert pi1[3] == 0x01, f"Expected ext info flag 0x01 at byte 3, got 0x{pi1[3]:02x}"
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
