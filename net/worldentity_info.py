"""
net/worldentity_info.py — World entity system (boat rendering).

Makes boats visible at their world position and handles the per-tick
WORLDENTITY_INFO_V7 broadcast. The client sees the boat from shore,
and when the player boards, the world entity sub-scene is where they
stand.

Ported from rsprot osrs-239 WorldEntityInfo + WorldEntityAvatar +
encodeAngledCoordFine. Deck rebuilds are encoded in net/rebuild_r243.py.

Install: net/worldentity_info.py
"""

import logging
from net.observer_updates import after_write
from net.protocol_defs_r243 import ServerProt
from net.worldentity_codecs import encode_worldentity_info

logger = logging.getLogger("rsprox.worldentity")


# ═══════════════════════════════════════════════════════════════════
# Per-observer tracker
# ═══════════════════════════════════════════════════════════════════

class WorldEntityTracker:
    """Per-session: which world entities this observer is tracking.

    SL6a: multi-entity for real. `order` is client slot order
    (insertion order — the capture's three-actives packet is 935,
    944, 911: tracking order, not index order). `own_index` marks
    the rider's own boat: seeded at embark, torn down by count-trim
    at disembark, NEVER touched by the per-tick selection scan.
    `pending_adds` / `pending_removals` are filled by select_boats()
    and consumed by build_worldentity_packets() the same tick."""
    __slots__ = ("order", "last", "rebuilt", "own_index",
                 "pending_adds", "pending_removals", "allocations", "selection", "seed")

    def __init__(self):
        self.allocations = {}  # Client slot -> allocation token, without retaining sessions.
        self.selection = {}
        self.seed = None
        self.order = []       # [index, ...] — client slot order
        self.last = {}        # index -> (fine_x, fine_z, level, angle)
        self.rebuilt = set()  # indices that have had REBUILD sent
        self.own_index = None       # the rider's own boat (or None)
        self.pending_adds = []      # scan: enters this tick
        self.pending_removals = []  # scan: leaves this tick

    def reset(self):
        self.allocations.clear()
        self.selection.clear()
        self.seed = None
        self.order.clear()
        self.last.clear()
        self.rebuilt.clear()
        self.own_index = None
        self.pending_adds.clear()
        self.pending_removals.clear()


# ═══════════════════════════════════════════════════════════════════
# Live boat registry (SL6a) — every ridden boat, observer-facing
# ═══════════════════════════════════════════════════════════════════

class BoatRecord:
    """One live (ridden) boat: registered by the embark path, gone at
    _clear_boat_state / rider logout. Everything an OBSERVER needs —
    the same BoatState the rider integrates (poses shared by
    reference), the static section payloads, and the live sail flag
    so a late observer's deck snapshot carries the current linen
    opflags (capture: cruising raft linen 29506 → 0b10000).

    events_pending/events_ready: deck-choreography fan-out (the SL2
    sail/helm blocks). Senders append entity-context packet lists to
    events_pending during game logic; integrate_boats swaps the two
    buffers at the top of the owner's iteration, so this tick's
    post-tick selection reads events_ready — events appended in THIS
    tick's playerMain reach observers the same tick as the rider
    (capture: the sails-up broadcast lands on the action tick)."""
    __slots__ = ("we_index", "state", "rider_session", "region",
                 "type_id", "size_x", "size_z", "sails_up",
                 "rebuild_payload", "npc_payload", "deck_loc_builder",
                 "events_pending", "events_ready", "allocation", "visibility_owner", "guests")

    def __init__(self, we_index, state, rider_session, region,
                 type_id, size_x, size_z,
                 rebuild_payload, npc_payload, deck_loc_builder, *, visibility_owner=None):
        self.allocation = object()
        self.we_index = we_index
        self.state = state                # content BoatState (live pose)
        self.rider_session = rider_session
        self.visibility_owner = visibility_owner
        self.region = region              # InstanceRegion (contains())
        self.type_id = type_id
        self.size_x = size_x              # zones
        self.size_z = size_z
        self.sails_up = False             # embark state: sails down
        self.rebuild_payload = rebuild_payload    # static per region
        self.npc_payload = npc_payload            # boat HP NPC add
        self.deck_loc_builder = deck_loc_builder  # callable(sails_up)
        self.events_pending = []
        self.events_ready = []
        self.guests = set()


