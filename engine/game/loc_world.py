"""
loc_world.py — Dynamic loc state layered over static cache data.

Engine-only after move #15 (door/gate MECHANICS live in
content/generic/locs/door_mechanics.py). This module owns:
  - Zone update wire (UPDATE_ZONE_PARTIAL_FOLLOWS / _ENCLOSED /
    _FULL_FOLLOWS headers, LOC_DEL / LOC_ADD_CHANGE_V2 / LOC_ANIM /
    SOUND_AREA / SYNTH_SOUND builders and senders)
  - LocWorld — the dynamic loc registry (_changes), collision hooks,
    the revert scheduler (process_reverts / schedule_revert), and the
    world-visible swap primitives (move #19): remove_loc / place_loc /
    swap_loc / live_loc_is
  - Loc lookup family (_lookup_loc / _infer_wall_angle /
    _resolve_shape_angle) — click-time shape resolution

Wire formats from rsprot osrs-239. Per-player delivery is owned by
engine/process/player_zone_update_processor.py (Pattern 2).
"""

import logging
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import ServerProt as ServerProt243
from engine.routefinder.loc_collision import toggle_loc
from engine.game.zone_updates import ZoneUpdateQueue
# Canonical packet-send body (batch 1, move #3) — engine ->
# api.player_output is the one blessed upward import direction.
from api.player_output.output import _send

logger = logging.getLogger("rsprox.locworld")


# Per-tick zone update queue (OpenRune ZoneUpdateMap). Game logic
# queues events here; GameServer flushes once per player in post-tick
# via LocWorld.flush_zone_updates(), then clears via
# LocWorld.clear_pending_zone_updates().
_zone_queue = ZoneUpdateQueue()

# Default audible radius for area sounds, in tiles. CHOSEN, not
# extracted — the client's ceiling is 31 (it masks the top 4 bits of the
# field) and the real per-sound values live in code the cache does not
# expose. 10 is roughly a screen's width; tune per caller if a sound
# should carry further.
SOUND_AREA_RANGE = 10

# Zone-prot id for SOUND_AREA inside UPDATE_ZONE_PARTIAL_ENCLOSED.
# Read from the client's own id->prot array (obf `os.ag(I)[Ljj;`), where
# `jj.az` — the constant the SOUND_AREA branch compares against — sits at
# index 14. rsprot's OldSchoolZoneProt says 9; rsprot is wrong here.
# SOUND_AREA is NOT deliverable as a standalone top-level packet in rev
# 239: opcode 32 is in the size table but has no handler, and the
# unhandled-prot fallthrough closes the socket.
ZONE_PROT_SOUND_AREA = 14

# Full-volume plateau radius for area sounds, in tiles. The client
# computes the plateau as (drop_off - 1), so drop_off=1 means NO
# plateau: amplitude decays linearly from the origin tile, over a
# MANHATTAN distance, which makes a nominally 10-tile sound inaudible
# past a couple of tiles diagonally. Half the range keeps the sound
# solid nearby and still fades. Capped at 31 by the client's 5-bit mask.
SOUND_AREA_DROPOFF = 5

# ============================================================================
# Shape / angle constants
# ============================================================================

SHAPE_WALL_STRAIGHT = 0
SHAPE_WALL_DIAGONAL = 9

ANGLE_WEST  = 0
ANGLE_NORTH = 1
ANGLE_EAST  = 2
ANGLE_SOUTH = 3


# ============================================================================
# Zone update packet builders
# ============================================================================

def _pack_coord_in_zone(x, z):
    return ((x & 7) << 4) | (z & 7)


def _pack_loc_properties(shape, angle):
    return ((shape & 0x1F) << 2) | (angle & 3)


