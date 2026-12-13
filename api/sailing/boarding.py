"""Boarding rules from TSPS Sailing.ts (851c9dc), adapted to the live boat registry."""

from api.sailing.boat_manager import get_live_boat

# Cache 2796, DB table 166 player_capacity, including the captain.
PLAYER_CAPACITY = {"raft": 2, "skiff": 5, "sloop": 10}
MOORED_RANGE = 15


def boat_at_dock(record, dock):
    boat = record.state
    # TSPS measures from the gangplank for mooring points and the landing for ports.
    x, z = dock.loc if dock.is_mooring_point else dock.ret
    return (boat.level == dock.level
            and max(abs((boat.fine_x >> 7) - x), abs((boat.fine_z >> 7) - z)) <= MOORED_RANGE)


def guest_refusal(guest, owner, dock):
    if getattr(guest, "worldentity_ride", None) is not None:
        return "aboard", None
    boat = getattr(owner, "sailing_boat", None)
    record = get_live_boat(boat.we_index) if boat is not None and guest is not owner else None
    if record is None or record.rider_session is not owner:
        return "not-aboard", None
    if (getattr(owner, "sailing_dock", None) != dock
            or not boat_at_dock(record, dock)):
        return "not-here", None
    if 1 + len(record.guests) >= PLAYER_CAPACITY[owner.sailing_boat_type.key]:
        return "full", None
    return None, record
