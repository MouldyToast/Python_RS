"""Hull and keel stats from revision-243 DB tables 166, 177, 178 and 164.

Stat ownership and composition follow TSPS BoatParts.Sailing.js at 62775a1694d0.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition
from api.sailing.facility_definitions import FACILITY_STATS_TABLE

KEEL_TABLE = 177
HULL_TABLE = 178
BOAT_KEEL_OPTIONS = 24
BOAT_HULL_OPTIONS = 25
KEEL_STATS = 12
HULL_STATS = 13
STAT_HITPOINTS = 0
STAT_ARMOUR = 10
STAT_BASE_SPEED = 24
STAT_SPEED_CAP = 25


@dataclass(frozen=True)
class SailingHullDefinition:
    row_id: int
    hitpoints: int
    base_speed: int
    speed_cap: int


@dataclass(frozen=True)
class SailingKeelDefinition:
    row_id: int
    hitpoints: int
    armour: int


@dataclass(frozen=True)
class SailingHullKeelDefinitions:
    hulls: Mapping[int, tuple[SailingHullDefinition, ...]]
    keels: Mapping[int, tuple[SailingKeelDefinition, ...]]


@dataclass(frozen=True)
class FittedHullKeel:
    hull_tier: int
    keel_tier: int
    hitpoints: int
    armour: int
    base_speed: int
    speed_cap: int


def load_sailing_hull_keel_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> SailingHullKeelDefinitions:
    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    hull_rows = {row.id: row for row in db.get_rows(HULL_TABLE)}
    keel_rows = {row.id: row for row in db.get_rows(KEEL_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    hulls = {}
    keels = {}
    for type_id in BOAT_TYPE_IDS.values():
        boat = boat_rows[boats[type_id].row_id]
        hull_options = db.require_column(boat, BOAT_HULL_OPTIONS, (74,))
        if not hull_options:
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                             f"column {BOAT_HULL_OPTIONS}: expected a base hull option")
        hulls_for_boat = []
        for row_id, in hull_options:
            hull = db.require_reference(hull_rows, boat, BOAT_HULL_OPTIONS, row_id, HULL_TABLE)
            stat_id = db.require_scalar(hull, HULL_STATS, 74)
            stats = db.require_reference(stat_rows, hull, HULL_STATS, stat_id, FACILITY_STATS_TABLE)
            hulls_for_boat.append(SailingHullDefinition(
                row_id=row_id,
                hitpoints=db.require_scalar(stats, STAT_HITPOINTS, 0),
                base_speed=db.require_scalar(stats, STAT_BASE_SPEED, 0),
                speed_cap=db.require_scalar(stats, STAT_SPEED_CAP, 0),
            ))
        hulls[type_id] = tuple(hulls_for_boat)

        keels_for_boat = []
        if db.get_column(boat, BOAT_KEEL_OPTIONS) is not None:
            for row_id, in db.require_column(boat, BOAT_KEEL_OPTIONS, (74,)):
                keel = db.require_reference(keel_rows, boat, BOAT_KEEL_OPTIONS, row_id, KEEL_TABLE)
                stat_id = db.require_scalar(keel, KEEL_STATS, 74)
                stats = db.require_reference(stat_rows, keel, KEEL_STATS, stat_id, FACILITY_STATS_TABLE)
                keels_for_boat.append(SailingKeelDefinition(
                    row_id=row_id,
                    hitpoints=db.require_scalar(stats, STAT_HITPOINTS, 0),
                    armour=db.require_scalar(stats, STAT_ARMOUR, 0),
                ))
        keels[type_id] = tuple(keels_for_boat)
    return SailingHullKeelDefinitions(MappingProxyType(hulls), MappingProxyType(keels))


def fitted_hull_keel(definitions: SailingHullKeelDefinitions, varps, boat_key, boat_slot) -> FittedHullKeel:
    from content.skills.sailing.sailing_defs import _SLOT_HULL, _SLOT_KEEL, boat_slot_varbit

    type_id = BOAT_TYPE_IDS[boat_key]
    hulls, keels = definitions.hulls[type_id], definitions.keels[type_id]
    hull_tier = varps.get_varbit(boat_slot_varbit(boat_slot, _SLOT_HULL))
    keel_tier = varps.get_varbit(boat_slot_varbit(boat_slot, _SLOT_KEEL))
    if not 0 <= hull_tier < len(hulls):
        hull_tier = 0
    if not 0 <= keel_tier < len(keels):
        keel_tier = 0
    hull = hulls[hull_tier]
    keel = keels[keel_tier] if keels else None
    return FittedHullKeel(
        hull_tier=hull_tier,
        keel_tier=keel_tier,
        hitpoints=hull.hitpoints + (keel.hitpoints if keel else 0),
        armour=keel.armour if keel else 0,
        base_speed=hull.base_speed,
        speed_cap=hull.speed_cap,
    )
