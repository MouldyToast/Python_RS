"""
api/sailing/boat_scene.py — boat instance + entity-world scene plumbing.

§3c slice 3 of the api/sailing migration (slice 1: moored lifecycle in
net.worldentity_info; slice 2: boat_lifecycle.py, IF 934 single owner).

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
sailing_defs (BOAT_WE_INDEX), sailing_boat (BoatState), sailing_trim
(_build_map_anim). Pulling those across is future-slice work; there is
no import cycle because every content import in this module is lazy.
"""

import logging

from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import ServerProt as ServerProt243
from api.player_output.ui_api import _send_now
from api.instances.instance_region import get_region_manager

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
# LOC placement — deck locs via LOC_ADD_CHANGE_V2 / V3
# ═══════════════════════════════════════════════════════════════════

def build_deck_loc_packets(region, boat_type, sails_up=False,
                           session=None, boat_slot=1):
    """All deck locs as (ServerProt, payload, context) tuples for
    the WORLD ENTITY context section of the embark tick
    (build_tick_packets step 5d2).

    Zone headers are relative to the ENTITY world's build-area SW
    corner, which the client sets to REBUILD_WORLDENTITY_V4's
    baseX/baseZ = region.base — with NO -6 zone shift (rsprox
    SessionTracker: world.rebuild(CoordGrid(0, baseX, baseZ)); the
    capture's "template coords" for deck locs are that tool's
    instance-coord DISPLAY translation, not the wire values). Payload
    coords only use in-zone bits, so instance coords encode identically
    to template coords.
    """
    from engine.game.loc_world import (
        _build_zone_full_header_at, build_loc_add_change,
    )
    revision = getattr(getattr(session, "packet_writer", None), "revision", 239)
    sail = boat_type.sail
    base_x, base_z = region.base_x, region.base_z
    # Group deck locs by level — the zone header BEFORE a loc payload
    # sets its level, so each level's locs must follow that level's
    # FULL header (capture: skiff keel/trim land under the L0 header,
    # everything else under L1; the raft has no L0 locs, so its wire
    # shape is unchanged: FULL0, FULL1+locs, FULL2, FULL3).
    # Group locs by (level, zone_x, zone_z) so each zone gets its own
    # FULL header.  Single-zone boats (raft, skiff) produce one group
    # per level — identical to the old behavior.  Multi-zone boats
    # (sloop) produce multiple groups when deck locs span zone boundaries.
    from collections import defaultdict
    by_level_zone = defaultdict(list)
    for dl in boat_type.deck_locs:
        lx, lz = instance_coord(boat_type, region, dl.x, dl.z)
        zone_key = (dl.level, (lx >> 3) << 3, (lz >> 3) << 3)
        by_level_zone[zone_key].append((dl, lx, lz))

    # Render built facilities on hotspot positions.
    # Shipyard shows placeholders for unbuilt slots; the live boat
    # shows nothing — facilities only.
    if session is not None:
        from content.skills.sailing.sailing_defs import (
            DeckLoc, hotspot_varbit,
        )
        from content.skills.sailing.sailing_facility_defs import get_facility
        from content.skills.sailing.sailing_shipyard import _facility_rotation
        for hs in boat_type.hotspots:
            vb_state = hotspot_varbit(boat_slot, hs.index)
            facility_value = session.varps.get_varbit(vb_state)
            if facility_value > 0:
                fac = get_facility(boat_type.key, hs.index,
                                   facility_value - 1)
                if fac is not None:
                    fac_rot = _facility_rotation(hs, fac)
                    fac_dl = DeckLoc(fac.loc_id, hs.x, hs.z,
                                     hs.level, 10, fac_rot, 0b01111)
                    lx, lz = instance_coord(boat_type, region,
                                            hs.x, hs.z)
                    zone_key = (hs.level, (lx >> 3) << 3,
                                (lz >> 3) << 3)
                    by_level_zone[zone_key].append((fac_dl, lx, lz))
                    toggle_facility_collision(
                        session, fac.loc_id, lx, lz,
                        hs.level, fac_rot, add=True)

    packets = []
    for level in (0, 1, 2, 3):
        # Collect all zone keys at this level, sorted for determinism
        zone_keys = sorted(k for k in by_level_zone if k[0] == level)
        if not zone_keys:
            # Empty level still needs a FULL header (raft L0 has no locs
            # but the header is required for the zone state machine)
            packets.append((ServerProt243.UPDATE_ZONE_FULL_FOLLOWS,
                            _build_zone_full_header_at(base_x, base_z,
                                                       base_x, base_z,
                                                       level),
                            f"WE_ZONE_FULL(L{level})"))
            continue
        for zone_key in zone_keys:
            _, zx_abs, zz_abs = zone_key
            packets.append((ServerProt243.UPDATE_ZONE_FULL_FOLLOWS,
                            _build_zone_full_header_at(base_x, base_z,
                                                       zx_abs, zz_abs,
                                                       level),
                            f"WE_ZONE_FULL(L{level}@{zx_abs},{zz_abs})"))
            for dl, lx, lz in by_level_zone[zone_key]:
                flags = dl.op_flags
                if sails_up and dl.loc_id == sail.linen_loc_id:
                    flags = sail.opflags_up
                prot, payload = build_loc_add_change(
                    dl.loc_id, lx, lz, dl.shape, dl.rotation,
                    op_flags=flags, revision=revision)
                packets.append((prot, payload,
                                f"WE_LOC_ADD({dl.loc_id}@{lx},{lz},L{level})"))
    return packets


