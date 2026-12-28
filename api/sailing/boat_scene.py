from engine.world import current_world
from dataclasses import replace
from contextlib import contextmanager
import logging

from net.session_codecs import root_world, set_active_world
from api.player_output.ui_api import _send_now
from api.instances.instance_region import InstanceSpaceExhausted, get_region_manager
from api.instances.zone_snapshot import encode_zone_snapshot
from api.sailing.boat_manager import get_live_boat

logger = logging.getLogger("rsprox.sailing.scene")


def toggle_facility_collision(session, loc, add=True):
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
    lt = loc_types.get(loc.loc_id)
    if lt is None or lt["block_walk"] == 0:
        return
    from engine.routefinder.loc_collision import toggle_loc
    toggle_loc(collision, loc.x, loc.z, loc.level,
               width=lt["width"], length=lt["length"],
               shape=loc.shape, angle=loc.rotation,
               block_walk=lt["block_walk"],
               block_range=lt["block_range"],
               break_route_finding=lt["break_route_finding"],
               add=add)


class DeckSpaceExhausted(RuntimeError):
    pass


def next_we_index():
    world = current_world()
    from content.skills.sailing.sailing_defs import BOAT_WE_INDEX

    for _ in range(0x10000 - BOAT_WE_INDEX):
        index = world.next_we_index or BOAT_WE_INDEX
        world.next_we_index = BOAT_WE_INDEX if index == 0xffff else index + 1
        if get_live_boat(index) is None:
            return index
    raise DeckSpaceExhausted("No world entity indices available")


@contextmanager
def pending_deck(boat_type):
    manager = get_region_manager()
    try:
        region = alloc_boat_instance(boat_type)
    except InstanceSpaceExhausted as error:
        raise DeckSpaceExhausted(str(error)) from error
    try:
        yield region
    except BaseException:
        manager.free(region)
        raise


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
    """Return the raft or larger hull's initial pose at this dock."""
    if dock.large_boat is not None:
        x, z = dock.boat if boat_type.key == "raft" else dock.large_boat
        return x * 128 + 64, z * 128 + 64, dock.angle

    # Port Sarim and The Pandemonium use the captured base pose and hull offsets.
    dx, dz = boat_type.dock_fine_offset
    return (dock.boat_fine_x + dx, dock.boat_fine_z + dz, dock.angle)


# ═══════════════════════════════════════════════════════════════════
# LOC placement — deck locs via LOC_ADD_CHANGE_V3 / V3
# ═══════════════════════════════════════════════════════════════════

# TSPS BoatFacilities.Sailing.js (62775a1694d0): the same fitted
# placement is used at sea and in the yard, with different op masks.
FACILITY_OPS_AT_SEA = 0b01111
FACILITY_OPS_SHIPYARD = 0b10000
HOTSPOT_OPS_SHIPYARD = 0b00001


def hotspot_loc(region, boat_type, hotspot, facility, *, shipyard=False):
    """Resolve an instance-space placement, not a second layout table."""
    from api.sailing.facility_definitions import facility_rotation
    from content.skills.sailing.sailing_defs import DeckLoc

    x, z = instance_coord(boat_type, region, hotspot.x, hotspot.z)
    if facility is None:
        if not shipyard:
            return None
        return DeckLoc(hotspot.loc_id, x, z, hotspot.level, 10,
                       hotspot.rotation, HOTSPOT_OPS_SHIPYARD)
    return DeckLoc(facility.loc_id, x, z, hotspot.level, 10,
                   facility_rotation(hotspot, facility),
                   FACILITY_OPS_SHIPYARD if shipyard else FACILITY_OPS_AT_SEA)


def place_hotspot_locs(session, region, boat_type, boat_slot, definitions, *, shipyard=False, starter=False):
    """Project saved options and stamp the corresponding packed loc collision."""
    from api.sailing.boat_definitions import BOAT_TYPE_IDS
    from api.sailing.facility_definitions import starter_facility
    from api.sailing.sailing_state import hotspot_varbit

    for hotspot in definitions.hotspots_for(boat_type.key):
        if starter:
            value = starter_facility(BOAT_TYPE_IDS[boat_type.key], hotspot.index)
        else:
            value = session.varps.get_varbit(hotspot_varbit(boat_slot, hotspot.index))
        facility = definitions.get_facility(boat_type.key, hotspot.index, value - 1) if value > 0 else None
        loc = hotspot_loc(region, boat_type, hotspot, facility, shipyard=shipyard)
        if loc is not None:
            toggle_facility_collision(session, loc)
            yield loc


def place_deck_locs(session, region, boat_type, boat_slot, facility_definitions, *, starter=False):
    """Build the instance's loc list and stamp facility collision once at embark."""
    locs = {}
    for loc in boat_type.deck_locs:
        x, z = instance_coord(boat_type, region, loc.x, loc.z)
        locs[x, z, loc.level, loc.shape] = replace(loc, x=x, z=z)

    for loc in place_hotspot_locs(session, region, boat_type, boat_slot, facility_definitions, starter=starter):
        locs[loc.x, loc.z, loc.level, loc.shape] = loc
    return tuple(locs.values())


def build_deck_loc_packets(region, sail, locs, sail_op_flags):
    """Encode a deck snapshot under the entity's own rebuild origin."""
    # Keep the immutable placement data intact for future observers.
    locations = (replace(loc, op_flags=sail_op_flags)
                 if sail_op_flags is not None and loc.loc_id == sail.linen_loc_id
                 else loc for loc in locs)
    return encode_zone_snapshot(region, locations)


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
