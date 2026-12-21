"""
loc_world.py — Dynamic loc state layered over static cache data.

Engine-only (shared door state lives in api/locs/door_state.py;
content-specific rules live in content/generic/locs/door_mechanics.py).
This module owns:
  - Zone update delivery using net.zone_codecs and net.effect_codecs
  - LocWorld — the dynamic loc registry (_changes), collision hooks,
    the revert scheduler (process_reverts / schedule_revert), and the
    world-visible swap primitives (move #19): remove_loc / place_loc /
    swap_loc / live_loc_is
  - Loc lookup family (_lookup_loc / _infer_wall_angle /
    _resolve_shape_angle) — click-time shape resolution

Zone wire formats from RSProx revision 243. Per-player delivery is owned by
engine/process/player_zone_update_processor.py (Pattern 2).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from net.effect_codecs import synth_sound
from net import zone_codecs as zones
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
# Root-world origins are six zones behind the build centre. Entity
# worlds pass their own southwest origin directly to the same codecs.
def _build_origin(session):
    return ((session.build_center_x >> 3) - 6) << 3, ((session.build_center_z >> 3) - 6) << 3


def send_loc_add_ops_to(session, loc_id, x, z, level, shape, angle,
                        op_flags=31, ops=None):
    """Send LOC_ADD_CHANGE_V3 or LOC_ADD_CHANGE_V4 with custom ops."""
    prot, payload = zones.build_loc_add_change(loc_id, x, z, shape, angle, op_flags, ops)
    _send(session, *zones.partial_header(*_build_origin(session), x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, prot, payload,
          f"LOC_ADD_OPS({loc_id}@{x},{z} flags={op_flags} ops={ops})")


def _send_loc_anim_to(session, x, z, level, shape, angle, seq_id):
    """Send LOC_ANIM (with zone header) to ONE session. Same
    single-session pattern as _send_loc_add_to; route through
    ZoneUpdateQueue instead if multi-player broadcast ever matters."""
    _send(session, *zones.partial_header(*_build_origin(session), x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, *zones.loc_anim(x, z, shape, angle, seq_id),
          f"LOC_ANIM(seq={seq_id}@{x},{z})")


def send_loc_anim(x, z, level, shape, angle, seq_id):
    """Queue a LOC_ANIM zone event for end-of-tick flush to every
    observer (Pattern 2 — same delivery as loc del/add).  Rope swings
    and other loc one-shot animations.  Transient by design: never
    touches _changes."""
    _zone_queue.queue_loc_anim(x=x, z=z, level=level,
                               shape=shape, angle=angle, seq_id=seq_id)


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

    Uses the nested SOUND_AREA index in UPDATE_ZONE_PARTIAL_ENCLOSED_V2.
    """
    radius = SOUND_AREA_RANGE if range_tiles is None else range_tiles
    sound = zones.area_sound(synth_id, x, z, radius, drop_off, loops, delay)
    _send(session, *zones.enclosed_sound(*_build_origin(session), x, z, level, sound),
          f"ZONE_ENCLOSED[SOUND_AREA](synth={synth_id}@{x},{z})")


