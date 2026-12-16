"""Dynamic scenery, collision, timed reverts and visual overlays."""
import logging
from net.effect_codecs import synth_sound
from net import zone_codecs as zones
from engine.game.loc.loc_angle import LocAngle
from engine.game.loc.loc_entity import LocEntity
from engine.game.loc.loc_info import LocInfo
from engine.game.loc.loc_shape import LocShape
from engine.game.loc.loc_zone_key import LocZoneKey
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.game.map.zone_loc_map import ZoneLocMap
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.loc.loc_layer_constants import LocLayerConstants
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

DELETED_LOC_ID = LocEntity.NULL.id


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
    for entity in loc_world.dynamic_locs_at(x, z, level):
        if loc_id is None or entity.id == loc_id:
            return entity.shape, entity.angle
    if loc_id is not None:
        return loc_world.loc_angles.get((x, z, level, loc_id), (None, None))
    coords = CoordGrid.from_coords(x, z, level)
    for layer in (LocLayerConstants.WALL, LocLayerConstants.GROUND):
        loc = loc_world.loc_zones.map_locs.find_layer(coords, layer)
        if loc is not None:
            return loc.shape_id, loc.angle_id
    return (None, None)


def _infer_wall_angle(collision, x, z, level):
    """Infer wall angle from collision flags. Fallback when the placement index misses."""
    from engine.routefinder.collision_flags import WALL_NORTH, WALL_SOUTH, WALL_EAST, WALL_WEST
    flags = collision.get(x, z, level)
    if flags & WALL_WEST:  return LocAngle.West.id
    if flags & WALL_NORTH: return LocAngle.North.id
    if flags & WALL_EAST:  return LocAngle.East.id
    if flags & WALL_SOUTH: return LocAngle.South.id
    return LocAngle.West.id


def _resolve_shape_angle(loc_world, x, z, level, loc_id=None):
    """Get (shape, angle), falling back to collision inference."""
    shape, angle = _lookup_loc(loc_world, x, z, level, loc_id)
    if shape is None:
        shape = LocShape.WallStraight.id
        angle = _infer_wall_angle(loc_world.collision, x, z, level)
    return shape, angle


# ============================================================================
# LocWorld — tracks dynamic loc changes on top of static cache data
# ============================================================================

