"""
api/sailing/boat_scene.py — boat instance + entity-world scene plumbing.

Single home for everything that builds or addresses a boat's world:
  - the global WE index allocator          (next_we_index)
  - instance allocation from a template    (alloc_boat_instance)
  - template→instance coord translation    (instance_coord)
  - dock pose resolution                   (dock_pose)
  - deck-loc packet building               (build_deck_loc_packets)
  - entity-context zone sends + fan-out    (send_we_zone_block,
                                            sail_block, play_sail_anims)
  - full embark prep for the tick builder  (prepare_worldentity_embark)

Previously these lived in sailing_gangplank, with copies of the last
four duplicated in sailing_helm ("self-contained: no module-level
imports from sailing_gangplank — avoids the circular import"). The api
home removes both the duplication and the cycle. sailing_helm
re-exports the scene helpers under their old underscore names, so
sailing_trim (CRLF — deliberately untouched) and sailing_spyglass keep
importing them from helm.

Layering debt (same class as boat_lifecycle's sailing_defs imports):
some pieces still live contentside and are lazy-imported here —
sailing_defs (BOAT_WE_INDEX), sailing_boat (BoatState). Pulling those across is future-slice work; there is
no import cycle because every content import in this module is lazy.
"""

from collections import defaultdict
from dataclasses import replace
from functools import partial
import logging

from net.session_codecs import root_world, set_active_world
from api.player_output.ui_api import _send_now
from api.instances.instance_region import get_region_manager
from api.sailing.boat_manager import BoatRecord, get_live_boat, register_live_boat

logger = logging.getLogger("rsprox.sailing.scene")


def toggle_facility_collision(session, loc_id, x, z, level,
                              rotation, add=True):
    """Stamp or clear collision flags for a facility loc.

    Uses the session's collision map and loc types refs (set at
    login). Shape is always 10 (centrepiece) for facilities.
    Safe to call before/after instance teardown — missing refs
    are silently skipped.
    """
    collision = getattr(session, '_collision_ref', None)
    loc_types = getattr(session, '_loc_types_ref', None)
    if collision is None or loc_types is None:
        return
    lt = loc_types.get(loc_id)
    if lt is None or lt["block_walk"] == 0:
        return
    from engine.routefinder.loc_collision import toggle_loc
    toggle_loc(collision, x, z, level,
               width=lt["width"], length=lt["length"],
               shape=10, angle=rotation,
               block_walk=lt["block_walk"],
               block_range=lt["block_range"],
               break_route_finding=lt["break_route_finding"],
               add=add)


# ═══════════════════════════════════════════════════════════════════
# WE INDEX — global allocator
# ═══════════════════════════════════════════════════════════════════

_we_index_next = None  # lazily seeded from sailing_defs.BOAT_WE_INDEX


def next_we_index():
    """Fresh entity index per boarding (capture: 1710 / 1723 / 1769 — a
    new index every board). Reusing an index would (a) leave helm/sail
    anims targeting the dead first entity and (b) make the
    entity-section NPC origin resolve against the OLD world's
    post-REBUILD base instead of a fresh world's (0,0). Wraps back to
    the seed long before colliding with root world index 0."""
    global _we_index_next
    from content.skills.sailing.sailing_defs import BOAT_WE_INDEX
    if _we_index_next is None:
        _we_index_next = BOAT_WE_INDEX
    idx = _we_index_next
    _we_index_next = BOAT_WE_INDEX if idx >= 0xFFFF else idx + 1
    return idx


# ═══════════════════════════════════════════════════════════════════
# INSTANCE — per-player boat instance (one zone, all 4 levels)
# ═══════════════════════════════════════════════════════════════════

def alloc_boat_instance(boat_type):
    """Allocate an instance copying the boat type's template zone(s).

    Returns an InstanceRegion handle.  The boat model from the cache is
    baked into the zone(s) — REBUILD_REGION_V2 loads it automatically.

    Multi-zone support: subscene_size=(1,2) copies two zones vertically
    (sloop 3x8 deck spans zones 804 and 805).
    """
    mgr = get_region_manager()
    if mgr is None:
        raise RuntimeError("Instance region manager not initialised")
    src_zx, src_zz = boat_type.template_zone
    sz_x, sz_z = boat_type.subscene_size
    # Copy template zone(s) at all 4 levels (rsmod copyAllLevels).
    # For multi-zone boats (sloop), each zone offset gets its own
    # placement entry: (dest_dx, dest_dz, level, src_zx, src_zz+dz, level, rot=0)
    placements = []
    for level in range(4):
        for dx in range(sz_x):
            for dz in range(sz_z):
                placements.append((dx, dz, level,
                                   src_zx + dx, src_zz + dz,
                                   level, 0))
    return mgr.allocate_zoned(placements,
                              width_zones=sz_x, length_zones=sz_z)