def _send_loc_del_to(session, x, z, level, shape, angle):
    """Send a LOC_DEL (with zone header) to ONE session, unconditionally.
    Caller is responsible for the build-area check."""
    _send(session, *zones.partial_header(*_build_origin(session), x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, *zones.loc_del(x, z, shape, angle),
          f"LOC_DEL({x},{z} s={shape} a={angle})")


def _send_zone_reset_to(session, x, z, level):
    """Send an UPDATE_ZONE_FULL_FOLLOWS_V2 to ONE session — clears every
    modification in the 8x8 zone containing (x, z) client-side and sets
    the current-zone pointer, so persistent replay can follow.
    Caller is responsible for the build-area check."""
    _send(session, *zones.full_header(*_build_origin(session), x, z, level),
          f"ZONE_RESET({x},{z})")


def _send_loc_add_to(session, loc_id, x, z, level, shape, angle):
    """Send a location update with its zone header to one observer."""
    prot, payload = zones.build_loc_add_change(loc_id, x, z, shape, angle)
    _send(session, *zones.partial_header(*_build_origin(session), x, z, level), f"ZONE_HDR({x},{z})")
    _send(session, prot, payload, f"LOC_ADD({loc_id}@{x},{z} s={shape} a={angle})")


def _send_synth_sound(session, synth_id):
    """Send SYNTH_SOUND — player-targeted sound, no zone header needed."""
    _send(session, *synth_sound(synth_id),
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


@dataclass(slots=True)
class _Revert:
    due: int
    tiles: tuple[tuple[int, int], ...]
    expire: Callable
    discard: Callable | None


@dataclass(frozen=True, slots=True, eq=False)
class LocPlacement:
    _world: "LocWorld"
    _key: tuple[int, int, int, int]
    _entry: dict

    def remove(self):
        if self._world._changes.get(self._key) is not self._entry:
            return False
        x, z, level, _ = self._key
        loc = self._entry
        self._world.remove_loc(x, z, level, loc["id"], loc["shape"], loc["angle"])
        return True


class LocWorld:
    """Registry of dynamic loc changes (opened doors, etc.)."""

    REVERT_TICKS = 500   # auto-close after 5 min (same as rsmod)

    def __init__(self, collision, loc_types):
        self.collision = collision
        self.loc_types = loc_types
        # (x, z, level, layer) → {id, shape, angle}  or  None (deleted)
        self._changes = {}
        self._visual_changes = {}
        # static_locs set externally by GameServer from map_loader
        self.static_locs = {}
        # loc_angles: (x,z,level,id) → (shape, angle) for ALL shapes.
        # Fallback for _lookup_loc when static_locs (walls only) misses.
        self.loc_angles = {}
        self._revert_queue = {}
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
        key = (x, z, level, self._shape_to_layer(shape))
        self.cancel_revert(key)
        self._changes[key] = {
            "deleted": True, "id": loc_id, "shape": shape, "angle": angle,
        }

    def loc_add(self, x, z, level, loc_id, shape, angle):
        lt = self._get_loc_type(loc_id)
        toggle_loc(self.collision, x, z, level,
                   width=lt["width"], length=lt["length"],
                   shape=shape, angle=angle,
                   block_walk=lt["block_walk"], block_range=lt["block_range"],
                   break_route_finding=lt["break_route_finding"], add=True)
        key = (x, z, level, self._shape_to_layer(shape))
        self.cancel_revert(key)
        self._changes[key] = {
            "id": loc_id, "shape": shape, "angle": angle,
        }

    def begin_cycle(self, tick):
        self._current_tick = tick

    def process_reverts(self, current_tick, all_sessions):
        self._current_tick = current_tick
        due = [(key, change) for key, change in self._revert_queue.items() if change.due <= current_tick]
        for key, change in due:
            if self._revert_queue.get(key) is change:
                del self._revert_queue[key]
                change.expire(all_sessions)

    def schedule_revert(self, key, revert_fn, ticks=None, *, tiles, discard=None):
        self.cancel_revert(key)
        due = self._current_tick + (self.REVERT_TICKS if ticks is None else ticks)
        self._revert_queue[key] = _Revert(due, tuple(tiles), revert_fn, discard)

    def cancel_revert(self, key):
        self._revert_queue.pop(key, None)

    def remaining_ticks(self, x, z, level, shape):
        change = self._revert_queue.get((x, z, level, self._shape_to_layer(shape)))
        return None if change is None else max(0, change.due - self._current_tick)

    def visual_changes(self):
        """World loc state and the short-lived, client-only overlays above it."""
        changes = self._changes | self._visual_changes if self._visual_changes else self._changes
        return changes.items()

    def begin_loc_overlay(self, removed, displayed):
        """Change the visible locs while leaving routing and interaction on the base map."""
        for loc_id, x, z, level, shape, angle in removed:
            key = (x, z, level, self._shape_to_layer(shape))
            self._visual_changes[key] = dict(id=loc_id, shape=shape, angle=angle, deleted=True)
            _send_zone_loc_del(None, x, z, level, shape, angle)
        for loc_id, x, z, level, shape, angle in displayed:
            key = (x, z, level, self._shape_to_layer(shape))
            self._visual_changes[key] = dict(id=loc_id, shape=shape, angle=angle)
            _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    def end_loc_overlay(self, restored, displayed):
        restored_slots = {(x, z, level, self._shape_to_layer(shape))
                          for _, x, z, level, shape, _ in restored}
        for _, x, z, level, shape, angle in displayed:
            key = (x, z, level, self._shape_to_layer(shape))
            self._visual_changes.pop(key, None)
            if key not in restored_slots:
                _send_zone_loc_del(None, x, z, level, shape, angle)
        for loc_id, x, z, level, shape, angle in restored:
            key = (x, z, level, self._shape_to_layer(shape))
            self._visual_changes.pop(key, None)
            _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    @staticmethod
    def play_loc_sound(x, z, level, sound_id, viewers, radius=0):
        broadcast_radius = max(15, radius + 1)
        for viewer in viewers:
            if viewer.cur_level == level and max(abs(viewer.cur_x - x),
                                                abs(viewer.cur_z - z)) <= broadcast_radius:
                _send_sound_area_to(viewer, sound_id, x, z, level, range_tiles=radius, drop_off=0)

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

    def place_loc(self, x, z, level, loc_id, shape, angle, *, duration=None, on_despawn=None):
        self.loc_add(x, z, level, loc_id, shape, angle)
        _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)
        key = (x, z, level, self._shape_to_layer(shape))
        placement = LocPlacement(self, key, self._changes[key])
        if duration is None:
            return placement

        def expire(viewers):
            if placement.remove() and on_despawn is not None:
                on_despawn(viewers)

        self.schedule_revert(key, expire, duration, tiles=((x, z),))
        return placement

    def swap_if_live(self, x, z, level, original, replacement, *, duration=None):
        shape, angle = self.live_loc_is(x, z, level, original)
        if shape is None:
            return None

        def restore(_):
            self.place_loc(x, z, level, original, shape, angle)

        self.remove_loc(x, z, level, original, shape, angle)
        self.place_loc(x, z, level, replacement, shape, angle, duration=duration, on_despawn=restore)
        return shape, angle

    def clear_rect(self, x0, z0, x1, z1):
        for key, change in list(self._revert_queue.items()):
            if any(x0 <= x < x1 and z0 <= z < z1 for x, z in change.tiles):
                self.cancel_revert(key)
                if change.discard is not None:
                    change.discard()
        for index in (self._changes, self._visual_changes):
            for key in [k for k in index if x0 <= k[0] < x1 and z0 <= k[1] < z1]:
                del index[key]
        _zone_queue.clear_rect(x0, z0, x1, z1)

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

    def dynamic_locs_at(self, x, z, level):
        """Yield live server-added locs at this tile, excluding visual overlays."""
        for layer in range(4):
            entry = self._changes.get((x, z, level, layer))
            if entry is not None and not entry.get("deleted"):
                yield entry["id"], entry["shape"], entry["angle"]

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
        if e is not None:
            if e.get("deleted") or e.get("id") != loc_id:
                return (None, None)  # swapped / removed
            return (e["shape"], e["angle"])
        return (shape, angle)
