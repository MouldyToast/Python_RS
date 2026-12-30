"""Boarding rules from TSPS Sailing.ts (851c9dc), adapted to the live boat registry."""

from api.sailing.boat_definitions import BOAT_TYPE_IDS
from api.sailing.boat_manager import dispose_boat, get_live_boat
from api.stats.stats import STAT_SAILING, base_level
from net.worldentity_info import adopt_tracked_boat, release_tracked_boat

MOORED_RANGE = 15


def boat_at_dock(record, dock):
    boat = record.state
    return pose_at_dock(dock, boat.fine_x, boat.fine_z, boat.level)


def pose_at_dock(dock, fine_x, fine_z, level, *, drift=0):
    # TSPS measures from the gangplank for mooring points and the landing for ports.
    x, z = dock.loc if dock.is_mooring_point else dock.ret
    return (level == dock.level
            and (x - MOORED_RANGE) * 128 - drift <= fine_x < (x + MOORED_RANGE + 1) * 128 + drift
            and (z - MOORED_RANGE) * 128 - drift <= fine_z < (z + MOORED_RANGE + 1) * 128 + drift)


def unmet_dock_level(session, dock, definitions):
    requirement = definitions[dock.dbrow].level_required
    if dock.is_mooring_point:
        level = base_level(session.stats, STAT_SAILING)
    else:
        level = session.stats.get(STAT_SAILING, (1, 0))[0]
    return None if level >= requirement else requirement


def guest_refusal(guest, owner, dock, boat_definitions):
    if getattr(guest, "worldentity_ride", None) is not None:
        return "aboard", None
    boat = getattr(owner, "sailing_boat", None)
    record = get_live_boat(boat.we_index) if boat is not None and guest is not owner else None
    if record is None or record.rider_session is not owner:
        return "not-aboard", None
    if (getattr(owner, "sailing_dock", None) != dock
            or not boat_at_dock(record, dock)):
        return "not-here", None
    type_id = BOAT_TYPE_IDS[owner.sailing_boat_type.key]
    if 1 + len(record.guests) >= boat_definitions[type_id].player_capacity:
        return "full", None
    return None, record


def attach_deck(session, record, *, steering=None, guest=False):
    """Set the ride anchor and attach an owner, guest, or static-deck passenger."""
    pose = record.state
    session.worldentity_ride = (record.we_index, pose.fine_x >> 7, pose.fine_z >> 7, pose.level)
    session.sailing_boat = steering
    session.sailing_region = record.region if steering is not None or guest else None
    if guest:
        record.guests.add(session)
        session.sailing_guest_boat = record


def detach_deck(session):
    """Drop ride state before leaving or transferring to another deck."""
    guest_boat = getattr(session, "sailing_guest_boat", None)
    if guest_boat is not None:
        guest_boat.guests.discard(session)
    session.sailing_guest_boat = None
    session.sailing_boat = None
    session.sailing_region = None
    session.worldentity_ride = None
    session.we_exit_cleanup = None


def moor_boat(session, record, *, docked=True):
    """Release the helm without losing the hull's momentum or observer baselines."""
    release_tracked_boat(session, record)
    record.rider_session = None
    state = record.state
    if not docked:
        # Debug teleports and recovery do not create public docked boats.
        record.visibility_owner = session
        state.speed = 0
        record.events_pending.clear()
    state.target_speed = 0
    state.target_angle = state.angle
    state.at_helm = False
    state.helm_ticks = 0
    state.reverse = False
    record.events_ready.clear()
    session.sailing_moored_boat = record
    session.sailing_moored_slot = getattr(session, "sailing_data_slot", 1)


def reattach_moored_boat(session, dock, pose=None):
    """Reuse the existing client scene if it tracks the same allocation."""
    record = getattr(session, "sailing_moored_boat", None)
    if (record is None or get_live_boat(record.we_index) is not record
            or record.rider_session is not None
            or (not boat_at_dock(record, dock)
                and pose != (record.state.fine_x, record.state.fine_z, record.state.angle))
            or not adopt_tracked_boat(session, record.we_index)):
        return None
    record.visibility_owner = None
    record.rider_session = session
    attach_deck(session, record, steering=record.state)
    session.sailing_moored_boat = session.sailing_moored_slot = None
    return record


def despawn_moored_boat(session):
    record = getattr(session, "sailing_moored_boat", None)
    if record is not None:
        dispose_boat(record)
        session.sailing_moored_boat = session.sailing_moored_slot = None
