"""Sailing hotspots, facilities, and fitted cargo hold stats from the revision-243 cache.

The row chain follows TSPS BoatFacilities.Sailing.js at 62775a1694d0.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition
from api.skills.build_requirements import BuildRequirements
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING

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


def sailing_requirements(sailing, construction, materials, required_unlocks=()):
    return BuildRequirements(((STAT_SAILING, sailing), (STAT_CONSTRUCTION, construction)),
                             materials, required_unlocks)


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


# Table 175 ships only the option column. The placeholder loc IDs are
# supplemental, retained in their existing per-type order; rotation is
# the placeholder rendering convention, not the packed facing or side.
_PLACEHOLDER_LOCS = {
    0: (59663,),
    1: tuple(range(59664, 59671)),
    2: (*range(59671, 59682), 60720, 60721),
}


# Starter facility choices are supplemental (the 1-based positions
# previously stored in BoatTypeDef.stats). Validate them against the
# loaded option lists, rather than duplicate facility locs or coordinates.
_STARTER_FACILITY = {0: (0, 15), 1: (6, 1), 2: (10, 1)}


def initialize_facilities(varps, type_id, slot):
    """Set facility state only for a newly acquired slot, never a restore."""
    from api.sailing.sailing_state import _SLOT_FACILITIES_UNALT, boat_slot_varbit, hotspot_varbit
    from content.skills.sailing.sailing_defs import VB_SIDEPANEL_HOTSPOTS_ALL
    starter, value = _STARTER_FACILITY[type_id]
    for index in range(len(VB_SIDEPANEL_HOTSPOTS_ALL)):
        varps.set_varbit(hotspot_varbit(slot, index), value if index == starter else 0)
    varps.set_varbit(boat_slot_varbit(slot, _SLOT_FACILITIES_UNALT), 1)


def sync_facility_sidepanel(definitions, varps, boat_key, slot, *, source_varps=None):
    """Project fitted options, including empty slots, into the sidepanel."""
    from api.sailing.sailing_state import hotspot_varbit
    from content.skills.sailing.sailing_defs import VB_SIDEPANEL_HOTSPOTS_ALL

    source_varps = varps if source_varps is None else source_varps
    hotspots = definitions.hotspots_for(boat_key)
    for index, varbit in enumerate(VB_SIDEPANEL_HOTSPOTS_ALL):
        value = source_varps.get_varbit(hotspot_varbit(slot, index)) if index < len(hotspots) else 0
        if index < len(hotspots) and not 0 <= value <= len(hotspots[index].options):
            value = 0  # Don't expose an invalid client option; leave saved state alone.
        varps.set_varbit(varbit, value)


@dataclass(frozen=True)
class SailingHotspotDefinition:
    index: int
    loc_id: int
    x: int
    z: int
    level: int
    rotation: int
    facing: int
    side: int
    row_id: int
    options: tuple[int, ...]


# Facility rotation by subtype (facility_subtype from dump.dbrow).
# Existing capture-backed policy. TSPS rotationOf at 62775a1694d0
# differs for some options; leave these rotations unchanged pending acceptance.
_OUTBOARD_SUBTYPES = frozenset({1, 4, 10, 11})
#  1 = salvaging hook
#  4 = cannon
# 10 = trawling net
_FORE_SUBTYPES = frozenset({8})
#  8 = wind/gale catcher
_AFT_SUBTYPES = frozenset({14})
# 14 = anchor


def facility_rotation(hs_def, facility):
    """Return the loc rotation for a built facility.

    Uses hs_def.facing (int1 from dump.dbrow) — NOT hs_def.rotation
    (which is always 1 for placeholder rendering).

    Four categories:
      outboard → hs_def.facing          (away from boat center)
      fore     → 0                      (south/bow, constant)
      aft      → 2                      (north/stern, constant)
      inboard  → (4 - hs_def.facing) % 4 (toward boat center)
    """
    if facility.subtype in _OUTBOARD_SUBTYPES:
        return hs_def.facing
    if facility.subtype in _FORE_SUBTYPES:
        return 0
    if facility.subtype in _AFT_SUBTYPES:
        return 2
    return (4 - hs_def.facing) % 4


@dataclass(frozen=True)
class SailingFacilityDefinitions:
    hotspots_by_type: Mapping[int, tuple[SailingHotspotDefinition, ...]]
    facilities: Mapping[int, SailingFacilityDefinition]

    def hotspots_for(self, boat_key: str) -> tuple[SailingHotspotDefinition, ...]:
        return self.hotspots_by_type.get(BOAT_TYPE_IDS.get(boat_key), ())

    def get_hotspot(self, boat_key: str, index: int) -> SailingHotspotDefinition | None:
        hotspots = self.hotspots_for(boat_key)
        return hotspots[index] if 0 <= index < len(hotspots) else None

    def get_facility(self, boat_key: str, hotspot: int, option: int) -> SailingFacilityDefinition | None:
        definition = self.get_hotspot(boat_key, hotspot)
        if definition is not None and 0 <= option < len(definition.options):
            return self.facilities[definition.options[option]]
        return None

    def get_facility_by_dbrow(self, boat_key: str, hotspot: int, row_id: int):
        definition = self.get_hotspot(boat_key, hotspot)
        if definition is not None and row_id in definition.options:
            return self.facilities[row_id], definition.options.index(row_id)
        return None, -1


def load_sailing_facility_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> SailingFacilityDefinitions:
    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    hotspot_rows = {row.id: row for row in db.get_rows(HOTSPOT_TABLE)}
    facility_rows = {row.id: row for row in db.get_rows(FACILITY_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    hotspots_by_type = {}
    referenced_facilities = {}
    facilities = {}
    for type_id in BOAT_TYPE_IDS.values():
        boat = boat_rows[boats[type_id].row_id]
        hotspots = []
        packed = db.require_column(boat, BOAT_HOTSPOTS, (22, 0, 0, 74))
        placeholders = _PLACEHOLDER_LOCS[type_id]
        if len(packed) != len(placeholders):
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                             f"column {BOAT_HOTSPOTS}: placeholder count mismatch")
        for index, (coord, facing, side, hotspot_id) in enumerate(packed):
            if not 0 <= coord >> 28 <= 3 or not 0 <= facing < 4:
                raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                                 f"column {BOAT_HOTSPOTS}: invalid hotspot {index}")
            hotspot = db.require_reference(hotspot_rows, boat, BOAT_HOTSPOTS, hotspot_id, HOTSPOT_TABLE)
            options = tuple(facility_id for facility_id, in db.require_column(hotspot, HOTSPOT_OPTIONS, (74,)))
            hotspots.append(SailingHotspotDefinition(
                index=index, loc_id=placeholders[index],
                x=(coord >> 14) & 0x3fff, z=coord & 0x3fff, level=coord >> 28,
                rotation=1, facing=facing, side=side, row_id=hotspot_id, options=options,
            ))
            for facility_id in options:
                referenced_facilities[facility_id] = db.require_reference(
                    facility_rows, hotspot, HOTSPOT_OPTIONS, facility_id, FACILITY_TABLE,
                )
        hotspots_by_type[type_id] = tuple(hotspots)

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
    definitions = SailingFacilityDefinitions(MappingProxyType(hotspots_by_type), MappingProxyType(facilities))
    for key, type_id in BOAT_TYPE_IDS.items():
        index, value = _STARTER_FACILITY[type_id]
        facility = definitions.get_facility(key, index, value - 1)
        if facility is None or facility.name != "Cargo hold" or facility.cargo_capacity is None:
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boats[type_id].row_id}, "
                             f"column {BOAT_HOTSPOTS}: invalid starter facility")
    return definitions