# ═══════════════════════════════════════════════════════════════════
# ENTITY-CONTEXT ZONE BLOCKS — sail / helm / deck loc ops
# ═══════════════════════════════════════════════════════════════════

def send_we_zone_block(session, packets):
    """Send zone packets in the boat's WORLD ENTITY context, outside
    the tick group: SET_ACTIVE_WORLD(entity, 1) → packets →
    SET_ACTIVE_WORLD(root, cur_level). _send_now flushes each packet
    in ISAAC order, and the next tick group re-asserts the root world
    anyway, so the context toggle is self-contained."""
    we_ride = getattr(session, "worldentity_ride", None)
    if we_ride is None:
        # Not aboard — there is no valid entity index to address.
        logger.warning(f"[{session.username}] WE zone block skipped: "
                       f"no worldentity_ride")
        return
    saw = JagBuf(capacity=3)
    saw.p2(we_ride[0])  # THIS board's entity index (fresh per board)
    saw.p1(1)  # boat deck is plane 1
    _send_now(session, ServerProt.SET_ACTIVE_WORLD_V2, saw.to_bytes(),
              "SET_ACTIVE_WORLD(entity)")
    for prot, payload, ctx in packets:
        _send_now(session, prot, payload, ctx)
    saw_root = JagBuf(capacity=3)
    saw_root.p2(0)
    # Restore the ROOT-relative level, not the player's entity-world
    # level. Capture (boarding.txt tick 19): the sail-anim block ends
    # with SET_ACTIVE_WORLD(root, level=0) while the player is plane 1.
    saw_root.p1(we_ride[3])
    _send_now(session, ServerProt.SET_ACTIVE_WORLD_V2, saw_root.to_bytes(),
              "SET_ACTIVE_WORLD(root)")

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
    from net.worldentity_info import get_live_boat
    _rec = get_live_boat(we_ride[0])
    if _rec is not None:
        _rec.events_pending.append(packets)


def sail_block(session, region, ops):
    """One zone header + loc ops in the boat's entity context. All
    sail/helm locs share the helm's zone, so a single
    UPDATE_ZONE_PARTIAL_FOLLOWS header binds every op. ops:
    ("anim", (tx,tz), seq) or ("mapanim", (tx,tz), spotanim_id) or
    ("add", (tx,tz), loc_id, opflags);
    template coords; shape 10 rot 0 (all sail/helm centrepieces)."""
    from engine.game.loc_world import (
        _build_zone_header_at, _build_loc_anim, build_loc_add_change,
    )
    boat_type = session.sailing_boat_type
    dest_x, dest_z, _dl = boat_type.board_dest
    hx, hz = instance_coord(boat_type, region, dest_x, dest_z)
    packets = [(ServerProt243.UPDATE_ZONE_PARTIAL_FOLLOWS,
                _build_zone_header_at(region.base_x, region.base_z,
                                      hx, hz, 1),
                "WE_ZONE_HDR(helm)")]
    for op in ops:
        if op[0] == "anim":
            _, (tx, tz), seq = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            packets.append((ServerProt243.LOC_ANIM,
                            _build_loc_anim(lx, lz, 10, 0, seq),
                            f"WE_LOC_ANIM({seq}@{lx},{lz})"))
        elif op[0] == "mapanim":
            _, (tx, tz), spotanim_id = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            from content.skills.sailing.sailing_trim import _build_map_anim
            packets.append((ServerProt243.MAP_ANIM,
                            _build_map_anim(lx, lz, spotanim_id),
                            f"WE_MAP_ANIM({spotanim_id}@{lx},{lz})"))
        else:
            _, (tx, tz), loc_id, opflags = op
            lx, lz = instance_coord(boat_type, region, tx, tz)
            prot, payload = build_loc_add_change(
                loc_id, lx, lz, 10, 0, op_flags=opflags,
                revision=getattr(session.packet_writer, "revision", 239))
            packets.append((prot, payload,
                            f"WE_LOC_ADD({loc_id}@{lx},{lz})"))
    send_we_zone_block(session, packets)