def instance_coord(boat_type, region, template_x, template_z):
    """Translate a template-area absolute coord to its instance equivalent.

    template (3843, 6460) → instance (region.base_x + 3, region.base_z + 4).
    Works because both share the same within-zone offset (x & 7, z & 7).
    """
    base_x, base_z = boat_type.subscene_base
    return (region.base_x + (template_x - base_x),
            region.base_z + (template_z - base_z))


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


def dock_pose(dock, boat_type):
    """Root-world boat pose for a dock, offset per boat type.
    Capture: raft centre (3053.5, 3193.5), skiff (3054.5, 3193.5) at
    Port Sarim — the skiff moors one tile further out along the dock
    axis. Raw fine offset for now; rotate by dock.angle when a
    non-east dock lands."""
    dx = boat_type.stats.get("dock_fine_dx", 0)
    dz = boat_type.stats.get("dock_fine_dz", 0)
    return (dock.boat_fine_x + dx, dock.boat_fine_z + dz, dock.angle)


# ═══════════════════════════════════════════════════════════════════
# LOC placement — deck locs via LOC_ADD_CHANGE_V3 / V3
# ═══════════════════════════════════════════════════════════════════

def _place_deck_locs(session, region, boat_type, boat_slot):
    """Build the instance's loc list and stamp facility collision once at embark."""
    from content.skills.sailing.sailing_defs import DeckLoc, hotspot_varbit
    from content.skills.sailing.sailing_facility_defs import get_facility
    from content.skills.sailing.sailing_shipyard import _facility_rotation

    locs = {}
    for loc in boat_type.deck_locs:
        x, z = instance_coord(boat_type, region, loc.x, loc.z)
        locs[x, z, loc.level, loc.shape] = replace(loc, x=x, z=z)

    for hotspot in boat_type.hotspots:
        value = session.varps.get_varbit(hotspot_varbit(boat_slot, hotspot.index))
        if value <= 0:
            continue
        facility = get_facility(boat_type.key, hotspot.index, value - 1)
        if facility is None:
            continue
        x, z = instance_coord(boat_type, region, hotspot.x, hotspot.z)
        rotation = _facility_rotation(hotspot, facility)
        locs[x, z, hotspot.level, 10] = DeckLoc(facility.loc_id, x, z, hotspot.level, 10, rotation, 0b01111)
        toggle_facility_collision(session, facility.loc_id, x, z, hotspot.level, rotation)
    return tuple(locs.values())


def build_deck_loc_packets(region, sail, locs, sail_op_flags):
    """Encode a deck snapshot under the entity's own rebuild origin."""
    from net.zone_codecs import full_header, build_loc_add_change

    base_x, base_z = region.base_x, region.base_z
    by_level_zone = defaultdict(list)
    for loc in locs:
        zone = (loc.level, (loc.x >> 3) << 3, (loc.z >> 3) << 3)
        by_level_zone[zone].append(loc)

    packets = []
    for level in (0, 1, 2, 3):
        # Collect all zone keys at this level, sorted for determinism
        zone_keys = sorted(k for k in by_level_zone if k[0] == level)
        if not zone_keys:
            # Empty level still needs a FULL header (raft L0 has no locs
            # but the header is required for the zone state machine)
            packets.append((*full_header(base_x, base_z,
                                                       base_x, base_z,
                                                       level),
                            f"WE_ZONE_FULL(L{level})"))
            continue
        for zone_key in zone_keys:
            _, zx_abs, zz_abs = zone_key
            packets.append((*full_header(base_x, base_z,
                                                       zx_abs, zz_abs,
                                                       level),
                            f"WE_ZONE_FULL(L{level}@{zx_abs},{zz_abs})"))
            for dl in by_level_zone[zone_key]:
                lx, lz = dl.x, dl.z
                flags = dl.op_flags
                if sail_op_flags is not None and dl.loc_id == sail.linen_loc_id:
                    flags = sail_op_flags
                prot, payload = build_loc_add_change(
                    dl.loc_id, lx, lz, dl.shape, dl.rotation,
                    op_flags=flags)
                packets.append((prot, payload,
                                f"WE_LOC_ADD({dl.loc_id}@{lx},{lz},L{level})"))
    return packets


