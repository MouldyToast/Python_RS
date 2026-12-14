"""Mast and sail options from DB tables 166, 179 and 164.

Field selection and acceleration follow TSPS BoatParts.Sailing.js at 62775a1694d0.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition
from api.sailing.facility_definitions import FACILITY_STATS_TABLE

SAIL_TABLE = 179
BOAT_SAIL_OPTIONS = 26
SAIL_STATS = 13
STAT_STORM_RESISTANCE = 21
STAT_EXTRA_ACCELERATION = 26
STAT_BOOST_DURATION = 27

# TSPS applies half a tile of base acceleration before the mast's extra acceleration.
BASE_ACCELERATION = 64


@dataclass(frozen=True)
class SailingMastDefinition:
    row_id: int
    name: str
    sailing_requirement: int
    construction_requirement: int
    storm_resistance: int
    acceleration: int
    boost_ticks: int
    trim_xp: float


def load_sailing_mast_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> Mapping[int, tuple[SailingMastDefinition, ...]]:
    xp_path = Path(__file__).resolve().parents[2] / "data" / "sailing_mast_trim_xp.json"
    with xp_path.open(encoding="utf-8") as file:
        trim_xp = json.load(file)["trim_xp"]

    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    sail_rows = {row.id: row for row in db.get_rows(SAIL_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    by_type = {}
    for type_id in BOAT_TYPE_IDS.values():
        boat = boat_rows[boats[type_id].row_id]
        options = db.require_column(boat, BOAT_SAIL_OPTIONS, (74,))
        if not options or len(options) != len(trim_xp):
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                             f"column {BOAT_SAIL_OPTIONS}: sail options do not match {xp_path}")
        masts = []
        for (row_id,), xp in zip(options, trim_xp, strict=True):
            sail = db.require_reference(sail_rows, boat, BOAT_SAIL_OPTIONS, row_id, SAIL_TABLE)
            stat_id = db.require_scalar(sail, SAIL_STATS, 74)
            stats = db.require_reference(stat_rows, sail, SAIL_STATS, stat_id, FACILITY_STATS_TABLE)
            masts.append(SailingMastDefinition(
                row_id=row_id,
                name=db.require_scalar(sail, 0, 36),
                sailing_requirement=db.require_scalar(sail, 6, 0),
                construction_requirement=db.require_scalar(sail, 7, 0),
                storm_resistance=db.require_scalar(stats, STAT_STORM_RESISTANCE, 0),
                acceleration=BASE_ACCELERATION + db.require_scalar(stats, STAT_EXTRA_ACCELERATION, 0),
                boost_ticks=db.require_scalar(stats, STAT_BOOST_DURATION, 0),
                trim_xp=xp,
            ))
        by_type[type_id] = tuple(masts)
    return MappingProxyType(by_type)


def fitted_mast(definitions, varps, boat_key, boat_slot):
    from content.skills.sailing.sailing_defs import _SLOT_SAIL, boat_slot_varbit

    options = definitions[BOAT_TYPE_IDS[boat_key]]
    tier = varps.get_varbit(boat_slot_varbit(boat_slot, _SLOT_SAIL))
    if not 0 <= tier < len(options):
        tier = 0
    return tier, options[tier]
