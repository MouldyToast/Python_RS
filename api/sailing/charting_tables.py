"""Validated charting metadata from the configured packed DB.

The TSPS reference (62775a1694d0, Common.Charting.js) separates core
metadata and sea membership from supplemental interaction data. The
packed cache does not contain camera paths, tool recovery rules or XP.
This reader preserves that boundary, including missing values.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum
import json
from pathlib import Path
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table

CORE_TABLE = 154
TYPED_TABLES = range(155, 161)
TOOL_TABLE = 161
HAZARD_TABLE = 200
SEA_TABLE = 201
DOCK_TABLE = 194
VP_SPOT_COMPLETE = 5016
SPOT_WORDS = 12


class ChartType(IntEnum):
    GENERIC = 155
    SPYGLASS = 156
    CURRENT_DUCK = 157
    DRINK_CRATE = 158
    WEATHER_TROLL = 159
    MERMAID_GUIDE = 160


class ChartToolSlot(IntEnum):
    LOG = 0
    SPYGLASS = 1
    CURRENT_DUCK = 2
    CROWBAR = 3
    DIVING_GEAR = 4


@dataclass(frozen=True)
class ChartTool:
    row_id: int
    slot: int
    name: str
    items: tuple[int, ...]


@dataclass(frozen=True)
class ChartInteraction:
    """Supplemental interaction fields not shipped in the typed DB rows."""

    loc_id: int | None
    npc_id: int | None
    location: tuple[int, int]
    destination: tuple[int, int] | None
    required_level: int
    marker: bool = False


@dataclass(frozen=True)
class SpyglassShot:
    tick: int
    kind: str
    x: int
    z: int
    height: int
    rate: int
    rate2: int


@dataclass(frozen=True)
class SpyglassView:
    """Captured camera packets relative to the first shot, not packed fields."""
    shots: tuple[SpyglassShot, ...]
    fade_out: int


def load_spyglass_views(path=None) -> Mapping[int, SpyglassView]:
    """Load only camera events; chart identity comes from table 156/154."""
    if path is None:
        path = Path(__file__).resolve().parents[2] / "data" / "sailing_spyglass_views.json"
    with Path(path).open(encoding="utf-8") as file:
        rows = json.load(file)["views"]
    views = {}
    for key, row in rows.items():
        uid = int(key)
        fade = row["fadeOut"]
        if uid in views or type(fade) is not int or fade <= 2:
            raise ValueError(f"Invalid spyglass view {key}")
        shots = []
        for values in row["shots"]:
            if len(values) != 7:
                raise ValueError(f"Invalid spyglass shot for {uid}")
            tick, kind, x, z, height, rate, rate2 = values
            if (kind not in ("moveto", "lookat")
                    or any(type(n) is not int for n in (tick, x, z, height, rate, rate2))
                    or not 0 <= tick < fade
                    or not all(0 <= n <= 65535 for n in (x, z, height))
                    or not all(0 <= n <= 255 for n in (rate, rate2))
                    or shots and tick < shots[-1].tick):
                raise ValueError(f"Invalid spyglass shot for {uid}")
            shots.append(SpyglassShot(*values))
        if not shots or shots[0].tick != 0:
            raise ValueError(f"Missing initial spyglass shot for {uid}")
        views[uid] = SpyglassView(tuple(shots), fade)
    return MappingProxyType(views)


@dataclass(frozen=True)
class ChartDescriptor:
    row_id: int
    unique_id: int
    hint: str
    sea_row: int
    secondary_sea_row: int | None
    repeat_xp: bool
    type_table: int
    type_row: int
    hazard_row: int | None
    required_dock_row: int | None
    interaction: ChartInteraction | None
    view: SpyglassView | None = None

    @property
    def completion_flag(self) -> tuple[int, int]:
        """Client CS2 9004: unique ID selects a bit in the saved varp words."""
        return VP_SPOT_COMPLETE + (self.unique_id >> 5), 1 << (self.unique_id & 31)

    def is_charted(self, varps) -> bool:
        word, mask = self.completion_flag
        return bool(varps.get_varp(word) & mask)

    def mark_charted(self, varps):
        word, mask = self.completion_flag
        varps.set_varp(word, varps.get_varp(word) | mask)


@dataclass(frozen=True)
class SeaDescriptor:
    row_id: int
    unique_id: int
    ocean_id: int | None
    name: str
    kind: int
    ocean_row: int | None
    required_level: int
    xp_level: int
    centre_coord: int | None


@dataclass(frozen=True)
class ChartingTables:
    core: DbTableView
    types: Mapping[int, DbTableView]
    tools: DbTableView
    seas: DbTableView
    hazards: DbTableView
    by_id: Mapping[int, ChartDescriptor]
    by_row: Mapping[int, ChartDescriptor]
    seas_by_row: Mapping[int, SeaDescriptor]
    seas_by_id: Mapping[int, SeaDescriptor]
    tools_by_slot: Mapping[int, ChartTool]
    charts_by_sea: Mapping[int, tuple[int, ...]]
    charts_by_type: Mapping[int, tuple[int, ...]]
    charts_by_loc: Mapping[int, tuple[int, ...]]
    charts_by_npc: Mapping[int, tuple[int, ...]]


def _reference(source, row, column, target, *, optional=False):
    value = source.scalar(row, column, optional=optional)
    if value is not None and value not in target.rows:
        raise ValueError(f"Cache {source.cache_dir}: table {source.id}, row {row}, "
                         f"column {column}: missing table {target.id} row {value}")
    return value


def load_sailing_charting_tables(
    db: DbRepository, *, interactions: Mapping[int, ChartInteraction] | None = None,
    spyglass_views: Mapping[int, SpyglassView] | None = None,
) -> ChartingTables:
    """Decode the packed catalog; bind authored interactions for a live server.

    Metadata-only callers can omit interactions. Runtime registration requires
    an exact match between packed IDs and supplemental interactions, and
    between packed spyglass IDs and captured view IDs.
    """
    core = read_db_table(db, CORE_TABLE, {
        0: (0,), 1: (36,), 2: (74,), 3: (74,), 4: (1,),
        5: (118,), 6: (74,), 7: (74,),
    })
    types = {t: read_db_table(db, t, {0: (74,)}) for t in TYPED_TABLES}
    tools = read_db_table(db, TOOL_TABLE, {0: (36,), 2: (13,), 3: (0,)})
    seas = read_db_table(db, SEA_TABLE, {
        0: (0,), 1: (0,), 2: (36,), 3: (0,), 4: (74,),
        5: (0,), 6: (0,), 7: (22,),
    })
    hazards = read_db_table(db, HAZARD_TABLE, {0: (0,), 1: (36,)})
    hazards.integer_index(0)
    docks = read_db_table(db, DOCK_TABLE)

    sea_by_id = {}
    for uid, row in seas.integer_index(0).items():
        rid = row.id
        sea_by_id[uid] = SeaDescriptor(
            rid, uid, seas.scalar(rid, 1, optional=True), seas.scalar(rid, 2),
            seas.scalar(rid, 3), _reference(seas, rid, 4, seas, optional=True),
            seas.scalar(rid, 5), seas.scalar(rid, 6),
            seas.scalar(rid, 7, optional=True),
        )
    sea_by_row = {sea.row_id: sea for sea in sea_by_id.values()}
    # Validate the hierarchy independently of the chart memberships.
    for sea in sea_by_row.values():
        parent = sea_by_row.get(sea.ocean_row)
        if not ((sea.kind in (1, 3) and parent is None)
                or (sea.kind == 0 and parent is not None and parent.kind == 1)
                or (sea.kind == 2 and parent is not None and parent.kind == 3)):
            raise ValueError(f"Cache {db.cache_dir}: table {SEA_TABLE}, row {sea.row_id}: "
                             "invalid sea hierarchy")

    typed_rows = {}
    for table_id, table in types.items():
        for rid in table.rows:
            core_row = _reference(table, rid, 0, core)
            if core_row in typed_rows:
                raise ValueError(f"Cache {db.cache_dir}: table {table_id}, row {rid}: "
                                 f"duplicate typed link to core row {core_row}")
            typed_rows[core_row] = (table_id, rid)

    charts = {}
    by_sea = {}
    by_type = {}
    for uid, row in core.integer_index(0).items():
        rid = row.id
        if not 0 <= uid < SPOT_WORDS * 32:
            raise ValueError(f"Cache {db.cache_dir}: table {CORE_TABLE}, row {rid}: "
                             f"chart ID {uid} outside completion words")
        table_id = core.scalar(rid, 5)
        linked = typed_rows.get(rid)
        if linked is None or linked[0] != table_id:
            raise ValueError(f"Cache {db.cache_dir}: table {CORE_TABLE}, row {rid}: "
                             "missing or mismatched typed row")
        repeat = core.scalar(rid, 4)
        if repeat not in (0, 1):
            raise ValueError(f"Cache {db.cache_dir}: table {CORE_TABLE}, row {rid}: "
                             "invalid repeat flag")
        chart = ChartDescriptor(
            rid, uid, core.scalar(rid, 1), _reference(core, rid, 2, seas),
            _reference(core, rid, 3, seas, optional=True), bool(repeat),
            table_id, linked[1], _reference(core, rid, 6, hazards, optional=True),
            _reference(core, rid, 7, docks, optional=True),
            interactions.get(uid) if interactions is not None else None,
            spyglass_views.get(uid) if spyglass_views is not None else None,
        )
        charts[uid] = chart
        by_sea.setdefault(chart.sea_row, []).append(uid)
        by_type.setdefault(table_id, []).append(uid)

    if spyglass_views is not None and set(spyglass_views) != set(by_type.get(ChartType.SPYGLASS, ())):
        raise ValueError("Packed spyglass IDs do not match the supplemental camera views")

    by_loc = {}
    by_npc = {}
    if interactions is not None:
        if set(interactions) != set(charts):
            raise ValueError("Packed chart IDs do not match the supplemental interaction catalog")
        # Preserve the original ascending-ID tie break for equidistant tasks.
        for uid in sorted(charts):
            interaction = charts[uid].interaction
            if interaction is None or (interaction.loc_id is None) == (interaction.npc_id is None):
                raise ValueError(f"Chart {uid}: expected exactly one interaction target")
            if interaction.marker:
                marker_id = {ChartType.SPYGLASS: 59281, ChartType.CURRENT_DUCK: 59282}.get(charts[uid].type_table)
                if marker_id is None or interaction.loc_id != marker_id:
                    raise ValueError(f"Chart {uid}: marker does not match its packed chart type")
            if interaction.loc_id is not None:
                by_loc.setdefault(interaction.loc_id, []).append(uid)
            else:
                by_npc.setdefault(interaction.npc_id, []).append(uid)

    tool_descriptors = {}
    for slot, row in tools.integer_index(3).items():
        items = tuple(item for item, in tools.field(row.id, 2).values)
        if not items or len(set(items)) != len(items) or any(item <= 0 for item in items):
            raise ValueError(f"Cache {db.cache_dir}: invalid charting tool items for slot {slot}")
        tool_descriptors[slot] = ChartTool(row.id, slot, tools.scalar(row.id, 0), items)

    return ChartingTables(
        core, MappingProxyType(types), tools, seas, hazards,
        MappingProxyType(charts),
        MappingProxyType({chart.row_id: chart for chart in charts.values()}),
        MappingProxyType(sea_by_row), MappingProxyType(sea_by_id),
        MappingProxyType(tool_descriptors),
        MappingProxyType({key: tuple(ids) for key, ids in by_sea.items()}),
        MappingProxyType({key: tuple(ids) for key, ids in by_type.items()}),
        MappingProxyType({key: tuple(ids) for key, ids in by_loc.items()}),
        MappingProxyType({key: tuple(ids) for key, ids in by_npc.items()}),
    )
