"""Core shipyard upgrade options, following TSPS BoatParts.Sailing.js at 62775a1694d0."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

from api.config import refs
from api.sailing.build_requirements import sailing_requirements
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS
from api.sailing.facility_definitions import FACILITY_STATS_TABLE

# Boat list, option table, Sailing, Construction, materials.
PART_COLUMNS = {
    "hull": (25, 178, 7, 8, 12),
    "keel": (24, 177, 6, 7, 11),
    "steering": (28, 181, 9, 10, 14),
    "sail_pattern": (27, 230, 6, 7, 11),
    "flag": (29, 184, 6, 7, 11),
    "trim": (30, 186, 5, 6, 10),
    "brazier": (31, 185, 7, 8, 12),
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
    placement: tuple[int, int, int, int, int] | None = None
    value: int | None = None
    kept_materials: frozenset[int] = frozenset()
    icy_seas_resistance: int = 0
    required_unlocks: tuple[int, ...] = ()

    @property
    def build_requirements(self):
        return sailing_requirements(self.sailing_requirement, self.construction_requirement,
                                    self.materials, self.required_unlocks)


@dataclass(frozen=True)
class SailingBoatParts:
    upgrades: Mapping[str, tuple[SailingPartDefinition, ...]]

    @property
    def unpainted_trim_count(self) -> int:
        return min(len(self.upgrades.get("trim", ())), len(self.upgrades["hull"]))


def part_placement(coord, rotation, shape):
    return ((coord >> 14) & 0x3fff, coord & 0x3fff, (coord >> 28) & 3, shape, rotation)


def load_sailing_boat_parts(db, boats):
    data_path = Path(__file__).resolve().parents[2] / "data" / "sailing_parts_data.json"
    with data_path.open(encoding="utf-8") as file:
        supplemental = json.load(file)
    construction_xp = supplemental["part_construction_xp"]
    cosmetic_xp = supplemental["cosmetic_construction_xp"]
    flag_materials = frozenset(supplemental["kept_flag_materials"])
    rows = {table: {row.id: row for row in db.get_rows(table)}
            for table in (BOAT_TABLE, 177, 178, 181, 184, 185, 186, 230, FACILITY_STATS_TABLE)}
    result = {}
    for key, type_id in BOAT_TYPE_IDS.items():
        boat = rows[BOAT_TABLE][boats[type_id].row_id]
        upgrades = {}
        for part, (column, table, sailing, construction, materials) in PART_COLUMNS.items():
            if db.get_column(boat, column) is None and part in ("keel", "trim"):
                upgrades[part] = ()
                continue
            options = db.require_column(boat, column, (74,))
            if part == "sail_pattern":
                xp = (0,) * len(options)
            elif part in ("trim", "flag", "brazier"):
                xp = (cosmetic_xp[key][part],) * len(options)
            else:
                xp = construction_xp[key][part]
            if not options or len(options) != len(xp):
                raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                                 f"column {column}: part options do not match {data_path}")
            built = []
            for (row_id,), award in zip(options, xp, strict=True):
                row = db.require_reference(rows[table], boat, column, row_id, table)
                loc = None
                rapids = 0
                placement = None
                value = None
                icy_seas = 0
                if part == "sail_pattern":
                    loc, coord, rotation, shape, _ = db.require_column(row, 12, (30, 22, 0, 8, 74))[0]
                    placement = part_placement(coord, rotation, shape)
                elif part == "steering":
                    coord, loc, rotation, shape, _ = db.require_column(row, 6, (22, 30, 0, 8, 74))[0]
                    placement = part_placement(coord, rotation, shape)
                    stat_id = db.require_scalar(row, 15, 74)
                    stats = db.require_reference(rows[FACILITY_STATS_TABLE], row, 15, stat_id, FACILITY_STATS_TABLE)
                    rapids = db.require_scalar(stats, 22, 0)
                elif part in ("keel", "trim", "steering", "flag", "brazier"):
                    loc_column = {"keel": 3, "trim": 2, "flag": 5, "brazier": 6}[part]
                    coord, loc, rotation, shape = db.require_column(row, loc_column, (22, 30, 0, 8))[0]
                    placement = part_placement(coord, rotation, shape)
                    if part == "flag":
                        value = db.require_scalar(row, 13, 0)
                    elif part == "brazier":
                        value = 1
                        stat_id = db.require_scalar(row, 13, 74)
                        stats = db.require_reference(rows[FACILITY_STATS_TABLE], row, 13, stat_id, FACILITY_STATS_TABLE)
                        icy_seas = db.require_scalar(stats, 32, 0)

                no_finish = ((part == "sail_pattern" and not built)
                             or (part == "trim" and len(built) < len(upgrades["hull"])))
                if no_finish:
                    award = 0
                sail_level = 1 if no_finish and db.get_column(row, sailing) is None else db.require_scalar(row, sailing, 0)
                con_level = (1 if no_finish and db.get_column(row, construction) is None
                             else db.require_scalar(row, construction, 0))
                cost = (() if no_finish and db.get_column(row, materials) is None
                        else db.require_column(row, materials, (13, 0)))
                built.append(SailingPartDefinition(
                    row_id, sail_level, con_level, cost, award, loc, rapids, placement, value,
                    flag_materials if part == "flag" else frozenset(), icy_seas,
                    # Preserve the previously enforced runtime unlock; do not
                    # infer requirements for other records from their names.
                    required_unlocks=(refs.varbits.lost_schematic_eternal_brazier,) if part == "brazier" else (),
                ))
            upgrades[part] = tuple(built)

        result[type_id] = SailingBoatParts(MappingProxyType(upgrades))
    return MappingProxyType(result)


def fitted_part(parts, varps, slot, part, replacement=None):
    from content.skills.sailing.sailing_defs import (
        _SLOT_BRAZIER, _SLOT_FLAG, _SLOT_HULL, _SLOT_KEEL, _SLOT_STEERING, _SLOT_TRIM,
        boat_slot_varbit, sail_pattern_varbit,
    )

    offsets = {"hull": _SLOT_HULL, "keel": _SLOT_KEEL, "steering": _SLOT_STEERING,
               "trim": _SLOT_TRIM, "flag": _SLOT_FLAG, "brazier": _SLOT_BRAZIER}
    options = parts.upgrades.get(part, ())
    if not options:
        return 0, None
    varbit = sail_pattern_varbit(slot) if part == "sail_pattern" else boat_slot_varbit(slot, offsets[part])
    tier = replacement[1] if replacement and replacement[0] == part else varps.get_varbit(varbit)
    if part in ("flag", "brazier"):
        option = next((option for option in options if option.value == tier), None)
        return (tier, option) if option is not None else (0, None)
    if part == "trim" and not parts.unpainted_trim_count <= tier < len(options):
        tier, _ = fitted_part(parts, varps, slot, "hull", replacement)
    if not 0 <= tier < len(options):
        tier = 0
    return tier, options[tier]


def fit_boat_part_models(boat_type, parts, varps, slot, replacement=None):
    from content.skills.sailing.sailing_defs import DeckLoc

    hull_tier, _ = fitted_part(parts, varps, slot, "hull", replacement)
    _, keel = fitted_part(parts, varps, slot, "keel", replacement)
    _, steering = fitted_part(parts, varps, slot, "steering", replacement)
    template = (boat_type.subscene_base[0] // 8 + hull_tier, boat_type.template_zone[1])
    _, trim = fitted_part(parts, varps, slot, "trim", replacement)
    # Core parts retain their original order ahead of the rest of the deck.
    core = [DeckLoc(option.loc_id, *option.placement, 0b1111)
            for option in (keel, trim, steering) if option is not None]
    removable = {option.loc_id for part in ("keel", "trim", "steering", "flag", "brazier")
                 for option in parts.upgrades.get(part, ())}
    added = []
    for part in ("flag", "brazier"):
        _, option = fitted_part(parts, varps, slot, part, replacement)
        if option is not None:
            added.append(DeckLoc(option.loc_id, *option.placement, 0))

    deck_locs = core + [
        loc for loc in boat_type.deck_locs if loc.loc_id not in removable
    ] + added
    helm_tile = steering.placement[:2]
    if template == boat_type.template_zone and deck_locs == boat_type.deck_locs and helm_tile == boat_type.helm_tile:
        return boat_type
    return replace(boat_type, template_zone=template, deck_locs=deck_locs, helm_tile=helm_tile)


_COSMETIC_VARBITS = {
    "trim": refs.varbits.sailing_sidepanel_facility_trim,
    "flag": refs.varbits.sailing_sidepanel_facility_flag,
    "brazier": refs.varbits.sailing_sidepanel_facility_brazier,
}
_ICY_SEAS_RESISTANCE = refs.varbits.sailing_sidepanel_boat_icyseas_resistant


def sync_cosmetic_sidepanel(varps, parts, slot, *, source_varps=None):
    source_varps = varps if source_varps is None else source_varps
    for part, varbit in _COSMETIC_VARBITS.items():
        value, option = fitted_part(parts, source_varps, slot, part)
        varps.set_varbit(varbit, value)
        if part == "brazier":
            varps.set_varbit(_ICY_SEAS_RESISTANCE, option.icy_seas_resistance if option else 0)


def clear_cosmetic_sidepanel(varps):
    for varbit in (*_COSMETIC_VARBITS.values(), _ICY_SEAS_RESISTANCE):
        varps.set_varbit(varbit, 0)