# Global live-boat registry — {we_index: BoatRecord}. Replaces the
# vestigial SL0 _boats/BoatWorldEntity startup raft (retired: the
# boat exists only while ridden — the locked model).
_live_boats = {}


def _raft_zone_lookup(zx, zz, level):
    """Zone provider for the raft: copy template zone (480, 807) at all levels.
    Kept for backward compat — new code should use make_zone_lookup."""
    return (480, 807, level, 0)


def make_zone_lookup(boat_type, region=None):
    """Return a zone lookup function for the given BoatTypeDef.

    For single-zone boats (raft, skiff): returns the template zone
    at the requested level.

    For multi-zone boats (sloop): maps instance zone offsets to
    template zone offsets.  encode_rebuild_worldentity_v2 calls
    lookup(inst_base_zx + dx, inst_base_zz + dz, level) — the
    region parameter lets us compute the delta and map it to the
    correct source zone.
    """
    src_zx, src_zz = boat_type.template_zone
    sz_x, sz_z = boat_type.subscene_size
    if sz_x == 1 and sz_z == 1:
        # Fast path: single zone, no offset math needed
        def _lookup_single(zx, zz, level):
            return (src_zx, src_zz, level, 0)
        return _lookup_single
    # Multi-zone: compute offset from instance base
    if region is None:
        raise ValueError("region required for multi-zone boat types")
    inst_base_zx = region.base_x >> 3
    inst_base_zz = region.base_z >> 3
    def _lookup_multi(zx, zz, level):
        return (src_zx + (zx - inst_base_zx),
                src_zz + (zz - inst_base_zz),
                level, 0)
    return _lookup_multi


def register_live_boat(record):
    """Register a ridden boat (both embark entry paths)."""
    _live_boats[record.we_index] = record
    logger.info(f"WorldEntity: live boat registered index="
                f"{record.we_index} type={record.type_id} rider="
                f"{getattr(record.rider_session, 'username', '?')}")


def unregister_live_boat(we_index):
    """Tear down a boat (disembark / teleport-off guard / rider
    logout). Observers' next select_boats() sees the index missing
    and marks the op-0 del — no per-observer teardown fan-out.
    A replacement at the same index has a distinct allocation token."""
    record = _live_boats.pop(we_index, None)
    if record is not None:
        from engine.game.ground_obj import get_ground_objs
        ground_objs = get_ground_objs()
        region = getattr(record, "region", None)
        if ground_objs is not None and region is not None:
            ground_objs.clear_area(region.base_x, region.base_z, region.base_x + region.width_tiles - 1,
                                   region.base_z + region.length_tiles - 1)
        logger.info(f"WorldEntity: live boat unregistered "
                    f"index={we_index}")


def get_live_boat(we_index):
    """BoatRecord for a live boat index, or None."""
    return _live_boats.get(we_index)


def can_see_boat(session, record):
    owner = getattr(record, "visibility_owner", None)
    return owner is None or owner is session


def boat_at(x, z):
    """The BoatRecord whose instance region contains tile (x, z), or
    None. This is the per-cycle world-index resolution of rsprot
    rev-239 WorldEntityInfo.isVisible
    (avatarRepository.getByCoordGrid): a rider's GPI coords ARE
    instance coords, and containment in a boat's instance area IS
    being aboard that boat (SL6b)."""
    if x < 6400:
        # Instance space starts at x >= 6400
        # (api/instances/instance_region.INSTANCE_AREA_MIN_X — the
        # literal avoids a net->api import). Mainland coords can
        # never be aboard.
        return None
    for rec in _live_boats.values():
        if rec.region is not None and rec.region.contains(x, z):
            return rec
    return None


