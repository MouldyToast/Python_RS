"""Packed metadata checks; no supplemental gameplay data is synthesized."""
import os
from collections import Counter
from pathlib import Path
import unittest

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.sailing.charting_tables import load_sailing_charting_tables
from content.skills.sailing.sailing_charting_defs import SEA_CHART_TASKS
from content.skills.sailing.sailing_charting_sea_defs import TASK_HINTS, TASK_SEA, SEA_DISPLAY
from tests.test_sailing_progress_tables import fixture_db, build_row


class ChartingValidationTests(unittest.TestCase):
    def fixture(self):
        cols = {
            154: {0:(0,), 1:(36,), 2:(74,), 3:(74,), 4:(1,), 5:(118,), 6:(74,), 7:(74,)},
            **{table:{0:(74,)} for table in range(155, 161)},
            161: {0:(36,), 2:(13,), 3:(0,)},
            200: {0:(0,), 1:(36,)},
            201: {0:(0,), 1:(0,), 2:(36,), 3:(0,), 4:(74,), 5:(0,), 6:(0,), 7:(22,)},
            194: {},
        }
        schemas = {table:{index:DbColumn(types) for index, types in fields.items()}
                   for table, fields in cols.items()}
        schemas[154][4] = DbColumn((1,), ((0,),))
        schemas[201][6] = DbColumn((0,), ((1,),))
        def row(id, table, values):
            return build_row(id, table, schemas[table],
                             {key:((value,),) for key, value in values.items()})
        rows = {
            154: (row(10, 154, {0:2, 1:"Example", 2:20, 5:155}),),
            155: (row(11, 155, {0:10}),),
            201: (row(20, 201, {0:0, 2:"Example region", 3:0, 4:21, 5:1}),
                  row(21, 201, {0:1, 1:0, 2:"Example parent", 3:1, 5:1})),
        }
        return fixture_db(schemas, rows)

    def test_defaults_and_omissions_remain_distinct(self):
        data = load_sailing_charting_tables(self.fixture())
        task = data.by_id[2]
        self.assertEqual((task.row_id, task.type_row), (10, 11))
        self.assertFalse(task.repeat_xp)
        self.assertIsNone(task.hazard_row)
        self.assertIsNone(task.secondary_sea_row)
        self.assertEqual(data.core.field(10, 4).source, "default")
        self.assertEqual(data.core.field(10, 6).source, "absent")

    def test_missing_and_duplicate_typed_links_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = ()
        with self.assertRaisesRegex(ValueError, "missing or mismatched typed row"):
            load_sailing_charting_tables(db)
        db = self.fixture()
        db._rows_by_table[156] = (DbRow(12, 156, {0:DbColumn((74,), ((10,),))}),)
        with self.assertRaisesRegex(ValueError, "duplicate typed link"):
            load_sailing_charting_tables(db)

    def test_wrong_table_reference_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = (DbRow(11, 155, {0:DbColumn((74,), ((20,),))}),)
        with self.assertRaisesRegex(ValueError, "missing table 154 row 20"):
            load_sailing_charting_tables(db)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedChartingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.data = load_sailing_charting_tables(DbRepository(cache))
        cls.config_index = ArchiveIndex.parse(cache, 2)
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.symbols = {}
        for name in ("dbrow", "varbit"):
            cls.symbols[name] = dict((int(k), v) for k, v, *_ in
                                    (line.split("\t") for line in
                                     (root / "symbols" / (name + ".sym")).read_text().splitlines()))
        cls.varbits = {}
        for line in (root / "config/dump.varbit").read_text().splitlines():
            if line.startswith("["):
                fields = cls.varbits.setdefault(line[1:-1], {})
            elif "=" in line:
                k, v = line.split("=", 1)
                fields[k] = v

    def test_packed_metadata_counts_and_links(self):
        data = self.data
        self.assertEqual(set(data.by_id), set(range(358)))
        self.assertEqual({t:len(ids) for t, ids in data.charts_by_type.items()},
                         {155:94, 156:57, 157:54, 158:65, 159:31, 160:57})
        self.assertEqual(Counter(s.kind for s in data.seas_by_id.values()), {0:70, 1:6, 2:4, 3:1})
        self.assertEqual(len(data.hazard_rows_by_id), 11)
        self.assertEqual(len(data.tool_rows_by_id), 5)
        self.assertEqual(sum(t.repeat_xp for t in data.by_id.values()), 54)
        self.assertEqual(sum(t.secondary_sea_row is not None for t in data.by_id.values()), 33)
        self.assertEqual(sum(t.hazard_row is not None for t in data.by_id.values()), 96)
        self.assertEqual(sum(t.required_dock_row is not None for t in data.by_id.values()), 6)
        self.assertEqual(set(data.hazards.schema), {0, 1})
        self.assertTrue(all(set(table.schema) == {0} for table in data.types.values()))
        self.assertNotIn(8, data.seas.schema)  # rapid-presence field is not shipped

    def test_existing_saved_bits_and_type_and_sea_membership(self):
        data = self.data
        type_keys = {155:"G", 156:"S", 157:"D", 158:"C", 159:"W", 160:"M"}
        for uid, chart in data.by_id.items():
            with self.subTest(uid=uid):
                old_task = SEA_CHART_TASKS[uid]
                bit = self.varbits[self.symbols["varbit"][old_task[0]]]
                self.assertEqual(bit["basevar"], f"sailing_charting_completion_{uid >> 5}")
                self.assertEqual((int(bit["startbit"]), int(bit["endbit"])), (uid & 31, uid & 31))
                self.assertEqual(old_task[1], type_keys[chart.type_table])
                key = self.symbols["dbrow"][chart.sea_row].removeprefix("sailing_sea_")
                self.assertEqual(TASK_SEA[uid], key)
        # Track stale metadata without changing authored interaction behavior.
        self.assertEqual(sum(TASK_HINTS.get(uid) != chart.hint for uid, chart in data.by_id.items()), 1)
        self.assertEqual(sum(SEA_DISPLAY.get(self.symbols["dbrow"][sea.row_id].removeprefix("sailing_sea_"))
                             != sea.name for sea in data.seas_by_id.values()), 21)

    def test_tool_item_refs(self):
        items = set(self.config_index.group_file_ids[10])
        for rid in self.data.tool_rows_by_id.values():
            refs = self.data.tools.field(rid, 2).values
            self.assertTrue(refs)
            self.assertTrue(all(item in items for item, in refs))
