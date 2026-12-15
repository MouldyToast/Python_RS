"""Cargo inventory and carrying-state loc identities."""

from types import MappingProxyType

# Revision-243 InvTypes sailing_boat_1_cargohold through sailing_boat_5_cargohold.
INV_CARGO_HOLD = MappingProxyType({slot: 962 + slot for slot in range(1, 6)})


def resolve_carrying_loc_ids(base_ids, loc_types, multiloc_table, operations):
    """Resolve the two interaction variants selected by sailing_carrying_cargo."""
    from api.config import refs

    result = set()
    for base_id in base_ids:
        transform = multiloc_table.get(base_id)
        if transform is None:
            raise ValueError(f"Cargo loc {base_id} has no packed multiloc")
        kind, selector, variants, fallback = transform
        if (kind != "varbit" or selector != refs.varbits.sailing_carrying_cargo
                or set(variants) != {0, 1} or fallback is not None):
            raise ValueError(f"Cargo loc {base_id} has unexpected carrying-state transforms")
        for state, op in enumerate(operations):
            loc_id = variants[state]
            definition = loc_types.get(loc_id)
            if definition is None or definition["ops"].get(1) != op:
                raise ValueError(f"Cargo loc {base_id}: loc {loc_id} missing {op} operation")
            result.add(loc_id)
    if not result:
        raise ValueError("No packed carrying-state loc variants")
    return frozenset(result)


def load_cargo_hold_loc_ids(definitions, loc_types, multiloc_table):
    """Table 176 parent locs -> packed Open/Deposit-held variants."""
    return resolve_carrying_loc_ids(
        (loc_id for facility in definitions.facilities.values()
         if facility.cargo_capacity is not None for loc_id in facility.loc_ids),
        loc_types, multiloc_table, ("Open", "Deposit-held"),
    )


def cargo_inventory_id(session):
    return INV_CARGO_HOLD[getattr(session, "sailing_data_slot", 1)]


def cargo_capacity_of(definitions, varps, boat_key, boat_slot, *, replacement=None):
    from content.skills.sailing.sailing_defs import hotspot_varbit

    for definition in definitions.hotspots_for(boat_key):
        hotspot, options = definition.index, definition.options
        if replacement is not None and hotspot == replacement[0]:
            value = replacement[1]
        else:
            value = varps.get_varbit(hotspot_varbit(boat_slot, hotspot))
        if 0 < value <= len(options):
            facility = definitions.facilities[options[value - 1]]
            if facility.cargo_capacity is not None:
                return facility.cargo_capacity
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
