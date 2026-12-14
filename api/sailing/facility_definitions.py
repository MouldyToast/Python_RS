"""Sailing hotspot options and cargo hold stats from the revision-243 cache.

The row chain follows TSPS BoatFacilities.Sailing.js at 62775a1694d0.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition

HOTSPOT_TABLE = 175
FACILITY_TABLE = 176
FACILITY_STATS_TABLE = 164
BOAT_HOTSPOTS = 32
HOTSPOT_OPTIONS = 2
FACILITY_NAME = 0
FACILITY_STATS = 20
CARGO_HOLD_SIZE = 28


@dataclass(frozen=True)
class SailingFacilityDefinitions:
    hotspot_options: Mapping[int, tuple[tuple[int, ...], ...]]
    cargo_capacities: Mapping[int, int]


def load_sailing_facility_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> SailingFacilityDefinitions:
    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    hotspot_rows = {row.id: row for row in db.get_rows(HOTSPOT_TABLE)}
    facility_rows = {row.id: row for row in db.get_rows(FACILITY_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    options_by_type = {}
    referenced_facilities = {}
    capacities = {}
    for type_id in BOAT_TYPE_IDS.values():
        boat = boat_rows[boats[type_id].row_id]
        hotspots = []
        for _, _, _, hotspot_id in db.require_column(boat, BOAT_HOTSPOTS, (22, 0, 0, 74)):
            hotspot = db.require_reference(hotspot_rows, boat, BOAT_HOTSPOTS, hotspot_id, HOTSPOT_TABLE)
            options = tuple(facility_id for facility_id, in db.require_column(hotspot, HOTSPOT_OPTIONS, (74,)))
            hotspots.append(options)
            for facility_id in options:
                referenced_facilities[facility_id] = db.require_reference(
                    facility_rows, hotspot, HOTSPOT_OPTIONS, facility_id, FACILITY_TABLE,
                )
        options_by_type[type_id] = tuple(hotspots)

    for facility_id, row in referenced_facilities.items():
        name = db.require_scalar(row, FACILITY_NAME, 36)
        if not name.casefold().endswith("cargo hold"):
            continue
        stat_id = db.require_scalar(row, FACILITY_STATS, 74)
        stats = db.require_reference(stat_rows, row, FACILITY_STATS, stat_id, FACILITY_STATS_TABLE)
        capacity = db.require_scalar(stats, CARGO_HOLD_SIZE, 0)
        if capacity <= 0:
            raise ValueError(f"Cache {db.cache_dir}: table {FACILITY_STATS_TABLE}, row {stat_id}, "
                             f"column {CARGO_HOLD_SIZE}: invalid cargo capacity {capacity}")
        capacities[facility_id] = capacity
    return SailingFacilityDefinitions(MappingProxyType(options_by_type), MappingProxyType(capacities))