def _build_zone_header_at(base_x, base_z, abs_x, abs_z, level):
    """UPDATE_ZONE_PARTIAL_FOLLOWS payload (3 bytes) relative to an
    explicit build-area SW corner. Wire: p1Alt1(zoneZ) + p1(zoneX) +
    p1Alt2(level).

    ROOT world: SW corner is ((build_center >> 3) - 6) << 3 — use
    _build_zone_header. WORLD ENTITY context: SW corner is the
    REBUILD_WORLDENTITY_V4 baseX/baseZ directly, with NO -6 zone shift
    (rsprox SessionTracker: world.rebuild(CoordGrid(0, baseX, baseZ)))."""
    dx = ((abs_x >> 3) << 3) - base_x
    dz = ((abs_z >> 3) << 3) - base_z
    buf = JagBuf(capacity=3)
    buf.p1_alt1(dz & 0xFF)
    buf.p1(dx & 0xFF)
    buf.p1_alt2(level & 0xFF)
    return buf.to_bytes()


def _build_zone_header(session, abs_x, abs_z, level):
    """UPDATE_ZONE_PARTIAL_FOLLOWS payload (3 bytes), root-world build
    area. Wire: p1Alt1(zoneZ) + p1(zoneX) + p1Alt2(level)."""
    ba_x = ((session.build_center_x >> 3) - 6) << 3
    ba_z = ((session.build_center_z >> 3) - 6) << 3
    return _build_zone_header_at(ba_x, ba_z, abs_x, abs_z, level)


def _build_zone_enclosed_header(session, abs_x, abs_z, level):
    """UPDATE_ZONE_PARTIAL_ENCLOSED header (3 bytes) — opcode 105.

    Wire (rev 239): p1Alt2(level) + p1Alt1(zoneZ) + p1Alt1(zoneX).

    Deliberately NOT the same as _build_zone_header: the partial-follows
    header is p1Alt1(zoneZ) + p1(zoneX) + p1Alt2(level). Different field
    ORDER (level first here, last there) and a different transform on
    zoneX (Alt1 here, plain there). Same coordinate convention though —
    the zone's SW corner as a tile coord relative to the build area."""
    ba_x = ((session.build_center_x >> 3) - 6) << 3
    ba_z = ((session.build_center_z >> 3) - 6) << 3
    dx = ((abs_x >> 3) << 3) - ba_x
    dz = ((abs_z >> 3) << 3) - ba_z
    buf = JagBuf(capacity=3)
    buf.p1_alt2(level & 0xFF)
    buf.p1_alt1(dz & 0xFF)
    buf.p1_alt1(dx & 0xFF)
    return buf.to_bytes()


def _build_zone_full_header_at(base_x, base_z, abs_x, abs_z, level):
    """UPDATE_ZONE_FULL_FOLLOWS payload (3 bytes) — opcode 54 —
    relative to an explicit build-area SW corner.
    Wire (rev 239, UpdateZoneFullFollowsEncoder):
      p1Alt3(zoneZ) + p1Alt2(zoneX) + p1(level)

    ROOT world: SW corner is ((build_center >> 3) - 6) << 3 — use
    _build_zone_full_header. WORLD ENTITY context: SW corner is the
    REBUILD_WORLDENTITY_V4 baseX/baseZ directly, NO -6 zone shift
    (same convention as _build_zone_header_at)."""
    dx = ((abs_x >> 3) << 3) - base_x
    dz = ((abs_z >> 3) << 3) - base_z
    buf = JagBuf(capacity=3)
    buf.p1_alt3(dz & 0xFF)
    buf.p1_alt2(dx & 0xFF)
    buf.p1(level & 0xFF)
    return buf.to_bytes()


def _build_zone_full_header(session, abs_x, abs_z, level):
    """UPDATE_ZONE_FULL_FOLLOWS payload (3 bytes), root-world build
    area. Wire: p1Alt3(zoneZ) + p1Alt2(zoneX) + p1(level) — same
    coordinate convention as the partial header, DIFFERENT byte layout
    and per-field transform."""
    ba_x = ((session.build_center_x >> 3) - 6) << 3
    ba_z = ((session.build_center_z >> 3) - 6) << 3
    return _build_zone_full_header_at(ba_x, ba_z, abs_x, abs_z, level)


