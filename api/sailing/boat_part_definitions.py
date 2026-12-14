"""Core shipyard upgrade options, following TSPS BoatParts.Sailing.js at 62775a1694d0."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS
from api.sailing.facility_definitions import FACILITY_STATS_TABLE

# Boat list, option table, Sailing, Construction, materials.
PART_COLUMNS = {
    "hull": (25, 178, 7, 8, 12),
    "keel": (24, 177, 6, 7, 11),
    "steering": (28, 181, 9, 10, 14),
}


@dataclass(frozen=True)
class SailingPartDefinition:
    row_id: int
    sailing_requirement: int
    construction_requirement: int
    materials: tuple[tuple[int, int], ...]
    construction_xp: int
    loc_id: int | None = None
    rapid_resistance: int = 0


@dataclass(frozen=True)
class SailingBoatParts:
    upgrades: Mapping[str, tuple[SailingPartDefinition, ...]]
    unpainted_trim_locs: tuple[int, ...]


def load_sailing_boat_parts(db, boats):
    data_path = Path(__file__).resolve().parents[2] / "data" / "sailing_parts_data.json"
    with data_path.open(encoding="utf-8") as file:
        construction_xp = json.load(file)["part_construction_xp"]
    rows = {table: {row.id: row for row in db.get_rows(table)}
            for table in (BOAT_TABLE, 177, 178, 181, 186, FACILITY_STATS_TABLE)}
    result = {}
    for key, type_id in BOAT_TYPE_IDS.items():
        boat = rows[BOAT_TABLE][boats[type_id].row_id]
        upgrades = {}
        for part, (column, table, sailing, construction, materials) in PART_COLUMNS.items():
            if db.get_column(boat, column) is None and part == "keel":
                upgrades[part] = ()
                continue
            options = db.require_column(boat, column, (74,))
            xp = construction_xp[key][part]
            if not options or len(options) != len(xp):
                raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                                 f"column {column}: part options do not match {data_path}")
            built = []
            for (row_id,), award in zip(options, xp, strict=True):
                row = db.require_reference(rows[table], boat, column, row_id, table)
                loc = None
                rapids = 0
                if part == "keel":
                    loc = db.require_column(row, 3, (22, 30, 0, 8))[0][1]
                elif part == "steering":
                    loc = db.require_column(row, 6, (22, 30, 0, 8, 74))[0][1]
                    stat_id = db.require_scalar(row, 15, 74)
                    stats = db.require_reference(rows[FACILITY_STATS_TABLE], row, 15, stat_id, FACILITY_STATS_TABLE)
                    rapids = db.require_scalar(stats, 22, 0)
                built.append(SailingPartDefinition(row_id, db.require_scalar(row, sailing, 0),
                                                   db.require_scalar(row, construction, 0),
                                                   db.require_column(row, materials, (13, 0)), award, loc, rapids))
            upgrades[part] = tuple(built)

        trims = []
        if db.get_column(boat, 30) is not None:
            options = db.require_column(boat, 30, (74,))
            for row_id, in options[:len(upgrades["hull"])]:
                trim = db.require_reference(rows[186], boat, 30, row_id, 186)
                trims.append(db.require_column(trim, 2, (22, 30, 0, 8))[0][1])
        result[type_id] = SailingBoatParts(MappingProxyType(upgrades), tuple(trims))
    return MappingProxyType(result)


def fitted_part(parts, varps, slot, part, replacement=None):
    from content.skills.sailing.sailing_defs import _SLOT_HULL, _SLOT_KEEL, _SLOT_STEERING, boat_slot_varbit

    offsets = {"hull": _SLOT_HULL, "keel": _SLOT_KEEL, "steering": _SLOT_STEERING}
    options = parts.upgrades[part]
    if not options:
        return 0, None
    tier = replacement[1] if replacement and replacement[0] == part else varps.get_varbit(
        boat_slot_varbit(slot, offsets[part]),
    )
    if not 0 <= tier < len(options):
        tier = 0
    return tier, options[tier]


def fit_boat_part_models(boat_type, parts, varps, slot, replacement=None):
    hull_tier, _ = fitted_part(parts, varps, slot, "hull", replacement)
    _, keel = fitted_part(parts, varps, slot, "keel", replacement)
    _, steering = fitted_part(parts, varps, slot, "steering", replacement)
    template = (boat_type.subscene_base[0] // 8 + hull_tier, boat_type.template_zone[1])
    part_locs = {item.loc_id: keel.loc_id for item in parts.upgrades["keel"]} if keel else {}
    part_locs.update({item.loc_id: steering.loc_id for item in parts.upgrades["steering"]})
    if parts.unpainted_trim_locs:
        part_locs.update(dict.fromkeys(parts.unpainted_trim_locs, parts.unpainted_trim_locs[hull_tier]))
    if template == boat_type.template_zone and all(part_locs.get(loc.loc_id, loc.loc_id) == loc.loc_id
                                                  for loc in boat_type.deck_locs):
        return boat_type
    return replace(boat_type, template_zone=template, deck_locs=[
        replace(loc, loc_id=part_locs[loc.loc_id]) if loc.loc_id in part_locs else loc
        for loc in boat_type.deck_locs
    ])
