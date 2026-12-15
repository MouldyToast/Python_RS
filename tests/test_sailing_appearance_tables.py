"""Schema and typed-field checks for the cache-reader handover's appearance tables."""

import os
from pathlib import Path
import unittest
from types import MappingProxyType

from api.cache.cache_store import CacheStore
from api.cache.db_repository import DbColumn, DbRepository, DbRow, read_db_table
from api.sailing.appearance_tables import (
    load_sailing_appearance_tables, SIDEPANEL_TABLE, NAME_WORD_ROWS,
)
from api.sailing.facility_definitions import FACILITY_TABLE


def fixture_db(tables, rows):
    db = DbRepository.__new__(DbRepository)
    db.cache_dir = "fixture"
    db.tables = tables
    db._rows_by_table = rows
    return db


class DbTableViewTests(unittest.TestCase):
    def test_field_provenance_distinguishes_empty_default_and_missing(self):
        schema = {
            0: DbColumn((0,), ((7,),)), 1: DbColumn((0,), ((8,),)),
            2: DbColumn((36,)), 3: DbColumn((0, 0)),
        }
        row = DbRow(10, 1, {0: DbColumn((0,)), 3: DbColumn((0, 0), ((3, 4), (1, 2)))})
        view = read_db_table(fixture_db({1: schema}, {1: (row,)}), 1)
        self.assertEqual((view.field(10, 0).source, view.field(10, 0).values), ("row", ()))
        self.assertEqual((view.field(10, 1).source, view.field(10, 1).scalar()), ("default", 8))
        self.assertEqual((view.field(10, 2).source, view.field(10, 2).values), ("absent", ()))
        self.assertEqual(view.field(10, 3).values, ((3, 4), (1, 2)))
        with self.assertRaisesRegex(ValueError, "expected a single scalar"):
            view.field(10, 3).scalar()
        with self.assertRaisesRegex(ValueError, "not present in packed schema"):
            view.field(10, 9)
        with self.assertRaises(TypeError):
            view.rows[11] = row

    def test_schema_only_table_is_not_a_missing_table(self):
        db = fixture_db({1: {0: DbColumn((36,))}}, {})
        view = read_db_table(db, 1, {0: (36,)})
        self.assertEqual(len(view.rows), 0)
        self.assertEqual(view.schema[0].types, (36,))
        with self.assertRaisesRegex(ValueError, "missing table 2"):
            read_db_table(db, 2)

    def test_row_type_and_contract_mismatches_fail_with_context(self):
        row = DbRow(10, 1, {0: DbColumn((36,), (("fixture",),))})
        db = fixture_db({1: {0: DbColumn((0,))}}, {1: (row,)})
        with self.assertRaisesRegex(ValueError, "table 1, row 10, column 0"):
            read_db_table(db, 1)
        with self.assertRaisesRegex(ValueError, "table 1, column 0: expected"):
            read_db_table(db, 1, {0: (36,)})


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedAppearanceTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.db = DbRepository(cache)

    def test_appearance_tables_preserve_schema_row_counts_and_defaults(self):
        data = load_sailing_appearance_tables(self.db)
        self.assertEqual((len(data.name_options.rows), len(data.loc_angles.rows),
                          len(data.customisation_tabs.rows), len(data.ornaments.rows)),
                         (3, 23, 16, 0))
        options = [data.name_options.field(row, 1) for row in data.name_options.rows]
        self.assertEqual(sorted(len(field.values) for field in options), [0, 77, 137])
        self.assertEqual(data.name_word_limits, (0, 137, 77))
        self.assertEqual(tuple(bool(data.name_options.scalar(row, 0)) for row in NAME_WORD_ROWS),
                         (False, False, True))  # Zero selects a packed default, potentially non-empty.
        from content.skills.sailing.sailing_defs import BOAT_TYPES
        for boat in BOAT_TYPES.values():
            self.assertTrue(all(0 <= word <= limit
                                for word, limit in zip(boat.initial_name, data.name_word_limits, strict=True)))
        self.assertEqual(sum(field.source == "absent" for field in options), 1)
        self.assertTrue(all(data.loc_angles.field(row, 1).source == "absent"
                            for row in data.loc_angles.rows))
        self.assertTrue(all(len(values) == 7 for row in data.loc_angles.rows
                            for values in data.loc_angles.field(row, 0).values))
        self.assertEqual(sum(data.customisation_tabs.field(row, 5).source == "default"
                             for row in data.customisation_tabs.rows), 8)
        self.assertIn(3, data.ornaments.schema)

    def test_facility_and_widget_references_are_resolved_without_losing_order(self):
        data = load_sailing_appearance_tables(self.db)
        facilities = read_db_table(self.db, FACILITY_TABLE, {8: (74,), 21: (74,)})
        angles = [facilities.scalar(row, 8) for row in facilities.rows]
        panels = [panel for row in facilities.rows for panel, in facilities.field(row, 21).values]
        self.assertEqual((len(angles), len(panels)), (99, 62))
        self.assertLessEqual(set(angles), data.loc_angles.rows.keys())
        self.assertLessEqual(set(panels), data.sidepanels.rows.keys())
        self.assertEqual(len(data.sidepanels.rows), 12)
        widgets = [widget for row in data.sidepanels.rows for widget, in data.sidepanels.field(row, 0).values]
        self.assertEqual(len(widgets), 28)
        self.assertLessEqual(set(widgets), {row_id for view in data.widgets.values() for row_id in view.rows})
        self.assertEqual(len(data.widgets[169].rows), 0)

    def test_packed_hotspots_preserve_retired_layout_and_option_order(self):
        from hashlib import sha256
        import json
        from api.sailing.boat_definitions import BOAT_TYPE_IDS, load_sailing_boat_definitions
        from api.sailing.facility_definitions import load_sailing_facility_definitions

        boats = load_sailing_boat_definitions(self.db)
        facilities = load_sailing_facility_definitions(self.db, boats)
        records = {}
        self.assertEqual(sum(map(len, facilities.hotspots_by_type.values())), 21)
        for key, type_id in BOAT_TYPE_IDS.items():
            hotspots = facilities.hotspots_for(key)
            records[key] = [(h.index, h.loc_id, h.x, h.z, h.level, h.rotation, h.facing)
                            for h in hotspots]
            row = next(row for row in self.db.get_rows(166) if row.id == boats[type_id].row_id)
            packed = self.db.require_column(row, 32, (22, 0, 0, 74))
            self.assertEqual(len(packed), len(hotspots))
            for index, (coord, facing, side, row_id) in enumerate(packed):
                with self.subTest(boat=key, index=index):
                    hotspot = facilities.get_hotspot(key, index)
                    self.assertEqual((hotspot.index, hotspot.x, hotspot.z, hotspot.level,
                                      hotspot.facing, hotspot.side, hotspot.row_id),
                                     (index, (coord >> 14) & 0x3fff, coord & 0x3fff,
                                      coord >> 28, facing, side, row_id))
                    option_row = next(row for row in self.db.get_rows(175) if row.id == row_id)
                    self.assertEqual(hotspot.options, tuple(
                        value for value, in self.db.require_column(option_row, 2, (74,))))
            self.assertIsNone(facilities.get_hotspot(key, -1))
            self.assertIsNone(facilities.get_hotspot(key, len(hotspots)))
        # Fingerprint of the seven fields in the deleted Python_RS definitions.
        self.assertEqual(sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                         "6c9ac70000d870754f53e33f73dcb68379f17f85da59267fe3496ccecde8fcc8")

    def test_bad_facility_and_widget_references_are_rejected(self):
        for table, col in ((FACILITY_TABLE, 8), (SIDEPANEL_TABLE, 0)):
            with self.subTest(table=table):
                row = self.db.get_rows(table)[0]
                replacement = DbRow(row.id, row.table_id, MappingProxyType({
                    **row.columns, col: DbColumn((74,), ((999999999,),)),
                }))
                groups = dict(self.db._rows_by_table)
                groups[table] = (replacement, *self.db.get_rows(table)[1:])
                db = fixture_db(self.db.tables, groups)
                with self.assertRaisesRegex(ValueError, f"table {table}, row {row.id}, column {col}: unresolved"):
                    load_sailing_appearance_tables(db)


if __name__ == "__main__":
    unittest.main()