# ═══════════════════════════════════════════════════════════════════
# Per-tick orchestration — called from build_tick_packets
# ═══════════════════════════════════════════════════════════════════

def seed_tracker(session, index, fine_x, fine_z, level, angle):
    """Seed the per-observer tracker with EXACTLY the entity the
    embark tick's _we_pending ADD declares, so the first per-tick
    op-2 diffs against what the client actually knows. Called from
    _prepare_worldentity_embark (both entry paths)."""
    tracker = getattr(session, "we_tracker", None)
    if tracker is None:
        tracker = WorldEntityTracker()
        session.we_tracker = tracker
    # The ADD is still pending. Keep the previous client baseline until delivery.
    tracker.seed = (index, (fine_x, fine_z, level, angle))


def _commit_embark(tracker):
    index, pose = tracker.seed
    tracker.reset()
    tracker.order.append(index)
    tracker.last[index] = pose
    tracker.rebuilt.add(index)
    tracker.own_index = index


def adopt_tracked_boat(session, index):
    """Re-board of the player's own moored boat: after the disembark
    count-trim, the observer scan re-added it to the ex-rider's
    client (priority-1 ADD + rebuild + deck locs + HP NPC snapshot),
    so the client already has a built scene. Promote the tracked
    entry to own_index WITHOUT resetting — foreign entries and the
    diff baseline survive (skiff capture: the board tick carries no
    WORLDENTITY_INFO at all). Returns False when the entity is not
    client-tracked (observer scan removed it out of range) — callers
    fall back to despawn + fresh spawn."""
    tracker = getattr(session, "we_tracker", None)
    record = _live_boats.get(index)
    if (tracker is None or record is None or index not in tracker.last
            or tracker.allocations.get(index) is not record.allocation):
        return False
    tracker.own_index = index
    return True