def _build_loc_del(abs_x, abs_z, shape, angle):
    """LOC_DEL payload (2 bytes).
    Wire: p1(locProps) + p1Alt2(coordInZone)."""
    buf = JagBuf(capacity=2)
    buf.p1(_pack_loc_properties(shape, angle))
    buf.p1_alt2(_pack_coord_in_zone(abs_x, abs_z))
    return buf.to_bytes()


def _build_loc_add_ops(loc_id, abs_x, abs_z, shape, angle,
                       op_flags=31, ops=None):
    """LOC_ADD_CHANGE_V2 with custom opFlags and ops map.

    op_flags: bitmask of visible ops (bit 0 = op1 .. bit 4 = op5).
              31 = all five shown.
    ops:      dict {op_number: text} for overriding cache op text.
              Keys are 1-based (op1=1, op2=2, ...).
              When non-empty the client replaces ALL cache ops with
              only the entries in this map — include every op you want
              to keep visible.
    Wire (rev-239 LocAddChangeV2Encoder):
        p1Alt1(opCount)
        for each op: p1(key-1) + pjstr(text)
        p1Alt3(opFlags)
        p1Alt1(locProps) + p1Alt2(coord) + p2Alt3(id)
    """
    op_list = list((ops or {}).items())
    # 6 base + strings
    capacity = 6 + sum(2 + len(v.encode('ascii', 'replace')) for _, v in op_list)
    buf = JagBuf(capacity=capacity)
    buf.p1_alt1(len(op_list))
    for key, text in op_list:
        buf.p1(key - 1)         # wire is 0-based
        buf.pjstr(text)
    buf.p1_alt3(op_flags & 0xFF)
    buf.p1_alt1(_pack_loc_properties(shape, angle))
    buf.p1_alt2(_pack_coord_in_zone(abs_x, abs_z))
    buf.p2_alt3(loc_id)
    return buf.to_bytes()


def build_loc_add_change(loc_id, x, z, shape, angle, op_flags=31, ops=None,
                         *, revision=239):
    """Return the RSProx location packet and its wire payload."""
    if revision != 243:
        return (ServerProt.LOC_ADD_CHANGE_V2,
                _build_loc_add_ops(loc_id, x, z, shape, angle, op_flags, ops))

    if not 0 <= loc_id <= 0xFFFFFF:
        raise ValueError(f"Location ID out of range: {loc_id}")

    buf = JagBuf(capacity=32)
    coord = _pack_coord_in_zone(x, z)
    properties = _pack_loc_properties(shape, angle)
    overrides = ops or {}
    if loc_id <= 0xFFFF:
        # LocAddChangeV2Decoder
        buf.p1_alt3(op_flags)
        buf.p1_alt1(len(overrides))
        for index, text in overrides.items():
            buf.p1_alt1(index - 1)
            buf.pjstr(text)
        buf.p2_alt1(loc_id)
        buf.p1(coord)
        buf.p1(properties)
        return ServerProt243.LOC_ADD_CHANGE_V2, buf.to_bytes()

    # LocAddChangeV3Decoder
    buf.p1_alt1(properties)
    buf.p1_alt3(coord)
    buf.p1_alt2(len(overrides))
    for index, text in overrides.items():
        buf.p1_alt3(index - 1)
        buf.pjstr(text)
    buf.p1_alt2(op_flags)
    buf.p3(loc_id)
    return ServerProt243.LOC_ADD_CHANGE_V3, buf.to_bytes()