class LocWorld:
    """Registry of dynamic loc changes (opened doors, etc.)."""

    REVERT_TICKS = 500   # auto-close after 5 min (same as rsmod)

    def __init__(self, collision, loc_types, *, loc_zones=None):
        self.collision = collision
        self.loc_types = loc_types
        self.loc_zones = loc_zones if loc_zones is not None else LocZoneStorage()
        self._overlays = ZoneLocMap()
        # Exact-id index shared with the loader for legacy click and instance lookups.
        self.loc_angles = {}
        # Auto-close queue: list of (revert_tick, key, revert_fn).
        # key = (x, z, level, layer, loc_id, angle) of the loc being
        # reverted — used to REPLACE a pending revert when the same loc
        # is re-scheduled (rsmod LocRepository removeExisting).
        self._revert_queue = []
        # Tick number of the snapshot that will publish changes made this cycle.
        self._current_tick = 0

    def spawned_at(self, x, z, level, layer):
        if not (0 <= x < CoordGrid.MAP_WIDTH and 0 <= z < CoordGrid.MAP_LENGTH):
            return None
        coords = CoordGrid.from_coords(x, z, level)
        loc = self.loc_zones.spawned_locs.find_layer(coords, layer)
        return loc if loc is not None and loc.id != DELETED_LOC_ID else None

    def _get_loc_type(self, loc_id):
        return self.loc_types.get(loc_id, {
            "width": 1, "length": 1, "block_walk": 1,
            "block_range": False, "break_route_finding": False,
        })

    def _toggle_collision(self, loc, add):
        lt = self._get_loc_type(loc.id)
        toggle_loc(self.collision, loc.coords.x, loc.coords.z, loc.coords.level,
                   width=lt["width"], length=lt["length"],
                   shape=loc.shape_id, angle=loc.angle_id,
                   block_walk=lt["block_walk"], block_range=lt["block_range"],
                   break_route_finding=lt["break_route_finding"], add=add)

    def loc_del(self, x, z, level, loc_id, shape, angle):
        loc = LocInfo.from_parts(CoordGrid.from_coords(x, z, level), loc_id, shape, angle)
        spawned = self.loc_zones.spawned_locs
        previous = spawned.find_layer(loc.coords, loc.layer)
        if previous is not None:
            if previous != loc:
                return False
            spawned.remove(loc.coords, loc.layer)
            self._toggle_collision(loc, False)
            original = self.loc_zones.map_locs.find_layer(loc.coords, loc.layer)
            if original is not None:
                self._toggle_collision(original, True)
            elif self.loc_angles.get((x, z, level, loc_id)) == (shape, angle):
                # Region copies still use the exact-id placement index.
                spawned.put(LocInfo(loc.layer, loc.coords, loc.entity.copy(id=DELETED_LOC_ID)))
            return True
        if loc not in self.loc_zones.map_locs and self.loc_angles.get((x, z, level, loc_id)) != (shape, angle):
            return False
        self._toggle_collision(loc, False)
        spawned.put(LocInfo(loc.layer, loc.coords, loc.entity.copy(id=DELETED_LOC_ID)))
        return True

    def loc_add(self, x, z, level, loc_id, shape, angle):
        loc = LocInfo.from_parts(CoordGrid.from_coords(x, z, level), loc_id, shape, angle)
        if loc.id == DELETED_LOC_ID:
            raise ValueError("The deleted loc id is reserved")
        previous = self.spawned_at(x, z, level, loc.layer)
        if previous is not None:
            self._toggle_collision(previous, False)
        if loc in self.loc_zones.map_locs:
            self.loc_zones.spawned_locs.remove(loc.coords, loc.layer)
        else:
            self.loc_zones.spawned_locs.put(loc)
        self._toggle_collision(loc, True)

    def begin_cycle(self, tick):
        self._current_tick = tick

    def process_reverts(self, current_tick, all_sessions):
        """Expire locs before the per-player zone output for this tick."""
        self._current_tick = current_tick
        if not self._revert_queue:
            return
        due = [entry for entry in self._revert_queue if entry[0] <= current_tick]
        for entry in due:
            if entry in self._revert_queue:
                self._revert_queue.remove(entry)
                entry[2](all_sessions)

    def schedule_revert(self, key, revert_fn, ticks=None):
        """Schedule or replace a revert relative to the current world update."""
        self.cancel_revert(key)
        if ticks is None:
            ticks = self.REVERT_TICKS
        self._revert_queue.append((self._current_tick + ticks, key, revert_fn))

    def cancel_revert(self, key):
        self._revert_queue = [(at, saved_key, fn) for at, saved_key, fn in self._revert_queue
                              if saved_key != key]

    def visual_changes(self, zone: ZoneKey):
        """Visual-only overlays take priority over spawned scenery in the same slot."""
        entries = self.loc_zones.spawned_locs.get(zone)
        overlays = self._overlays.get(zone)
        if overlays:
            entries = (entries or {}) | overlays
        if not entries:
            return
        base = zone.to_coords()
        for packed, value in entries.items():
            key = LocZoneKey(packed)
            yield LocInfo(key.layer, base.translate(key.x, key.z), LocEntity(value))

    def begin_loc_overlay(self, removed, displayed):
        """Show temporary scenery without changing collision or interaction targets."""
        for _, x, z, level, shape, angle in removed:
            loc = LocInfo.from_parts(CoordGrid.from_coords(x, z, level), DELETED_LOC_ID, shape, angle)
            self._overlays.put(loc)
            _send_zone_loc_del(None, x, z, level, shape, angle)
        for loc_id, x, z, level, shape, angle in displayed:
            loc = LocInfo.from_parts(CoordGrid.from_coords(x, z, level), loc_id, shape, angle)
            self._overlays.put(loc)
            _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    def end_loc_overlay(self, restored, displayed):
        restored_slots = {(x, z, level, LocLayerConstants.of(shape))
                          for _, x, z, level, shape, _ in restored}
        for _, x, z, level, shape, angle in displayed:
            layer = LocLayerConstants.of(shape)
            self._overlays.remove(CoordGrid.from_coords(x, z, level), layer)
            if (x, z, level, layer) not in restored_slots:
                _send_zone_loc_del(None, x, z, level, shape, angle)
        for loc_id, x, z, level, shape, angle in restored:
            self._overlays.remove(CoordGrid.from_coords(x, z, level), LocLayerConstants.of(shape))
            _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    @staticmethod
    def play_loc_sound(x, z, level, sound_id, viewers, radius=0):
        broadcast_radius = max(15, radius + 1)
        for viewer in viewers:
            if viewer.cur_level == level and max(abs(viewer.cur_x - x),
                                                abs(viewer.cur_z - z)) <= broadcast_radius:
                _send_sound_area_to(viewer, sound_id, x, z, level, range_tiles=radius, drop_off=0)

    def remove_loc(self, x, z, level, loc_id, shape, angle):
        if not self.loc_del(x, z, level, loc_id, shape, angle):
            return False
        coords = CoordGrid.from_coords(x, z, level)
        layer = LocLayerConstants.of(shape)
        original = self.loc_zones.map_locs.find_layer(coords, layer)
        if original is not None and self.loc_zones.spawned_locs.find_layer(coords, layer) is None:
            _send_zone_loc_add(None, original.id, x, z, level, original.shape_id, original.angle_id)
        else:
            _send_zone_loc_del(None, x, z, level, shape, angle)
        return True

    def place_loc(self, x, z, level, loc_id, shape, angle):
        self.loc_add(x, z, level, loc_id, shape, angle)
        _send_zone_loc_add(None, loc_id, x, z, level, shape, angle)

    def clear_rect(self, x0, z0, x1, z1):
        """Clear instance placements across all levels before releasing the region."""
        self.loc_zones.spawned_locs.clear_rect(x0, z0, x1, z1)
        self._overlays.clear_rect(x0, z0, x1, z1)
        for key in list(self.loc_angles):
            if x0 <= key[0] < x1 and z0 <= key[1] < z1:
                del self.loc_angles[key]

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
        dest = CoordGrid.from_coords(x if to_x is None else to_x, z if to_z is None else to_z, level)
        target = LocInfo.from_parts(dest, to_id, from_shape if to_shape is None else to_shape,
                                    from_angle if to_angle is None else to_angle)
        if target.id == DELETED_LOC_ID:
            raise ValueError("The deleted loc id is reserved")
        if not self.remove_loc(x, z, level, from_id, from_shape, from_angle):
            return
        self.place_loc(dest.x, dest.z, level, target.id, target.shape_id, target.angle_id)

    def dynamic_locs_at(self, x, z, level):
        """Yield live server-added locs at this tile, excluding visual overlays."""
        for layer in range(4):
            loc = self.spawned_at(x, z, level, layer)
            if loc is not None:
                yield loc.entity

    def live_loc_is(self, x, z, level, loc_id):
        """Unlike click geometry, a replaced or deleted placement cannot be acted on."""
        for entity in self.dynamic_locs_at(x, z, level):
            if entity.id == loc_id:
                return entity.shape, entity.angle
        placed = self.loc_angles.get((x, z, level, loc_id))
        if placed is None:
            return None, None
        layer = LocLayerConstants.of(placed[0])
        coords = CoordGrid.from_coords(x, z, level)
        if self.loc_zones.spawned_locs.find_layer(coords, layer) is not None:
            return None, None
        return placed
