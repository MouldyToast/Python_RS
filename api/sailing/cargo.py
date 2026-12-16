"""Cargo eligibility, per-boat inventory, capacity and carrying-state locs.

Shared hold operations follow TSPS Cargo.Sailing.js at 62775a1694d0.
Revision 243 supplies the item and category whitelist in packed table 196.
"""

from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository

# Revision-243 InvTypes sailing_boat_1_cargohold through sailing_boat_5_cargohold.
INV_CARGO_HOLD = MappingProxyType({slot: 962 + slot for slot in range(1, 6)})

CARGO_WHITELIST_TABLE = 196
COURIER_CARGO_CATEGORY = 2294
SALVAGE_CATEGORY = 2296


@dataclass(frozen=True)
class SailingCargoWhitelist:
    item_ids: frozenset[int]
    categories: frozenset[int]

    def allows(self, obj_id, obj_types, *, category=None):
        obj = obj_types.get(obj_id)
        if obj is None or obj.certtemplate >= 0:
            return False
        if category is not None:
            return obj.category == category and category in self.categories
        return obj_id in self.item_ids or obj.category in self.categories

    def side_mask(self, inventory, obj_types):
        return sum(1 << slot for slot, item in enumerate(inventory)
                   if item is not None and item[1] > 0 and self.allows(item[0], obj_types))


def load_sailing_cargo_whitelist(db: DbRepository) -> SailingCargoWhitelist:
    rows = db.get_rows(CARGO_WHITELIST_TABLE)
    if len(rows) != 1:
        raise ValueError(f"Cache {db.cache_dir}: table {CARGO_WHITELIST_TABLE}: expected one cargo whitelist row")
    row = rows[0]
    return SailingCargoWhitelist(
        item_ids=frozenset(obj_id for obj_id, in db.require_column(row, 0, (33,))),
        categories=frozenset(category for category, in db.require_column(row, 1, (41,))),
    )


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
        for state, ops in enumerate(operations):
            loc_id = variants[state]
            definition = loc_types.get(loc_id)
            for index, op in ops.items():
                if definition is None or definition.actions.get(index) != op:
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
        loc_types, multiloc_table, ({1: "Open", 2: "Deposit-all"}, {1: "Deposit-held", 2: "Deposit-all"}),
    )


def cargo_inventory_id(session):
    return INV_CARGO_HOLD[getattr(session, "sailing_data_slot", 1)]


def fitted_cargo_hold(definitions, varps, boat_key, boat_slot, *, replacement=None):
    """Resolve the fitted hotspot and hold from the active saved slot."""
    from api.sailing.sailing_state import hotspot_varbit

    for definition in definitions.hotspots_for(boat_key):
        hotspot, options = definition.index, definition.options
        if replacement is not None and hotspot == replacement[0]:
            value = replacement[1]
        else:
            value = varps.get_varbit(hotspot_varbit(boat_slot, hotspot))
        if 0 < value <= len(options):
            facility = definitions.facilities[options[value - 1]]
            if facility.cargo_capacity is not None:
                return definition, facility
    return None


def cargo_capacity_of(definitions, varps, boat_key, boat_slot, *, replacement=None):
    fitted = fitted_cargo_hold(definitions, varps, boat_key, boat_slot, replacement=replacement)
    return fitted[1].cargo_capacity if fitted is not None else 0


def active_cargo_capacity(session, server):
    boat_type = getattr(session, "sailing_boat_type", None)
    if boat_type is None:
        return 0
    return cargo_capacity_of(server.sailing_content.facilities, session.varps, boat_type.key,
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
