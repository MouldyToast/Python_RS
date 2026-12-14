"""Cargo inventory identity for the five persistent player boat slots."""

from types import MappingProxyType

# Revision-243 InvTypes sailing_boat_1_cargohold through sailing_boat_5_cargohold.
INV_CARGO_HOLD = MappingProxyType({slot: 962 + slot for slot in range(1, 6)})


def cargo_inventory_id(session):
    return INV_CARGO_HOLD[getattr(session, "sailing_data_slot", 1)]


def cargo_capacity_of(definitions, varps, boat_key, boat_slot, *, replacement=None):
    from api.sailing.boat_definitions import BOAT_TYPE_IDS
    from content.skills.sailing.sailing_defs import hotspot_varbit

    options_by_hotspot = definitions.hotspot_options[BOAT_TYPE_IDS[boat_key]]
    for hotspot, options in enumerate(options_by_hotspot):
        if replacement is not None and hotspot == replacement[0]:
            value = replacement[1]
        else:
            value = varps.get_varbit(hotspot_varbit(boat_slot, hotspot))
        if 0 < value <= len(options):
            capacity = definitions.cargo_capacities.get(options[value - 1])
            if capacity is not None:
                return capacity
    return 0


def active_cargo_capacity(session, server):
    boat_type = getattr(session, "sailing_boat_type", None)
    if boat_type is None:
        return 0
    return cargo_capacity_of(server.sailing_facility_definitions, session.varps, boat_type.key,
                             getattr(session, "sailing_data_slot", 1))


def fit_cargo_into(cargo, capacity):
    """Move overflow into lower empty slots when a replacement hold is smaller."""
    capacity = min(capacity, cargo.size)
    if cargo.occupied_space() > capacity:
        return False
    for slot in range(capacity, cargo.size):
        if cargo[slot] is not None:
            cargo[cargo.first_free()] = cargo[slot]
            cargo[slot] = None
    return True
