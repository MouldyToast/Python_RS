"""Sailing hotspots, facilities, and fitted cargo hold stats from the revision-243 cache.

The row chain follows TSPS BoatFacilities.Sailing.js at 62775a1694d0.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.build_requirements import sailing_requirements
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition

HOTSPOT_TABLE = 175
FACILITY_TABLE = 176
FACILITY_STATS_TABLE = 164
BOAT_HOTSPOTS = 32
HOTSPOT_OPTIONS = 2
FACILITY_NAME = 0
FACILITY_SUBTYPE = 4
FACILITY_LOCS = 6
FACILITY_SAILING = 12
FACILITY_CONSTRUCTION = 13
FACILITY_MATERIALS = 17
FACILITY_STATS = 20
CARGO_HOLD_SIZE = 28


@dataclass(frozen=True)
class SailingFacilityDefinition:
    dbrow_id: int
    loc_ids: tuple[int, ...]
    materials: tuple[tuple[int, int], ...]
    con_req: int
    sail_req: int
    name: str
    subtype: int
    cargo_capacity: int | None = None
    required_unlocks: tuple[int, ...] = ()

    @property
    def build_requirements(self):
        return sailing_requirements(self.sail_req, self.con_req, self.materials, self.required_unlocks)

    @property
    def loc_id(self) -> int:
        return self.loc_ids[0]


@dataclass(frozen=True)
class SailingFacilityDefinitions:
    hotspot_options: Mapping[int, tuple[tuple[int, ...], ...]]
    facilities: Mapping[int, SailingFacilityDefinition]

    def options_for(self, boat_key: str) -> tuple[tuple[int, ...], ...]:
        return self.hotspot_options.get(BOAT_TYPE_IDS.get(boat_key), ())

    def get_facility(self, boat_key: str, hotspot: int, option: int) -> SailingFacilityDefinition | None:
        hotspots = self.options_for(boat_key)
        if 0 <= hotspot < len(hotspots) and 0 <= option < len(hotspots[hotspot]):
            return self.facilities[hotspots[hotspot][option]]
        return None

    def get_facility_by_dbrow(self, boat_key: str, hotspot: int, row_id: int):
        hotspots = self.options_for(boat_key)
        if 0 <= hotspot < len(hotspots):
            options = hotspots[hotspot]
            if row_id in options:
                return self.facilities[row_id], options.index(row_id)
        return None, -1


def load_sailing_facility_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> SailingFacilityDefinitions:
    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    hotspot_rows = {row.id: row for row in db.get_rows(HOTSPOT_TABLE)}
    facility_rows = {row.id: row for row in db.get_rows(FACILITY_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    options_by_type = {}
    referenced_facilities = {}
    facilities = {}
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
        capacity = None
        if name.casefold().endswith("cargo hold"):
            stat_id = db.require_scalar(row, FACILITY_STATS, 74)
            stats = db.require_reference(stat_rows, row, FACILITY_STATS, stat_id, FACILITY_STATS_TABLE)
            capacity = db.require_scalar(stats, CARGO_HOLD_SIZE, 0)
            if capacity <= 0:
                raise ValueError(f"Cache {db.cache_dir}: table {FACILITY_STATS_TABLE}, row {stat_id}, "
                                 f"column {CARGO_HOLD_SIZE}: invalid cargo capacity {capacity}")

        loc_ids = tuple(loc_id for loc_id, in db.require_column(row, FACILITY_LOCS, (30,)))
        if not loc_ids:
            raise ValueError(f"Cache {db.cache_dir}: table {FACILITY_TABLE}, row {facility_id}, "
                             f"column {FACILITY_LOCS}: expected a primary facility loc")
        facilities[facility_id] = SailingFacilityDefinition(
            dbrow_id=facility_id,
            loc_ids=loc_ids,
            materials=db.require_column(row, FACILITY_MATERIALS, (13, 0)),
            con_req=db.require_scalar(row, FACILITY_CONSTRUCTION, 0),
            sail_req=db.require_scalar(row, FACILITY_SAILING, 0),
            name=name,
            subtype=db.require_scalar(row, FACILITY_SUBTYPE, 0),
            cargo_capacity=capacity,
        )
    return SailingFacilityDefinitions(MappingProxyType(options_by_type), MappingProxyType(facilities))
