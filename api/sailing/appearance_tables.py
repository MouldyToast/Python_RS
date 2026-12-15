"""Read-only packed appearance table descriptors.

The schema contracts come from revision-243 cache groups 38/39 and
the column names in dump.dbtable. Keep display fields opaque to the
server; this reader does not construct interface or gameplay content.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table

NAME_OPTIONS_TABLE = 187
# Explicit word-list order confirmed by sailing_boat_name_core, not row sorting.
NAME_WORD_ROWS = (8545, 8546, 8547)
LOC_ANGLES_TABLE = 188
CUSTOMISATION_TAB_TABLE = 189
ORNAMENT_TABLE = 183
FACILITY_TABLE = 176
SIDEPANEL_TABLE = 167
WIDGET_TABLES = (168, 169, 170, 171, 172, 229)


@dataclass(frozen=True)
class AppearanceTables:
    name_options: DbTableView
    name_word_limits: tuple[int, int, int]
    loc_angles: DbTableView
    customisation_tabs: DbTableView
    ornaments: DbTableView
    sidepanels: DbTableView
    widgets: Mapping[int, DbTableView]
    facility_angles: Mapping[int, int]
    facility_sidepanels: Mapping[int, int]
    sidepanel_widgets: Mapping[int, tuple[int, ...]]


def _references(source: DbTableView, row_id: int, column: int,
                targets: Mapping[int, object]) -> tuple[int, ...]:
    field = source.field(row_id, column)
    ids = tuple(value for value, in field.values)
    for target in ids:
        if target not in targets:
            raise ValueError(f"Cache {source.cache_dir}: table {source.id}, row {row_id}, "
                             f"column {column}: unresolved reference {target}")
    return ids


def load_sailing_appearance_tables(db: DbRepository) -> AppearanceTables:
    names = read_db_table(db, NAME_OPTIONS_TABLE, {0: (36,), 1: (36,)})
    # Zero selects the packed default, including an empty default. An
    # absent option list is legitimate and permits no positive indices.
    for row_id in NAME_WORD_ROWS:
        names.scalar(row_id, 0)
    name_word_limits = tuple(len(names.field(row_id, 1).values) for row_id in NAME_WORD_ROWS)
    angles = read_db_table(db, LOC_ANGLES_TABLE, {0: (0,) * 7, 1: (0,) * 7})
    tabs = read_db_table(db, CUSTOMISATION_TAB_TABLE, {
        0: (0,), 1: (0,), 2: (36,), 3: (23,), 4: (0,), 5: (0,), 6: (36,), 7: (0,),
    })
    ornaments = read_db_table(db, ORNAMENT_TABLE, {3: (74,)})
    panels = read_db_table(db, SIDEPANEL_TABLE, {0: (74,), 3: (74,)})
    widgets = {table: read_db_table(db, table) for table in WIDGET_TABLES}
    widget_rows = {row_id: row for view in widgets.values() for row_id, row in view.rows.items()}
    facilities = read_db_table(db, FACILITY_TABLE, {8: (74,), 21: (74,)})

    facility_angles = {}
    facility_sidepanels = {}
    for row_id in facilities.rows:
        angle_ids = _references(facilities, row_id, 8, angles.rows)
        panel_ids = _references(facilities, row_id, 21, panels.rows)
        if len(angle_ids) != 1 or len(panel_ids) > 1:
            raise ValueError(f"Cache {db.cache_dir}: table {FACILITY_TABLE}, row {row_id}: "
                             "expected one angle reference and at most one sidepanel reference")
        facility_angles[row_id] = angle_ids[0]
        if panel_ids:
            facility_sidepanels[row_id] = panel_ids[0]

    sidepanel_widgets = {}
    for row_id in panels.rows:
        sidepanel_widgets[row_id] = _references(panels, row_id, 0, widget_rows)
        _references(panels, row_id, 3, panels.rows)

    # Empty is legitimate. If a later cache supplies ornament rows, check
    # their declared angle references instead of inventing missing data.
    for row_id in ornaments.rows:
        _references(ornaments, row_id, 3, angles.rows)

    return AppearanceTables(names, name_word_limits, angles, tabs, ornaments, panels,
                            MappingProxyType(widgets), MappingProxyType(facility_angles),
                            MappingProxyType(facility_sidepanels), MappingProxyType(sidepanel_widgets))
