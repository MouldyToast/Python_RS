"""Read-only crew and task-table reader tests against synthetic and packed data."""

from collections import Counter
from pathlib import Path
import os
import hashlib
import json
import unittest

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.db_repository import DbColumn, DbRepository, DbRow, read_db_table
from api.sailing.crew_tables import load_sailing_crew_tables
from api.sailing.port_task_tables import load_sailing_port_task_tables
from content.skills.sailing.sailing_task_defs import TASK_REWARDS


def fixture_db(tables, rows):
    repo = DbRepository.__new__(DbRepository)
    repo.cache_dir = "fixture"
    repo.tables = tables
    repo._rows_by_table = rows
    return repo


def build_row(row_id, table, schema, values):
    return DbRow(row_id, table, {col: DbColumn(schema[col].types, tuples)
                                for col, tuples in values.items()})


class TypedIndexTests(unittest.TestCase):
    def test_integer_index_rejects_duplicate_identity_and_missing_scalar(self):
        schema = {0: DbColumn((0,))}
        one = build_row(10, 1, schema, {0: ((7,),)})
        two = build_row(11, 1, schema, {0: ((7,),)})
        view = read_db_table(fixture_db({1: schema}, {1: (one, two)}), 1)
        with self.assertRaisesRegex(ValueError, "table 1, row 11, column 0: duplicate identity"):
            view.integer_index(0)
        view = read_db_table(fixture_db({1: schema}, {1: (DbRow(12, 1, {}),)}), 1)
        self.assertIsNone(view.scalar(12, 0, optional=True))
        with self.assertRaisesRegex(ValueError, "table 1, row 12, column 0: expected a single scalar"):
            view.integer_index(0)

    def test_missing_port_reference_is_rejected(self):
        schema = {i: DbColumn(types) for i, types in
                  {0:(0,), 1:(36,), 2:(0,), 3:(0,), 4:(74,), 5:(74,), 6:(74,), 17:(13,0),
                   19:(32,), 20:(32,), 21:(13,), 22:(0,), 23:(0,)}.items()}
        layouts = {i: DbColumn(types) for i, types in {0:(0,), 1:(0,0), 2:(0,), 3:(0,)}.items()}
        row = build_row(15, 197, schema, {0:((7,),), 1:(("Fixture",),), 2:((0,),), 3:((1,),), 6:((99,),)})
        db = fixture_db({197:schema, 198:layouts, 194:{}}, {197:(row,)})
        with self.assertRaisesRegex(ValueError, "table 197, row 15, column 6: missing table 194 row 99"):
            load_sailing_port_task_tables(db)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedProgressTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.db = DbRepository(cache)
        cls.config_index = ArchiveIndex.parse(cache, 2)

    def test_crew_identities_and_stat_fields(self):
        crew = load_sailing_crew_tables(self.db)
        self.assertEqual((len(crew.by_id), len(crew.by_row)), (10, 10))
        self.assertEqual(set(crew.table.schema), {0, 2, 3, 4, 22, 23, 24})
        self.assertEqual(sum(len(value.cargo_npcs) for value in crew.by_id.values()), 30)
        for unique_id, descriptor in crew.by_id.items():
            self.assertIs(crew.by_row[descriptor.row_id], descriptor)
            self.assertEqual(crew.table.scalar(descriptor.row_id, 0), unique_id)
            self.assertEqual(descriptor.stats, tuple(crew.table.scalar(descriptor.row_id, i)
                                                     for i in (22, 23, 24)))
        # Recruitment requirements are not shipped in the packed schema.
        self.assertTrue({5, 6, 7}.isdisjoint(crew.table.schema))

    def test_tasks_compare_saved_ids_routes_and_existing_courier_fields(self):
        data = load_sailing_port_task_tables(self.db)
        self.assertEqual(len(data.by_id), 606)
        self.assertEqual(Counter(obj.task_type for obj in data.by_id.values()), {0:443, 1:163})
        self.assertEqual(len(data.rows_by_starting_port), 23)
        self.assertEqual(sum(map(len, data.rows_by_starting_port.values())), 602)
        for task_id, packed in data.by_id.items():
            self.assertIs(data.by_row[packed.row_id], packed)
            self.assertEqual(task_id, packed.task_id)
        # Fingerprints of the old registry's verified packed fields and
        # board order (before deleting it). Missing fields normalize to
        # None/empty tuple, never the old fabricated zero or bounty cargo.
        records = [(uid, t.row_id, t.task_type, t.level_required, t.cargo_port,
                    t.ending_port, t.cargo if t.task_type == 0 else (), t.name)
                   for uid, t in sorted(data.by_id.items())]
        boards = sorted(data.rows_by_starting_port.items())
        digest = lambda values: hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest(records), "101a997789e23ca9719345c5c6ba4348bfa2d058c54718064b9019df34608bcb")
        self.assertEqual(digest(boards), "97c80c9e471cee4752b73a59c4ed7dca20a83b08c6ae92ff66442dba58a0826f")
        self.assertEqual(len(data.cargo_item_ids), 441)
        self.assertEqual(len(TASK_REWARDS), 271)
        self.assertTrue(TASK_REWARDS.keys() <= data.by_row.keys())
        self.assertEqual(sum(obj.task_type == 0 and not obj.cargo for obj in data.by_id.values()), 2)
        self.assertEqual(sum(obj.starting_port is None for obj in data.by_id.values()), 4)
        self.assertEqual(sum(obj.cargo_port is None for obj in data.by_id.values()), 2)
        self.assertTrue({8, 9, 10}.isdisjoint(data.tasks.schema))

    def test_packed_npc_and_item_references_exist_in_config_indexes(self):
        crew = load_sailing_crew_tables(self.db)
        tasks = load_sailing_port_task_tables(self.db)
        npcs = set(self.config_index.group_file_ids[9])
        objects = set(self.config_index.group_file_ids[10])
        crew_refs = [npc for item in crew.by_id.values()
                     for npc in (item.boat_npc, *item.cargo_npcs)]
        bounty_refs = [npc for item in tasks.by_id.values()
                       for npc in (item.bounty.target_alive, item.bounty.target_dead)
                       if npc is not None]
        cargo_refs = [obj for item in tasks.by_id.values() for obj, _ in item.cargo]
        bounty_objects = [item.bounty.object_id for item in tasks.by_id.values()
                          if item.bounty.object_id is not None]
        self.assertEqual(tuple(map(len, (crew_refs, bounty_refs, cargo_refs, bounty_objects))),
                         (40, 326, 441, 163))
        self.assertTrue(set(crew_refs + bounty_refs) <= npcs)
        self.assertTrue(set(cargo_refs + bounty_objects) <= objects)

    def test_bounty_fields_and_layouts_remain_separate_from_courier_fields(self):
        data = load_sailing_port_task_tables(self.db)
        bounty = [item for item in data.by_id.values() if item.task_type == 1]
        self.assertEqual(len(bounty), 163)
        self.assertTrue(all(item.bounty.object_id is not None and item.bounty.amount is not None
                            and item.bounty.rarity is not None for item in bounty))
        self.assertTrue(all(item.cargo_item_id is None for item in bounty))
        self.assertEqual(data.cargo_item_ids,
                         frozenset(t.cargo_item_id for t in data.by_id.values()
                                   if t.task_type == 0 and t.cargo_item_id is not None))
        self.assertEqual(len(data.layouts_by_id), 2)
        self.assertEqual(sorted(len(layout.styles) for layout in data.layouts_by_id.values()), [5, 8])


if __name__ == "__main__":
    unittest.main()
