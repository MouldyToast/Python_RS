"""Independent DBRowConfig and DbTableType controls from injected revision 243."""

import unittest
from weakref import ref

from api.cache.db_repository import DbColumn, DbRepository, DbRow, load_db_row, load_db_table, read_db_table


class PackedDbTests(unittest.TestCase):
    def test_injected_dispatch_in_rows_and_defaults(self):
        # jp.ax on one tuple per aaj.aj entry, plus the first out-of-range ID.
        longs = {49, 56, 71, 110, 115, 116, 213}
        for t in range(221):
            encoded = bytes([t]) if t < 128 else bytes([128, t])
            for load, header in ((load_db_row, b"\3\1\0"), (load_db_table, b"\1\1\x80")):
                data = header + b"\1" + encoded + b"\1"
                with self.subTest(type_id=t, load=load):
                    if t == 50 or 123 <= t <= 208 or t in {210, 211, 215, 216, 218, 219, 220}:
                        with self.assertRaisesRegex(ValueError, f"byte 4: unknown script variable type {t}$"):
                            load(7, data + bytes(8) + b"\xff\0")
                        continue
                    raw = b"\x80\0" if t == 36 else b"\xff" * (8 if t in longs else 4)
                    result = load(7, data + raw + b"\xff\0")
                    columns = result.columns if load is load_db_row else result
                    self.assertEqual(columns[0], DbColumn((t,), (("€" if t == 36 else -1,),)))

    def test_sparse_blocks_replace_values_but_keep_independent_defaults(self):
        row = load_db_row(9, bytes.fromhex(
            "04 01 03 01 00 01 00 01 00000007 ff 03 82 81 01 00 01 00000008 81 01 00 00 ff 00"))
        self.assertEqual(row.table_id, 1)
        self.assertEqual(row.columns, {129: DbColumn((0,))})
        schema = load_db_table(1, bytes.fromhex(
            "01 03 80 01 00 01 00000007 01 01 00 ff 01 03 00 01 00 02 01 24 ff 00"))
        self.assertEqual(schema, {0: DbColumn((0,), ((7,),)), 2: DbColumn((36,))})
        duplicate = load_db_table(1, bytes.fromhex(
            "01 01 80 01 00 01 00000007 80 01 00 01 00000008 00 01 00 ff 00"))
        self.assertEqual(duplicate[0].values, ((8,),))
        with self.assertRaises(TypeError):
            row.columns[0] = schema[0]
        with self.assertRaises(TypeError):
            schema[0] = row.columns[129]

    def test_context_at_bounds_defaults_and_file_end(self):
        for load, prefix in ((load_db_table, "01 01 81"), (load_db_row, "03 01 01")):
            with self.assertRaisesRegex(ValueError, "7 at byte 2: column 1 outside declared count 1"):
                load(7, bytes.fromhex(prefix + " 01 00 01 00000007 ff 00"))
            with self.assertRaisesRegex(ValueError, "7 at byte 1: trailing bytes"):
                load(7, b"\0\0")
            with self.assertRaisesRegex(ValueError, "7 at byte 3: unexpected end"):
                load(7, bytes.fromhex(prefix[:2] + " 00 ff"))
        with self.assertRaisesRegex(ValueError, "byte 10: incompatible default"):
            load_db_table(1, bytes.fromhex("01 01 80 01 00 01 00000007 00 01 24 ff 00"))
        with self.assertRaisesRegex(ValueError, "byte 13: column 1 outside default array"):
            load_db_table(1, bytes.fromhex("01 01 80 01 00 01 00000007 ff 01 02 81 01 00 00 ff 00"))

    def test_index_order_identity_replacement_and_release(self):
        db = DbRepository.__new__(DbRepository)
        db.cache_dir = "fixture"
        db.tables = {1: {0: DbColumn((0,), ((12,),))}}
        first, second = DbRow(8, 1, {}), DbRow(2, 1, {})
        db._rows_by_table = {1: (first, second)}
        view = read_db_table(db, 1)
        self.assertEqual(tuple(view.rows), (8, 2))
        self.assertIs(db.rows_by_id(1), view.rows)
        with self.assertRaises(TypeError):
            view.rows[3] = first
        for invalid in ((first, first), (DbRow(8, 2, {}),)):
            db._rows_by_table[1] = invalid
            with self.assertRaisesRegex(ValueError, "invalid row identity"):
                db.rows_by_id(1)
        db._rows_by_table[1] = ()
        self.assertFalse(db.rows_by_id(1))
        owner = ref(db)
        del db
        self.assertIsNone(owner())
        self.assertEqual(view.scalar(8, 0), 12)