def send_loc_add_ops_to(session, loc_id, x, z, level, shape, angle,
                        op_flags=31, ops=None):
    """Send LOC_ADD_CHANGE_V2 or LOC_ADD_CHANGE_V3 with custom ops."""
    revision = getattr(session.packet_writer, "revision", 239)
    prot, payload = build_loc_add_change(loc_id, x, z, shape, angle, op_flags,
                                         ops, revision=revision)
    _send(session, ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS,
          _build_zone_header(session, x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, prot, payload,
          f"LOC_ADD_OPS({loc_id}@{x},{z} flags={op_flags} ops={ops})")


def _build_loc_anim(abs_x, abs_z, shape, angle, seq_id):
    """LOC_ANIM payload (4 bytes).
    Wire (rev 239, LocAnimEncoder): p1(locProps) + p1Alt3(coord) +
    p2Alt3(seq id)."""
    buf = JagBuf(capacity=4)
    buf.p1(_pack_loc_properties(shape, angle))
    buf.p1_alt3(_pack_coord_in_zone(abs_x, abs_z))
    buf.p2_alt3(seq_id)
    return buf.to_bytes()


def _send_loc_anim_to(session, x, z, level, shape, angle, seq_id):
    """Send LOC_ANIM (with zone header) to ONE session. Same
    single-session pattern as _send_loc_add_to; route through
    ZoneUpdateQueue instead if multi-player broadcast ever matters."""
    _send(session, ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS,
          _build_zone_header(session, x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, ServerProt.LOC_ANIM,
          _build_loc_anim(x, z, shape, angle, seq_id),
          f"LOC_ANIM(seq={seq_id}@{x},{z})")


def send_loc_anim(x, z, level, shape, angle, seq_id):
    """Queue a LOC_ANIM zone event for end-of-tick flush to every
    observer (Pattern 2 — same delivery as loc del/add).  Rope swings
    and other loc one-shot animations.  Transient by design: never
    touches _changes."""
    _zone_queue.queue_loc_anim(x=x, z=z, level=level,
                               shape=shape, angle=angle, seq_id=seq_id)


def _build_synth_sound(synth_id, loops=1, delay=0):
    """SYNTH_SOUND payload (5 bytes). Player-targeted, no zone header needed.
    Wire (rev 239, SynthSoundEncoder): p2(id) + p1(loops) + p2(delay)."""
    buf = JagBuf(capacity=5)
    buf.p2(synth_id)
    buf.p1(loops)
    buf.p2(delay)
    return buf.to_bytes()


def _build_sound_area(synth_id, abs_x, abs_z, range_tiles=SOUND_AREA_RANGE,
                      drop_off=SOUND_AREA_DROPOFF, loops=1, delay=0):
    """SOUND_AREA payload (7 bytes). Zone-local — needs a zone header.

    Wire (rev 239, rsprot SoundAreaEncoder):
      p1Alt3(coordInZone) + p1Alt2(dropOffRange) + p1(range) +
      p1Alt2(delay) + p1Alt1(loops) + p2(id)

    VERIFIED against the rev-239 client, read by read, in the deobbed
    source (class150.method5432, the class249.field3241 branch) and
    independently in the raw bytecode of both fo.dc and the dead clone
    client.rr. The client reads:
      ex()=g1Alt3 coord | ej()=g1Alt2 dropOff | ca()&31=g1 range |
      ej()=g1Alt2 delay | cy()=g1Alt1 loops   | cm()=g2 id
    then calls SoundList.playAreaSound(worldId, id, x, z, range,
    dropOff, loops, delay). Coord unpack is x=(c>>4)&7, z=c&7 plus the
    zone base. This layout is re-scrambled every revision (236/237/238/
    239 all differ) — do not carry it forward to a new rev unchecked.

    loops=0 is silently a no-op in the client, so it is clamped to 1 —
    a caller that means "silent" should not be calling this at all.

    Falloff, from class349.method8972 (verified):
      cutoff  = range << 7          hard: beyond this the sound is dropped
      plateau = (drop_off - 1) << 7 full volume inside this
      dist    = |dx| + |dz| - 128   MANHATTAN, so diagonals cost double
      volume  = areaSoundVolume * (cutoff - dist) / (cutoff - plateau)
    Linear in amplitude, not dB, so x0.1 is effectively silent. Usable
    radius is about (range + 1) / 2 tiles diagonally, NOT `range`.
    drop_off is the plateau, not a cosmetic "origin size" — at 1 there
    is no plateau at all and the sound dies almost immediately. Setting
    drop_off >= range + 1 gives flat full volume then a hard cliff.
    BOTH fields are masked to 5 bits by the client; 31 is the max.
    """
    buf = JagBuf(capacity=7)
    buf.p1_alt3(_pack_coord_in_zone(abs_x, abs_z))
    buf.p1_alt2(drop_off & 0xFF)
    buf.p1(range_tiles & 0x1F)
    buf.p1_alt2(delay & 0xFF)
    buf.p1_alt1(max(1, loops) & 0xFF)
    buf.p2(synth_id & 0xFFFF)
    return buf.to_bytes()


def _send_zone_loc_del(session, x, z, level, shape, angle):
    """Queue a LOC_DEL zone event for end-of-tick flush.

    Pattern 2: no longer broadcasts immediately. GameServer flushes the
    queue to every ready session in post-tick (after PLAYER_INFO
    encoding), so every observer — including one processed earlier in
    the same tick — receives the update exactly once. The `session`
    parameter is vestigial (all callers now pass None): since move
    #19 the only callers are the LocWorld remove_loc/place_loc
    primitives."""
    _zone_queue.queue_loc_del(x=x, z=z, level=level,
                              shape=shape, angle=angle)


def _send_zone_loc_add(session, loc_id, x, z, level, shape, angle):
    """Queue a location add/change for end-of-tick flush.
    See _send_zone_loc_del for the Pattern 2 rationale."""
    _zone_queue.queue_loc_add(loc_id=loc_id, x=x, z=z, level=level,
                              shape=shape, angle=angle)


def _send_sound_area_to(session, synth_id, x, z, level,
                        range_tiles=None, loops=1, delay=0,
                        drop_off=SOUND_AREA_DROPOFF):
    """Send a SOUND_AREA to ONE session, unconditionally.
    Caller does the visibility check.

    Wrapped in UPDATE_ZONE_PARTIAL_ENCLOSED (opcode 105), NOT sent as a
    standalone opcode-32 packet. Opcode 32 exists in the client's size
    table but has no handler in rev 239; it falls through the dispatch
    chain to the unhandled-prot reporter, which closes the socket. That
    was the woodcutting disconnect. Do not "simplify" this back to a
    zone header plus a bare SOUND_AREA."""
    payload = (
        _build_zone_enclosed_header(session, x, z, level)
        + bytes([ZONE_PROT_SOUND_AREA])
        + _build_sound_area(
            synth_id, x, z,
            range_tiles=(SOUND_AREA_RANGE if range_tiles is None
                         else range_tiles),
            drop_off=drop_off, loops=loops, delay=delay))
    _send(session, ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED, payload,
          f"ZONE_ENCLOSED[SOUND_AREA](synth={synth_id}@{x},{z})")


def _send_loc_del_to(session, x, z, level, shape, angle):
    """Send a LOC_DEL (with zone header) to ONE session, unconditionally.
    Caller is responsible for the build-area check."""
    _send(session, ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS,
          _build_zone_header(session, x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, ServerProt.LOC_DEL, _build_loc_del(x, z, shape, angle),
          f"LOC_DEL({x},{z} s={shape} a={angle})")


def _send_zone_reset_to(session, x, z, level):
    """Send an UPDATE_ZONE_FULL_FOLLOWS to ONE session — clears every
    modification in the 8x8 zone containing (x, z) client-side and sets
    the current-zone pointer, so persistent replay can follow.
    Caller is responsible for the build-area check."""
    _send(session, ServerProt.UPDATE_ZONE_FULL_FOLLOWS,
          _build_zone_full_header(session, x, z, level),
          f"ZONE_RESET({x},{z})")


def _send_loc_add_to(session, loc_id, x, z, level, shape, angle):
    """Send a location update with its zone header to one observer."""
    revision = getattr(session.packet_writer, "revision", 239)
    prot, payload = build_loc_add_change(loc_id, x, z, shape, angle,
                                         revision=revision)
    _send(session, ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS,
          _build_zone_header(session, x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, prot, payload, f"LOC_ADD({loc_id}@{x},{z} s={shape} a={angle})")


def _send_synth_sound(session, synth_id):
    """Send SYNTH_SOUND — player-targeted sound, no zone header needed."""
    _send(session, ServerProt.SYNTH_SOUND,
          _build_synth_sound(synth_id),
          f"SYNTH_SOUND(synth={synth_id})")


# ============================================================================
# Loc placement lookup
# ============================================================================

def _lookup_loc(loc_world, x, z, level, loc_id=None):
    """Returns (shape, angle) from dynamic changes or static cache, or (None, None).
    If loc_id is given, only matches entries with that loc_id.

    Click-time SHAPE RESOLUTION: deleted dynamic entries deliberately
    fall through to the static cache (and loc_angles answers last),
    because the clicked loc's geometry is wanted even mid-swap.

    MUST NOT MERGE with LocWorld.live_loc_is. Used as a liveness test,
    that same fall-through wrongly reports an already-swapped loc as
    still present. live_loc_is answers "is this id still the live loc
    here"; this answers "what shape/angle does the loc I clicked
    have". Keep both."""
    for layer in range(4):
        entry = loc_world._changes.get((x, z, level, layer))
        if entry is not None:
            if entry.get("deleted"):
                continue  # loc was removed — fall through to static
            if loc_id is None or entry.get("id") == loc_id:
                return (entry["shape"], entry["angle"])
    static = getattr(loc_world, 'static_locs', None)
    if static:
        if loc_id is not None:
            entry = static.get((x, z, level, loc_id))
            if entry is not None:
                return (entry["shape"], entry["angle"])
        else:
            # Fallback: scan for any wall loc at this tile (legacy compat)
            for key, entry in static.items():
                if key[0] == x and key[1] == z and key[2] == level:
                    return (entry["shape"], entry["angle"])
    # loc_angles indexes ALL shapes (trapdoors, centrepieces, etc.)
    # that static_locs (walls only) misses.
    loc_angles = getattr(loc_world, 'loc_angles', None)
    if loc_angles and loc_id is not None:
        entry = loc_angles.get((x, z, level, loc_id))
        if entry is not None:
            return entry  # (shape, angle) tuple
    return (None, None)


def _infer_wall_angle(collision, x, z, level):
    """Infer wall angle from collision flags. Fallback when static_locs misses."""
    from engine.routefinder.collision_flags import WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST
    flags = collision.get(x, z, level)
    if flags & WALL_WEST:  return ANGLE_WEST
    if flags & WALL_NORTH: return ANGLE_NORTH
    if flags & WALL_EAST:  return ANGLE_EAST
    if flags & WALL_SOUTH: return ANGLE_SOUTH
    return ANGLE_WEST


def _resolve_shape_angle(loc_world, x, z, level, loc_id=None):
    """Get (shape, angle), falling back to collision inference."""
    shape, angle = _lookup_loc(loc_world, x, z, level, loc_id)
    if shape is None:
        shape = SHAPE_WALL_STRAIGHT
        angle = _infer_wall_angle(loc_world.collision, x, z, level)
    return shape, angle


# ============================================================================
# LocWorld — tracks dynamic loc changes on top of static cache data
# ============================================================================

class LocWorld:
    """Registry of dynamic loc changes (opened doors, etc.)."""

    REVERT_TICKS = 500   # auto-close after 5 min (same as rsmod)

    def __init__(self, collision, loc_types):
        self.collision = collision
        self.loc_types = loc_types
        # (x, z, level, layer) → {id, shape, angle}  or  None (deleted)
        self._changes = {}
        # static_locs set externally by GameServer from map_loader
        self.static_locs = {}
        # loc_angles: (x,z,level,id) → (shape, angle) for ALL shapes.
        # Fallback for _lookup_loc when static_locs (walls only) misses.
        self.loc_angles = {}
        # Auto-close queue: list of (revert_tick, key, revert_fn).
        # key = (x, z, level, layer, loc_id, angle) of the loc being
        # reverted — used to REPLACE a pending revert when the same loc
        # is re-scheduled (rsmod LocRepository removeExisting).
        self._revert_queue = []
        # mapClock as of the last process_reverts call — used by
        # schedule_revert. Scheduling happens in preTick (door
        # handlers), the update in postTick, so timers run
        # REVERT_TICKS +/- 1 tick.
        self._current_tick = 0

    @staticmethod
    def _shape_to_layer(shape):
        if shape in (0, 1, 2, 3, 9): return 0
        if shape in (4, 5, 6, 7, 8): return 1
        if shape in (10, 11):        return 2
        if shape == 22:              return 3
        return 2

    def _get_loc_type(self, loc_id):
        return self.loc_types.get(loc_id, {
            "width": 1, "length": 1, "block_walk": 1,
            "block_range": False, "break_route_finding": False,
        })

    def loc_del(self, x, z, level, loc_id, shape, angle):
        lt = self._get_loc_type(loc_id)
        toggle_loc(self.collision, x, z, level,
                   width=lt["width"], length=lt["length"],
                   shape=shape, angle=angle,
                   block_walk=lt["block_walk"], block_range=lt["block_range"],
                   break_route_finding=lt["break_route_finding"], add=False)
        layer = self._shape_to_layer(shape)
        self._changes[(x, z, level, layer)] = {
            "deleted": True, "id": loc_id, "shape": shape, "angle": angle,
        }

    def loc_add(self, x, z, level, loc_id, shape, angle):
        lt = self._get_loc_type(loc_id)
        toggle_loc(self.collision, x, z, level,
                   width=lt["width"], length=lt["length"],
                   shape=shape, angle=angle,
                   block_walk=lt["block_walk"], block_range=lt["block_range"],
                   break_route_finding=lt["break_route_finding"], add=True)
        layer = self._shape_to_layer(shape)
        self._changes[(x, z, level, layer)] = {
            "id": loc_id, "shape": shape, "angle": angle,
        }

    def process_reverts(self, current_tick, all_sessions):
        """World postTick step (rsmod locRepo.processDurations, run from
        WorldPostTickProcess BEFORE playerPostTick): fires expired loc
        reverts. Runs before the per-player encode loop so a fired
        revert's zone events flush to observers the same tick."""
        self._current_tick = current_tick
        still_pending = []
        for revert_tick, key, revert_fn in self._revert_queue:
            if current_tick >= revert_tick:
                revert_fn(all_sessions)
            else:
                still_pending.append((revert_tick, key, revert_fn))
        self._revert_queue = still_pending

    def schedule_revert(self, key, revert_fn, ticks=None):
        """Schedule revert_fn to fire REVERT_TICKS from now. Any pending
        revert for the same key is REPLACED (rsmod LocRepository
        removeExisting: re-opening a door restarts its timer instead of
        leaving a stale early-firing one)."""
        self._revert_queue = [(t, k, f) for (t, k, f) in self._revert_queue
                              if k != key]
        if ticks is None:
            ticks = self.REVERT_TICKS
        self._revert_queue.append(
            (self._current_tick + ticks, key, revert_fn))

    # ------------------------------------------------------------------
    # Pattern 2 delivery moved to engine/process/
    # player_zone_update_processor.py (OpenRune
    # PlayerZoneUpdateProcessor.kt). LocWorld keeps only state
    # (_changes) and the module-level transient queue (_zone_queue);
    # the processor owns all per-player delivery: transient flush,
    # zone resets, persistent replay, and end-of-tick queue clear.

    # ------------------------------------------------------------------
    # World-visible swap primitives (move #19). Content callers use
    # these instead of the loc_del/loc_add + _send_zone_* module
    # privates. Deliberately OUTSIDE this API: toa_instance (raw
    # _changes writes + per-session _send_*_to senders —
    # instance-party-scoped delivery), commands.py debug senders
    # (test wire, not state), training_dummy (read-only).

    def remove_loc(self, x, z, level, loc_id, shape, angle):
        """Remove a loc world-visibly: collision toggle + _changes
        deleted marker (loc_del), plus a queued zone LOC_DEL flushed
        to every observer end-of-tick by
        player_zone_update_processor."""
        self.loc_del(x, z, level, loc_id, shape, angle)
        _send_zone_loc_del(None, x, z, level, shape, angle)

    def place_loc(self, x, z, level, loc_id, shape, angle):
        """Place a loc world-visibly: collision toggle + _changes
        entry (loc_add), plus a queued zone LOC_ADD_CHANGE_V2. An add
        OVERWRITES a deleted marker on the same layer — which is
        exactly the in-place swap case."""
        self.loc_add(x, z, level, loc_id, shape, angle)
        _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    def clear_rect(self, x0, z0, x1, z1):
        """Remove all dynamic loc changes inside tile rect [x0,x1)×[z0,z1)
        across every level.  Used by instance teardown to sweep stale
        _changes / loc_angles / static_locs entries before the
        InstanceRegionManager.free() pass clears collision zones."""
        to_del = [k for k in self._changes
                  if x0 <= k[0] < x1 and z0 <= k[1] < z1]
        for k in to_del:
            del self._changes[k]
        to_del = [k for k in self.loc_angles
                  if x0 <= k[0] < x1 and z0 <= k[1] < z1]
        for k in to_del:
            del self.loc_angles[k]
        to_del = [k for k in self.static_locs
                  if x0 <= k[0] < x1 and z0 <= k[1] < z1]
        for k in to_del:
            del self.static_locs[k]

    def swap_loc(self, x, z, level, from_id, from_shape, from_angle,
                 to_id, to_x=None, to_z=None, to_shape=None,
                 to_angle=None):
        """remove_loc(from...) then place_loc(to...).

        The to_* fields default to the from-side values — the
        gathering in-place case (tree → stump on the same tile, same
        shape/angle). Doors pass a translated position and turned
        angle.

        Ordering: relative to the old inline dance
        (del, add, zdel, zadd) this runs (del, zdel, add, zadd) —
        behaviour-identical, since zone events queue and flush in
        insertion order, preserving del-before-add. Do NOT use for
        gate halves: a gate half's opened position can overlap the
        other half's current tile, so both dels must land before
        either add — gates sequence remove_loc/remove_loc/
        place_loc/place_loc explicitly.
        """
        self.remove_loc(x, z, level, from_id, from_shape, from_angle)
        self.place_loc(x if to_x is None else to_x,
                       z if to_z is None else to_z,
                       level, to_id,
                       from_shape if to_shape is None else to_shape,
                       from_angle if to_angle is None else to_angle)

    def live_loc_is(self, x, z, level, loc_id):
        """(shape, angle) if loc_id is STILL the live loc on this
        tile, else (None, None). The liveness query (move #19);
        body lifted verbatim from gathering_loc._placed.

        Order: the static placement (loc_angles) anchors the expected
        layer; a dynamic change on that layer overrides it — deleted
        or a different id means the loc is gone/swapped. Absent a
        static placement (dynamically spawned loc), a non-deleted
        dynamic id-match on any layer answers.

        MUST NOT MERGE with _lookup_loc. Its deleted-entry-falls-
        through-to-static behaviour is click-time shape resolution;
        used as a liveness test it wrongly reports a swapped loc as
        still present (loc_angles keeps answering for the original
        long after the swap — only _changes records it). That was
        the no-op idempotency-guard bug gathering hit; see the
        cross-reference on _lookup_loc.
        """
        placed = (getattr(self, "loc_angles", None) or {}).get(
            (x, z, level, loc_id))
        if placed is None:
            # Dynamically spawned loc, absent from the map data.
            for layer in range(4):
                e = self._changes.get((x, z, level, layer))
                if (e is not None and not e.get("deleted")
                        and e.get("id") == loc_id):
                    return (e["shape"], e["angle"])
            return (None, None)
        shape, angle = placed
        e = self._changes.get(
            (x, z, level, self._shape_to_layer(shape)))
        if e is not None and (e.get("deleted")
                              or e.get("id") != loc_id):
            return (None, None)         # swapped / removed
        return (shape, angle)