# ═══════════════════════════════════════════════════════════════════
# ENTITY-CONTEXT ZONE BLOCKS — sail / helm / deck loc ops
# ═══════════════════════════════════════════════════════════════════

def send_we_zone_block(session, packets):
    """Send zone packets in the boat's WORLD ENTITY context, outside
    the tick group: SET_ACTIVE_WORLD(entity, 1) → packets →
    SET_ACTIVE_WORLD(root, root_level). _send_now flushes each packet
    in ISAAC order, and the next tick group re-asserts the root world
    anyway, so the context toggle is self-contained."""
    we_ride = getattr(session, "worldentity_ride", None)
    if we_ride is None:
        # Not aboard — there is no valid entity index to address.
        logger.warning(f"[{session.username}] WE zone block skipped: "
                       f"no worldentity_ride")
        return
    _send_now(session, *set_active_world(we_ride[0], 1), "SET_ACTIVE_WORLD(entity)")
    for prot, payload, ctx in packets:
        _send_now(session, prot, payload, ctx)
    # The root plane can differ from the rider's deck plane (boarding tick 19).
    _send_now(session, *root_world(we_ride[3]), "SET_ACTIVE_WORLD(root)")

    # SL6a: fan the same entity-context packets out to observers.
    # Appended to the boat record's pending buffer; integrate_boats
    # swaps it and each observer's select_boats copies from
    # events_ready into their tick's section slot
    # (build_tick_packets step 5f — tick-safe, never flushed here:
    # the ISAAC rule). The rider already received the block via the
    # _send_now calls above, so observers-only delivery falls out of
    # select_boats skipping the rider. A boat torn down this tick
    # never delivers (selection only reads events for boats that
    # stay tracked).
    _rec = get_live_boat(we_ride[0])
    if _rec is not None:
        _rec.events_pending.append(packets)


def sail_block(session, region, ops):
    """One zone header + loc ops in the boat's entity context. All
    sail/helm locs share the helm's zone, so a single
    UPDATE_ZONE_PARTIAL_FOLLOWS_V2 header binds every op. ops:
    ("anim", (tx,tz), seq) or ("mapanim", (tx,tz), spotanim_id) or
    ("add", (tx,tz), loc_id, opflags);
    template coords; shape 10 rot 0 (all sail/helm centrepieces)."""
    from net.zone_codecs import partial_header, loc_anim, build_loc_add_change
    boat_type = session.sailing_boat_type
    dest_x, dest_z, _dl = boat_type.board_dest
    hx, hz = instance_coord(boat_type, region, dest_x, dest_z)
    packets = [(*partial_header(region.base_x, region.base_z,
                                      hx, hz, 1),
                "WE_ZONE_HDR(helm)")]
    sail_op_flags = None
    for op in ops:
        if op[0] == "anim":
            _, (tx, tz), seq = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            packets.append((*loc_anim(lx, lz, 10, 0, seq),
                            f"WE_LOC_ANIM({seq}@{lx},{lz})"))
        elif op[0] == "mapanim":
            _, (tx, tz), spotanim_id = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            from net.zone_codecs import map_anim
            packets.append((*map_anim(lx, lz, spotanim_id),
                            f"WE_MAP_ANIM({spotanim_id}@{lx},{lz})"))
        else:
            _, (tx, tz), loc_id, opflags = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            if loc_id == boat_type.sail.linen_loc_id and (tx, tz) == boat_type.sail.linen_tile:
                sail_op_flags = opflags
            prot, payload = build_loc_add_change(
                loc_id, lx, lz, 10, 0, op_flags=opflags)
            packets.append((prot, payload,
                            f"WE_LOC_ADD({loc_id}@{lx},{lz})"))
    send_we_zone_block(session, packets)
    if sail_op_flags is not None:
        ride = getattr(session, "worldentity_ride", None)
        record = get_live_boat(ride[0]) if ride is not None else None
        if record is not None:
            record.sail_op_flags = sail_op_flags


