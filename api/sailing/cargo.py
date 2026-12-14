"""Cargo inventory identity for the five persistent player boat slots."""

from types import MappingProxyType

# Revision-243 InvTypes sailing_boat_1_cargohold through sailing_boat_5_cargohold.
INV_CARGO_HOLD = MappingProxyType({slot: 962 + slot for slot in range(1, 6)})


def cargo_inventory_id(session):
    return INV_CARGO_HOLD[getattr(session, "sailing_data_slot", 1)]