def play_sail_anims(session, region, boat_type=None):
    """Play sail-down idle animations on the two sail locs, in the
    boat's world entity context (headers relative to region.base).
    boat_type=None reads session.sailing_boat_type (the helm-side
    calling convention); gangplank passes it explicitly."""
    from engine.game.loc_world import _build_zone_header_at, _build_loc_anim
    if boat_type is None:
        boat_type = session.sailing_boat_type
    sail = boat_type.sail
    offset_seq, plain_seq = sail.anim_down_idle
    packets = []
    for (tx, tz), seq in ((sail.linen_tile, offset_seq),
                          (sail.wood_tile, plain_seq)):
        lx, lz = instance_coord(boat_type, region, tx, tz)
        packets.append((ServerProt243.UPDATE_ZONE_PARTIAL_FOLLOWS,
                        _build_zone_header_at(region.base_x, region.base_z,
                                              lx, lz, 1),
                        f"WE_ZONE_HDR({lx},{lz})"))
        packets.append((ServerProt243.LOC_ANIM,
                        _build_loc_anim(lx, lz, 10, 0, seq),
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
    from net.worldentity_info import (
        encode_rebuild_worldentity_v4, encode_worldentity_info,
        make_zone_lookup,
    )
    from api.npc.npc_info import encode_npc_info_we_add
    we_index = session.worldentity_ride[0]
    if pose is None:
        pose = dock_pose(dock, boat_type)
    pose_fx, pose_fz, pose_ang = pose
    sz_x, sz_z = boat_type.subscene_size
    # WorldEntityInfo ADD payload
    bcx = session.build_center_x
    bcz = session.build_center_z
    bzx = (bcx >> 3) - 6
    bzz = (bcz >> 3) - 6
    adds = [{
        "index": we_index,
        "type_id": boat_type.we_type_id,
        "size_x": sz_x,
        "size_z": sz_z,
        "priority": 2,
        "fine_x": pose_fx,
        "fine_z": pose_fz,
        "level": dock.level,
        "angle": pose_ang,
    }]
    we_info = encode_worldentity_info(
        [], adds, bzx, bzz,
        revision=getattr(session.packet_writer, "revision", 239))

    # REBUILD_WORLDENTITY payload (template zone into instance)
    we_rebuild = encode_rebuild_worldentity_v4(
        region.base_x, region.base_z,
        sz_x, sz_z,
        zone_lookup=make_zone_lookup(boat_type, region),
    )

    # Boat HP NPC — client-only add in the entity NPC_INFO_LARGE slot
    hp_x, hp_z, _hp_lvl = boat_type.hp_npc_pos
    we_npc = encode_npc_info_we_add(boat_type.hp_npc_index,
                                    boat_type.hp_npc_id, hp_x, hp_z,
                                    revision=getattr(getattr(session, "packet_writer", None), "revision", 239))

    # Deck locs ride the same tick's ENTITY context section
    boat_slot = getattr(session, "sailing_data_slot", 1)
    we_zone_packets = build_deck_loc_packets(region, boat_type,
                                             session=session,
                                             boat_slot=boat_slot)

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
        coll_fore=stats["coll_fore"],
        coll_beam=stats["coll_beam"],
    )

    # SL6a: publish the live boat to the observer registry.
    from net.worldentity_info import BoatRecord, register_live_boat
    register_live_boat(BoatRecord(
        we_index, session.sailing_boat, session, region,
        boat_type.we_type_id, sz_x, sz_z,
        rebuild_payload=we_rebuild,
        npc_payload=we_npc,
        deck_loc_builder=lambda sails_up, _r=region, _bt=boat_type,
                                _s=session, _bs=boat_slot:
            build_deck_loc_packets(_r, _bt, sails_up=sails_up,
                                   session=_s, boat_slot=_bs),
    ))

    logger.info(f"[{session.username}] WorldEntity: prepared embark "
                f"index={we_index} for tick builder")