def play_sail_anims(session, region, boat_type=None):
    """Play sail-down idle animations on the two sail locs, in the
    boat's world entity context (headers relative to region.base).
    boat_type=None reads session.sailing_boat_type (the helm-side
    calling convention); gangplank passes it explicitly."""
    from net.zone_codecs import partial_header, loc_anim
    if boat_type is None:
        boat_type = session.sailing_boat_type
    sail = boat_type.sail
    offset_seq, plain_seq = sail.anim_down_idle
    packets = []
    for (tx, tz), seq in ((sail.linen_tile, offset_seq),
                          (sail.wood_tile, plain_seq)):
        lx, lz = instance_coord(boat_type, region, tx, tz)
        packets.append((*partial_header(region.base_x, region.base_z,
                                              lx, lz, 1),
                        f"WE_ZONE_HDR({lx},{lz})"))
        packets.append((*loc_anim(lx, lz, 10, 0, seq),
                        f"WE_LOC_ANIM({seq}@{lx},{lz})"))
    send_we_zone_block(session, packets)


# ═══════════════════════════════════════════════════════════════════
# WORLDENTITY — prepared at embark, sent by build_tick_packets
# ═══════════════════════════════════════════════════════════════════

def prepare_worldentity_embark(session, region, boat_type, dock,
                               pose=None):
    """Prepare WorldEntityInfo + Rebuild payloads for the tick builder.

    Does NOT send packets directly — stores them on session so
    build_tick_packets inserts them at the correct positions:
      INFO before PLAYER_INFO, REBUILD after PLAYER_INFO.

    Called BEFORE the teleport (build center still at the root
    anchor: the dock for a fresh board; for the login-aboard restore,
    the saved boat tile — the SL5 save-transform wrote it to cur and
    REBUILD_LOGIN centred there).

    pose: optional (fine_x, fine_z, angle) — the boat's root-world
    pose, seeded everywhere the dock defaults used to go: the WE
    ADD, the per-observer tracker, and BoatState (all three MUST
    agree — the first op-2 diffs against the ADD). None = the dock
    pose (fresh board). SL5: the login-aboard restore passes the
    saved live pose.
    """
    from net.rebuild import world_entity_payload
    from net.worldentity_codecs import add_local_boat
    from net.npc_codecs import encode_npc_info_we_add
    we_index = session.worldentity_ride[0]
    if pose is None:
        pose = dock_pose(dock, boat_type)
    pose_fx, pose_fz, pose_ang = pose
    sz_x, sz_z = boat_type.subscene_size
    # WorldEntityInfo ADD payload
    we_info = add_local_boat(
        we_index, boat_type.we_type_id, sz_x, sz_z,
        pose_fx, pose_fz, dock.level, pose_ang,
        session.build_center_x, session.build_center_z)

    # REBUILD_WORLDENTITY payload (template zone into instance)
    we_rebuild = world_entity_payload(
        region.base_x, region.base_z,
        sz_x, sz_z,
        zone_lookup=make_zone_lookup(boat_type, region),
    )

    # Boat HP NPC — client-only add in the entity NPC_INFO_LARGE slot
    hp_x, hp_z, _hp_lvl = boat_type.hp_npc_pos
    we_npc = encode_npc_info_we_add(boat_type.hp_npc_index,
                                    boat_type.hp_npc_id, hp_x, hp_z)

    # Deck locs ride the same tick's ENTITY context section
    boat_slot = getattr(session, "sailing_data_slot", 1)
    deck_locs = _place_deck_locs(session, region, boat_type, boat_slot)
    deck_snapshot = partial(build_deck_loc_packets, region, boat_type.sail, deck_locs)
    we_zone_packets = deck_snapshot(None)

    # Store on player_info_state — build_tick_packets reads it
    session.player_info_state._we_pending = (we_info, we_rebuild,
                                             we_index, we_npc,
                                             we_zone_packets)

    # SL1 movement: seed the per-observer tracker and create the
    # live kinematic boat the game cycle integrates.
    from net.worldentity_info import seed_tracker
    from content.skills.sailing.sailing_boat import BoatState
    stats = boat_type.stats
    seed_tracker(session, we_index, pose_fx, pose_fz,
                 dock.level, pose_ang)
    session.sailing_boat = BoatState(
        we_index=we_index,
        fine_x=pose_fx, fine_z=pose_fz,
        level=dock.level, angle=pose_ang,
        max_speed=stats["basespeed"],
        acceleration=stats["acceleration"],
        hull=boat_type.hull,
    )

    # SL6a: publish the live boat to the observer registry.
    register_live_boat(BoatRecord(
        we_index, session.sailing_boat, session, region,
        boat_type.we_type_id, sz_x, sz_z,
        rebuild_payload=we_rebuild,
        npc_payload=we_npc,
        encode_deck_locs=deck_snapshot,
    ))

    logger.info(f"[{session.username}] WorldEntity: prepared embark "
                f"index={we_index} for tick builder")
