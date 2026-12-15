"""Validated charting metadata from the configured packed DB.

The TSPS reference (62775a1694d0, Common.Charting.js) separates core
metadata and sea membership from supplemental interaction data. The
packed cache does not contain camera paths, tool recovery rules or XP.
This reader preserves that boundary, including missing values.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table

CORE_TABLE = 154
TYPED_TABLES = range(155, 161)
TOOL_TABLE = 161
HAZARD_TABLE = 200
SEA_TABLE = 201
DOCK_TABLE = 194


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
    hazard_rows_by_id: Mapping[int, int]
    tool_rows_by_id: Mapping[int, int]
    charts_by_sea: Mapping[int, tuple[int, ...]]
    charts_by_type: Mapping[int, tuple[int, ...]]


def _reference(source, row, column, target, *, optional=False):
    value = source.scalar(row, column, optional=optional)
    if value is not None and value not in target.rows:
        raise ValueError(f"Cache {source.cache_dir}: table {source.id}, row {row}, "
                         f"column {column}: missing table {target.id} row {value}")
    return value


def load_sailing_charting_tables(db: DbRepository) -> ChartingTables:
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
        )
        charts[uid] = chart
        by_sea.setdefault(chart.sea_row, []).append(uid)
        by_type.setdefault(table_id, []).append(uid)

    return ChartingTables(
        core, MappingProxyType(types), tools, seas, hazards,
        MappingProxyType(charts),
        MappingProxyType({chart.row_id: chart for chart in charts.values()}),
        MappingProxyType(sea_by_row), MappingProxyType(sea_by_id),
        MappingProxyType({uid: row.id for uid, row in hazards.integer_index(0).items()}),
        MappingProxyType({uid: row.id for uid, row in tools.integer_index(3).items()}),
        MappingProxyType({key: tuple(ids) for key, ids in by_sea.items()}),
        MappingProxyType({key: tuple(ids) for key, ids in by_type.items()}),
    )
