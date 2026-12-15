"""Boat options, fitted stats and deck parts from TSPS BoatParts.Sailing.js (62775a1694d0)."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.config import refs
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition
from api.sailing.facility_definitions import FACILITY_STATS_TABLE, sailing_requirements, load_sailing_schematics

# Table 166 list column, option table, Sailing, Construction, materials.
PART_COLUMNS = {
    "hull": (25, 178, 7, 8, 12),
    "keel": (24, 177, 6, 7, 11),
    "sails": (26, 179, 6, 7, 11),
    "steering": (28, 181, 9, 10, 14),
    "sail_pattern": (27, 230, 6, 7, 11),
    "flag": (29, 184, 6, 7, 11),
    "trim": (30, 186, 5, 6, 10),
    "brazier": (31, 185, 7, 8, 12),
}

# Option stats reference column and its fields in table 164.
PART_STATS = {
    "hull": (13, {"hitpoints": 0, "base_speed": 24, "speed_cap": 25}),
    "keel": (12, {"hitpoints": 0, "armour": 10, "crystal_flecked_resistance": 30}),
    "sails": (13, {"storm_resistance": 21, "extra_acceleration": 26, "boost_ticks": 27}),
    "steering": (15, {"rapid_resistance": 22}),
    "brazier": (13, {"icy_seas_resistance": 32}),
}

BASE_ACCELERATION = 64


@dataclass(frozen=True)
class SailingPartDefinition:
    row_id: int
    sailing_requirement: int
    construction_requirement: int
    materials: tuple[tuple[int, int], ...]
    construction_xp: int
    loc_id: int | None = None
    placement: tuple[int, int, int, int, int] | None = None
    value: int | None = None
    kept_materials: frozenset[int] = frozenset()
    required_unlocks: tuple[int, ...] = ()
    hitpoints: int = 0
    armour: int = 0
    base_speed: int = 0
    speed_cap: int = 0
    storm_resistance: int = 0
    rapid_resistance: int = 0
    crystal_flecked_resistance: int = 0
    icy_seas_resistance: int = 0
    extra_acceleration: int = 0
    boost_ticks: int = 0
    name: str = ""
    trim_xp: float = 0
    cloth_loc_id: int | None = None

    @property
    def build_requirements(self):
        return sailing_requirements(self.sailing_requirement, self.construction_requirement,
                                    self.materials, self.required_unlocks)


@dataclass(frozen=True)
class BoatStats:
    hitpoints: int
    armour: int
    base_speed: int
    speed_cap: int
    acceleration: int
    boost_ticks: int
    storm_resistance: int
    rapid_resistance: int
    crystal_flecked_resistance: int
    icy_seas_resistance: int


@dataclass(frozen=True)
class FittedBoatParts:
    selections: Mapping[str, tuple[int, SailingPartDefinition | None]]

    def tier(self, part):
        return self.selections[part][0]

    def part(self, part):
        return self.selections[part][1]

    def stats(self) -> BoatStats:
        hull = self.part("hull")
        keel = self.part("keel")
        sails = self.part("sails")
        steering = self.part("steering")
        brazier = self.part("brazier")
        return BoatStats(
            hitpoints=hull.hitpoints + (keel.hitpoints if keel else 0),
            armour=keel.armour if keel else 0,
            base_speed=hull.base_speed,
            speed_cap=hull.speed_cap,
            acceleration=BASE_ACCELERATION + sails.extra_acceleration,
            boost_ticks=sails.boost_ticks,
            storm_resistance=sails.storm_resistance,
            rapid_resistance=steering.rapid_resistance,
            crystal_flecked_resistance=keel.crystal_flecked_resistance if keel else 0,
            icy_seas_resistance=brazier.icy_seas_resistance if brazier else 0,
        )


@dataclass(frozen=True)
class SailingBoatParts:
    upgrades: Mapping[str, tuple[SailingPartDefinition, ...]]

    @property
    def unpainted_trim_count(self) -> int:
        return min(len(self.upgrades["trim"]), len(self.upgrades["hull"]))

    def option_for(self, row_id):
        for part, options in self.upgrades.items():
            for tier, option in enumerate(options):
                if option.row_id != row_id:
                    continue
                if part in ("flag", "brazier"):
                    tier = option.value
                elif part == "trim" and tier < self.unpainted_trim_count:
                    tier = None
                return part, tier, option
        return None

    def fitted_part(self, varps, slot, part, replacement=None):
        options = self.upgrades[part]
        if not options:
            return 0, None
        tier = replacement[1] if replacement and replacement[0] == part else varps.get_varbit(part_varbit(slot, part))
        if part in ("flag", "brazier"):
            option = next((option for option in options if option.value == tier), None)
            return (tier, option) if option is not None else (0, None)
        if part == "trim" and not self.unpainted_trim_count <= tier < len(options):
            tier, _ = self.fitted_part(varps, slot, "hull", replacement)
        if not 0 <= tier < len(options):
            tier = 0
        return tier, options[tier]

    def fitted(self, varps, slot, replacement=None) -> FittedBoatParts:
        return FittedBoatParts(MappingProxyType({
            part: self.fitted_part(varps, slot, part, replacement) for part in self.upgrades
        }))

    def spec_for(self, boat_type, fitted):
        from content.skills.sailing.sailing_defs import DeckLoc

        boat_type = _fit_sail_model(boat_type, fitted.part("sails"), fitted.part("sail_pattern"),
                                    patterned=bool(fitted.tier("sail_pattern")))
        hull_tier = fitted.tier("hull")
        steering = fitted.part("steering")
        # Keep core parts before the rest of the deck, in the captured order.
        core_parts = (fitted.part("keel"), fitted.part("trim"), steering)
        core = [DeckLoc(option.loc_id, *option.placement, 0b1111) for option in core_parts if option is not None]
        removable = {option.loc_id for part in ("keel", "trim", "steering", "flag", "brazier")
                     for option in self.upgrades[part]}
        cosmetics = (fitted.part("flag"), fitted.part("brazier"))
        deck_locs = core + [loc for loc in boat_type.deck_locs if loc.loc_id not in removable] + [
            DeckLoc(option.loc_id, *option.placement, 0) for option in cosmetics if option is not None
        ]
        helm_tile = steering.placement[:2]
        if hull_tier == boat_type.hull_tier and deck_locs == boat_type.deck_locs and helm_tile == boat_type.helm_tile:
            return boat_type
        return replace(boat_type, hull_tier=hull_tier, deck_locs=deck_locs, helm_tile=helm_tile)


def part_varbit(slot, part):
    from api.sailing.sailing_state import (
        _SLOT_BRAZIER, _SLOT_FLAG, _SLOT_HULL, _SLOT_KEEL, _SLOT_SAIL, _SLOT_STEERING, _SLOT_TRIM,
        boat_slot_varbit, sail_pattern_varbit,
    )

    if part == "sail_pattern":
        return sail_pattern_varbit(slot)
    offsets = {"hull": _SLOT_HULL, "keel": _SLOT_KEEL, "sails": _SLOT_SAIL, "steering": _SLOT_STEERING,
               "trim": _SLOT_TRIM, "flag": _SLOT_FLAG, "brazier": _SLOT_BRAZIER}
    return boat_slot_varbit(slot, offsets[part])


def _part_model(db, row, part):
    if part == "hull":
        # The hull loc is baked into the template selected by the hull tier.
        return db.require_scalar(row, 3, 30), None
    if part in ("sails", "sail_pattern"):
        loc, coord, rotation, shape, _ = db.require_column(row, 12, (30, 22, 0, 8, 74))[0]
    elif part == "steering":
        coord, loc, rotation, shape, _ = db.require_column(row, 6, (22, 30, 0, 8, 74))[0]
    else:
        column = {"keel": 3, "trim": 2, "flag": 5, "brazier": 6}[part]
        coord, loc, rotation, shape = db.require_column(row, column, (22, 30, 0, 8))[0]
    return loc, ((coord >> 14) & 0x3fff, coord & 0x3fff, (coord >> 28) & 3, shape, rotation)


def _read_part_stats(db, stat_rows, row, part):
    if part not in PART_STATS:
        return {}
    column, fields = PART_STATS[part]
    stat_id = db.require_scalar(row, column, 74)
    stats = db.require_reference(stat_rows, row, column, stat_id, FACILITY_STATS_TABLE)
    return {field: db.require_scalar(stats, stat_column, 0) for field, stat_column in fields.items()}


def load_sailing_boat_parts(db: DbRepository, boats: Mapping[int, SailingBoatDefinition], *, schematics=None) -> Mapping[int, SailingBoatParts]:
    data_path = Path(__file__).resolve().parents[2] / "data" / "sailing_parts_data.json"
    if schematics is None:
        schematics = load_sailing_schematics(db)
    with data_path.open(encoding="utf-8") as file:
        supplemental = json.load(file)
    trim_xp = supplemental["trim_xp"]
    flag_materials = frozenset(supplemental["kept_flag_materials"])
    tables = (BOAT_TABLE, FACILITY_STATS_TABLE, *(columns[1] for columns in PART_COLUMNS.values()))
    rows = {table: {row.id: row for row in db.get_rows(table)} for table in tables}
    catalog = {}
    for key, type_id in BOAT_TYPE_IDS.items():
        boat = rows[BOAT_TABLE][boats[type_id].row_id]
        cloth_locs = supplemental["sail_cloth_locs"][key]
        upgrades = {}
        for part, (column, table, sailing, construction, materials) in PART_COLUMNS.items():
            if part in ("keel", "trim") and db.get_column(boat, column) is None:
                upgrades[part] = ()
                continue
            options = db.require_column(boat, column, (74,))
            if part == "sail_pattern":
                xp = (0,) * len(options)
            elif part in ("trim", "flag", "brazier"):
                xp = (supplemental["cosmetic_construction_xp"][key][part],) * len(options)
            else:
                xp = supplemental["construction_xp"][key][part]
            if not options or len(options) != len(xp) or (part == "sails" and len(options) != len(trim_xp)):
                raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                                 f"column {column}: part options do not match {data_path}")

            built = []
            for tier, ((row_id,), award) in enumerate(zip(options, xp, strict=True)):
                row = db.require_reference(rows[table], boat, column, row_id, table)
                loc, placement = _part_model(db, row, part)
                stats = _read_part_stats(db, rows[FACILITY_STATS_TABLE], row, part)
                rig = {}
                if part == "sails":
                    name = db.require_scalar(row, 0, 36)
                    cloth = name.rsplit(" and ", 1)[-1].removesuffix(" sails").casefold()
                    if cloth not in cloth_locs:
                        raise ValueError(f"Cache {db.cache_dir}: table {table}, row {row_id}: "
                                         f"missing supplemental cloth loc for {name!r}")
                    rig = {"name": name, "cloth_loc_id": cloth_locs[cloth], "trim_xp": trim_xp[tier]}

                no_finish = ((part == "sail_pattern" and tier == 0)
                             or (part == "trim" and tier < len(upgrades["hull"])))
                sail_level = 1 if no_finish and db.get_column(row, sailing) is None else db.require_scalar(row, sailing, 0)
                con_level = (1 if no_finish and db.get_column(row, construction) is None
                             else db.require_scalar(row, construction, 0))
                cost = (() if no_finish and db.get_column(row, materials) is None
                        else db.require_column(row, materials, (13, 0)))
                value = 1 if part == "brazier" else None
                if part == "flag":
                    value = db.require_scalar(row, 13, 0)
                built.append(SailingPartDefinition(
                    row_id, sail_level, con_level, cost, 0 if no_finish else award,
                    loc_id=loc, placement=placement, value=value,
                    kept_materials=flag_materials if part == "flag" else frozenset(),
                    required_unlocks=schematics.required_unlocks(row_id),
                    **stats, **rig,
                ))
            upgrades[part] = tuple(built)
        catalog[type_id] = SailingBoatParts(MappingProxyType(upgrades))
    return MappingProxyType(catalog)


def _fit_sail_model(boat_type, mast, pattern, *, patterned):
    """Fit the rig from packed placements and the supplemental plain cloth ID."""
    from content.skills.sailing.sailing_defs import DeckLoc

    sail = boat_type.sail
    cloth_loc_id = pattern.loc_id if patterned else mast.cloth_loc_id
    rig = [DeckLoc(mast.loc_id, *mast.placement, sail.opflags_down),
           DeckLoc(cloth_loc_id, *pattern.placement, sail.opflags_down)]
    # Replace the existing pair in place, or prepend it on an unfitted deck.
    old_tiles = (sail.wood_tile, sail.linen_tile)
    deck = []
    inserted = False
    for loc in boat_type.deck_locs:
        if (loc.x, loc.z) in old_tiles and loc.level == 1 and loc.shape == 10:
            if not inserted:
                deck.extend(rig)
                inserted = True
        else:
            deck.append(loc)
    if not inserted:
        deck = rig + deck
    fitted_sail = replace(sail, wood_tile=mast.placement[:2], linen_tile=pattern.placement[:2],
                          linen_loc_id=cloth_loc_id)
    if fitted_sail == sail and deck == boat_type.deck_locs:
        return boat_type
    return replace(boat_type, sail=fitted_sail, deck_locs=deck)


_COSMETIC_VARBITS = {
    "trim": refs.varbits.sailing_sidepanel_facility_trim,
    "flag": refs.varbits.sailing_sidepanel_facility_flag,
    "brazier": refs.varbits.sailing_sidepanel_facility_brazier,
}
_ICY_SEAS_RESISTANCE = refs.varbits.sailing_sidepanel_boat_icyseas_resistant


def sync_cosmetic_sidepanel(varps, fitted):
    for part, varbit in _COSMETIC_VARBITS.items():
        varps.set_varbit(varbit, fitted.tier(part))
    brazier = fitted.part("brazier")
    varps.set_varbit(_ICY_SEAS_RESISTANCE, brazier.icy_seas_resistance if brazier else 0)


def clear_cosmetic_sidepanel(varps):
    for varbit in (*_COSMETIC_VARBITS.values(), _ICY_SEAS_RESISTANCE):
        varps.set_varbit(varbit, 0)