def select_boats(session):
    """SL6a per-observer, per-tick boat selection. Called by
    PlayerPostTickProcess.update_protocol_info for every active
    session — AFTER integrate_boats (poses are post-step), BEFORE
    any encode.

    Selection rule (handover fact 1, capture-locked): a foreign boat
    is tracked iff its root TILE lies inside the observer's 104x104
    root build area — inclusive membership, del the tick containment
    fails (reproduces the 31-tile ADD and the edge-row del to within
    a tile). The rider's own boat (tracker.own_index) is never
    scanned.

    Effects (consumed by build_worldentity_packets the same tick):
      - tracker.pending_adds / pending_removals
      - pis._we_sections — one embark-shaped section per new boat
        (static REBUILD + HP NPC + deck snapshot with the LIVE
        linen opflags), encoded at the tick-group tail (fact 4)
      - pis._we_events — deck choreography for already-tracked
        boats, skipping the rider's own copy (_send_now delivered
        it) and boats leaving this tick (no SAW to a dead index)
      - pis._we_tracked — the post-selection membership set the
        SL6b player-visibility rule reads this same tick
    """
    pis = getattr(session, "player_info_state", None)
    if pis is None:
        return
    tracker = getattr(session, "we_tracker", None)
    if tracker is None:
        tracker = WorldEntityTracker()
        session.we_tracker = tracker

    # Re-selection must replace any unsent snapshots and events.
    tracker.pending_removals.clear()
    tracker.pending_adds.clear()
    tracker.selection.clear()
    secs = pis._we_sections = []
    evts = pis._we_events = []
    own = tracker.own_index

    # Own-embark tick: seed_tracker staged the new pose and the
    # one-shot _we_pending owns this tick's WE INFO (proven shape).
    # Foreign boats re-enter via this scan next tick, behind the
    # fade.
    if getattr(pis, "_we_pending", None) is not None:
        pis._we_tracked = {tracker.seed[0]} if tracker.seed else set(tracker.order)
        return
    # Own-disembark tick: the builder count-trims everything (proven
    # shape); adding/queueing now would REBUILD entities the client
    # is about to drop. Foreign boats re-enter next tick.
    if own is not None and getattr(session, "sailing_boat", None) is None:
        pis._we_tracked = set()
        return

    bx0 = ((session.build_center_x >> 3) - 6) << 3
    bz0 = ((session.build_center_z >> 3) - 6) << 3

    def _in_area(rec):
        if not can_see_boat(session, rec):
            return False
        tx = rec.state.fine_x >> 7
        tz = rec.state.fine_z >> 7
        return (bx0 <= tx <= bx0 + 103) and (bz0 <= tz <= bz0 + 103)

    # Departures — recorded in slot order; the builder writes each
    # op-0 in the entity's slot position (capture: bare `del`, count
    # un-trimmed, player_sailing_away Tick 202).
    for idx in tracker.order:
        if idx == own:
            continue
        rec = _live_boats.get(idx)
        if (rec is None or tracker.allocations.get(idx) is not rec.allocation
                or not _in_area(rec)):
            tracker.pending_removals.append(idx)

    # Entries + choreography fan-out.
    ride = getattr(session, "worldentity_ride", None)
    for rec in _live_boats.values():
        idx = rec.we_index
        if idx == own or (rec.rider_session is session and ride is None):
            continue
        if not _in_area(rec):
            continue
        tracker.selection[idx] = rec.allocation
        if idx in tracker.last and idx not in tracker.pending_removals:
            # Already tracked (and staying): deliver this tick's
            # deck choreography. New boats get the STATE via their
            # snapshot instead — anims only stream for live
            # transitions (capture convention).
            for pkts in rec.events_ready:
                evts.append((idx, pkts))
            continue
        tracker.pending_adds.append(idx)
        secs.append((rec.rebuild_payload, idx, rec.npc_payload,
                     rec.deck_loc_builder(rec.sails_up)))

    pis._we_tracked = set(tracker.selection)
    if own is not None:
        pis._we_tracked.add(own)


