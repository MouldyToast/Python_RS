"""Mast and sail options from DB tables 166, 179 and 164.

Field selection and acceleration follow TSPS BoatParts.Sailing.js at 62775a1694d0.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

from api.cache.db_repository import DbRepository
from api.sailing.build_requirements import sailing_requirements
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition
from api.sailing.facility_definitions import FACILITY_STATS_TABLE
from api.sailing.boat_part_definitions import fitted_part, part_placement

SAIL_TABLE = 179
BOAT_SAIL_OPTIONS = 26
SAIL_MATERIALS = 11
SAIL_LOCS = 12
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
    materials: tuple[tuple[int, int], ...]
    mast_loc_id: int
    cloth_loc_id: int
    construction_xp: int
    placement: tuple[int, int, int, int, int]
    required_unlocks: tuple[int, ...] = ()

    @property
    def build_requirements(self):
        return sailing_requirements(self.sailing_requirement, self.construction_requirement,
                                    self.materials, self.required_unlocks)


def load_sailing_mast_definitions(
    db: DbRepository, boats: Mapping[int, SailingBoatDefinition],
) -> Mapping[int, tuple[SailingMastDefinition, ...]]:
    data_path = Path(__file__).resolve().parents[2] / "data" / "sailing_parts_data.json"
    with data_path.open(encoding="utf-8") as file:
        supplemental = json.load(file)
    trim_xp = supplemental["trim_xp"]

    boat_rows = {row.id: row for row in db.get_rows(BOAT_TABLE)}
    sail_rows = {row.id: row for row in db.get_rows(SAIL_TABLE)}
    stat_rows = {row.id: row for row in db.get_rows(FACILITY_STATS_TABLE)}
    by_type = {}
    for boat_key, type_id in BOAT_TYPE_IDS.items():
        construction_xp = supplemental["construction_xp"][boat_key]
        cloth_locs = supplemental["sail_cloth_locs"][boat_key]
        boat = boat_rows[boats[type_id].row_id]
        options = db.require_column(boat, BOAT_SAIL_OPTIONS, (74,))
        if not options or len(options) != len(trim_xp) or len(options) != len(construction_xp):
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {boat.id}, "
                             f"column {BOAT_SAIL_OPTIONS}: sail options do not match {data_path}")
        masts = []
        for (row_id,), xp, build_xp in zip(options, trim_xp, construction_xp, strict=True):
            sail = db.require_reference(sail_rows, boat, BOAT_SAIL_OPTIONS, row_id, SAIL_TABLE)
            stat_id = db.require_scalar(sail, SAIL_STATS, 74)
            stats = db.require_reference(stat_rows, sail, SAIL_STATS, stat_id, FACILITY_STATS_TABLE)
            name = db.require_scalar(sail, 0, 36)
            cloth = name.rsplit(" and ", 1)[-1].removesuffix(" sails").casefold()
            locs = db.require_column(sail, SAIL_LOCS, (30, 22, 0, 8, 74))
            if not locs or cloth not in cloth_locs:
                raise ValueError(f"Cache {db.cache_dir}: table {SAIL_TABLE}, row {row_id}, "
                                 f"column {SAIL_LOCS}: missing mast loc or cloth loc for {name!r}")
            loc, coord, rotation, shape, _ = locs[0]
            masts.append(SailingMastDefinition(
                row_id=row_id,
                name=name,
                sailing_requirement=db.require_scalar(sail, 6, 0),
                construction_requirement=db.require_scalar(sail, 7, 0),
                storm_resistance=db.require_scalar(stats, STAT_STORM_RESISTANCE, 0),
                acceleration=BASE_ACCELERATION + db.require_scalar(stats, STAT_EXTRA_ACCELERATION, 0),
                boost_ticks=db.require_scalar(stats, STAT_BOOST_DURATION, 0),
                trim_xp=xp,
                materials=db.require_column(sail, SAIL_MATERIALS, (13, 0)),
                mast_loc_id=loc,
                cloth_loc_id=cloth_locs[cloth],
                construction_xp=build_xp,
                placement=part_placement(coord, rotation, shape),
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


def fit_sail_model(boat_type, mast: SailingMastDefinition, pattern, *, patterned=False):
    """Fit the rig from packed placements; cloth material IDs remain supplemental."""
    from content.skills.sailing.sailing_defs import DeckLoc

    sail = boat_type.sail
    cloth_loc_id = pattern.loc_id if patterned else mast.cloth_loc_id
    rig = [DeckLoc(mast.mast_loc_id, *mast.placement, sail.opflags_down),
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


def fit_configured_sails(boat_type, mast, parts, varps, slot, *, pattern_tier=None):
    replacement = None if pattern_tier is None else ("sail_pattern", pattern_tier)
    tier, pattern = fitted_part(parts, varps, slot, "sail_pattern", replacement)
    return fit_sail_model(boat_type, mast, pattern, patterned=bool(tier))