def build_worldentity_packets(session, *, pending=None):
    """Per-tick WORLDENTITY_INFO_V7 for one observer (SL6a: every
    tracked boat). Returns a list of (ServerProt, payload, context)
    tuples that build_tick_packets encodes between
    SET_NPC_UPDATE_ORIGIN and PLAYER_INFO — the capture order
    on every riding/observing tick.

    Cases:
      - Own embark tick (_we_pending queued): [] — that tick's WE
        INFO is the pending ADD; seed_tracker() staged the
        baseline for delivery.
      - Own disembark tick (own_index set, sailing_boat gone): the
        count=0 packet — rsprot count-trim drops everything the
        client tracks (foreign entries too; select_boats queued
        nothing this tick and the scan re-adds them next tick,
        behind the fade); full tracker reset.
      - Otherwise: one op block per tracked entry in insertion
        order — op-0 for this tick's departures (explicit del,
        player_sailing_away Tick 202), op-1 idle (mandatory while
        tracked) or op-2 move for the rest — then the scan's ADDs
        appended after the actives (Second_player Tick 235: active
        944 then add 911 in ONE packet, priority=1).
      - Nothing tracked, nothing entering: [].

    Wire notes:
      - dy = fine-height delta, vestigial, ALWAYS 0 — the level is
        not carried by this packet at all.
      - dangle = RAW unwrapped difference; the client applies
        last + delta.
      - ADD priority: 1 for observed boats; the rider's own is 2
        and only ever rides the embark _we_pending path.
    DO NOT call writer.send_raw here — ISAAC order is owned by
    build_tick_packets.
    """
    pis = getattr(session, "player_info_state", None)
    tracker = getattr(session, "we_tracker", None)
    if tracker is None:
        return []
    if pis is not None and getattr(pis, "_we_pending", None) is not None:
        if tracker.seed is not None:
            after_write(pending, lambda: _commit_embark(tracker))
        return []

    # A late replacement invalidates both the pose and the queued deck snapshot.
    if any((record := _live_boats.get(idx)) is None or record.allocation is not token
           for idx, token in tracker.selection.items()):
        select_boats(session)

    # Own disembark: count-trim removal — p1(0), one byte. Proven
    # rider path (incl. the forced-disembark guard).
    if tracker.own_index is not None \
            and getattr(session, "sailing_boat", None) is None:
        payload = encode_worldentity_info([], [], 0, 0)
        after_write(pending, tracker.reset)
        return [(ServerProt.WORLDENTITY_INFO_V7, payload,
                 "WORLDENTITY_INFO(clear)")]

    if not tracker.order and not tracker.pending_adds:
        return []

    removals = set(tracker.pending_removals)
    highres = []
    poses = {}
    for idx in tracker.order:
        if idx in removals:
            highres.append({"op": 0})
            continue
        if idx == tracker.own_index:
            boat = session.sailing_boat   # non-None: checked above
        else:
            rec = _live_boats.get(idx)
            if rec is None:
                # Died between selection and encode — defensive del.
                highres.append({"op": 0})
                removals.add(idx)
                continue
            boat = rec.state
        fx, fz, lvl, ang = tracker.last[idx]
        dx = boat.fine_x - fx
        dz = boat.fine_z - fz
        da = boat.angle - ang
        if dx == 0 and dz == 0 and da == 0:
            highres.append({"op": 1})
        else:
            highres.append({"op": 2, "dx": dx, "dy": 0, "dz": dz,
                            "dangle": da})
            poses[idx] = (boat.fine_x, boat.fine_z, lvl, boat.angle)

    adds = []
    for idx in tracker.pending_adds:
        rec = _live_boats.get(idx)
        if rec is None:
            continue
        st = rec.state
        adds.append({
            "index": idx,
            "type_id": rec.type_id,
            "size_x": rec.size_x,
            "size_z": rec.size_z,
            "priority": 1,   # observed boat — rider's own is 2
                             # (three rider captures vs two observer
                             # ADDs, handover fact 2)
            "fine_x": st.fine_x,
            "fine_z": st.fine_z,
            "level": 0,      # fine height, vestigial — never the plane
            "angle": st.angle,
        })
        poses[idx] = (st.fine_x, st.fine_z, st.level, st.angle)

    if not highres and not adds:
        tracker.pending_adds.clear()
        tracker.pending_removals.clear()
        return []

    # Build-zone args only affect ADD blocks — pass the live build
    # area (dock-frozen ashore; SL4-rolled while riding).
    bcx = session.build_center_x
    bcz = session.build_center_z
    payload = encode_worldentity_info(highres, adds, (bcx >> 3) - 6,
                                      (bcz >> 3) - 6)

    def commit():
        if removals:
            tracker.order[:] = [idx for idx in tracker.order if idx not in removals]
            for idx in removals:
                tracker.last.pop(idx, None)
                tracker.allocations.pop(idx, None)
            tracker.rebuilt.difference_update(removals)
        for entry in adds:
            idx = entry["index"]
            tracker.order.append(idx)
            tracker.rebuilt.add(idx)
            tracker.allocations[idx] = tracker.selection[idx]
        tracker.last.update(poses)
        tracker.pending_adds.clear()
        tracker.pending_removals.clear()

    after_write(pending, commit)
    return [(ServerProt.WORLDENTITY_INFO_V7, payload, "WORLDENTITY_INFO")]


def reset_tracker(session):
    """Clear the tracker. NOT for root rebuilds while riding: the
    loading capture (masterplan v3 finding 6) proves client-side
    world-entity tracking SURVIVES REBUILD_NORMAL — resetting here
    would desync the diff baseline mid-ride. Legitimate uses: login/
    reconnect teardown paths only."""
    tracker = getattr(session, "we_tracker", None)
    if tracker is not None:
        tracker.reset()
