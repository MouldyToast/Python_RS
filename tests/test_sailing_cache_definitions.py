import os
import unittest
from hashlib import sha256
from pathlib import Path

from api.cache.cache_store import ArchiveIndex, CacheStore, container_size, read_group_files
from api.cache.db_repository import DbColumn, DbRepository, load_db_row, load_db_table
from api.sailing.boat_definitions import load_sailing_boat_definitions
from api.sailing.cargo import INV_CARGO_HOLD
from engine.game.inv import INV_SIZES


class DbDecoderTests(unittest.TestCase):
    def test_row_preserves_signed_references_and_ordered_tuples(self):
        row = load_db_row(8112, bytes.fromhex(
            "04 a601"  # packed table 166
            " 03 40"
            " 05 01 00 01 00000000"  # explicit zero
            " 20 04 16 00 00 4a 02"  # two (coord, int, int, dbrow) tuples
            " 10000004 00000001 00000002 ffffffff"
            " 10000005 00000002 00000001 00001fb0"
            " 21 01 8024 00"  # two-byte smart carrying type 36, empty column
            " ff 00"
        ))
        self.assertEqual((row.id, row.table_id), (8112, 166))
        self.assertEqual(row.columns[5], DbColumn((0,), ((0,),)))
        self.assertEqual(row.columns[32], DbColumn(
            (22, 0, 0, 74), ((0x10000004, 1, 2, -1), (0x10000005, 2, 1, 8112)),
        ))
        self.assertEqual(row.columns[33], DbColumn((36,), ()))
        self.assertNotIn(4, row.columns)

    def test_table_preserves_schema_and_defaults(self):
        table = load_db_table(166, bytes.fromhex(
            "01 06 01 01 24 84 01 00 01 00000001 85 01 24 01 5261667400 ff 00",
        ))
        self.assertEqual(table[1], DbColumn((36,), ()))
        self.assertEqual(table[4], DbColumn((0,), ((1,),)))
        self.assertEqual(table[5], DbColumn((36,), (("Raft",),)))

    def test_malformed_files_report_their_file_id_and_byte_offset(self):
        with self.assertRaisesRegex(ValueError, "DB row 8110 at byte 0: unknown opcode 7"):
            load_db_row(8110, b"\x07\x00")
        with self.assertRaisesRegex(ValueError, "DB table 166 at byte 4: unknown script variable type 127"):
            load_db_table(166, bytes.fromhex("01 01 00 01 7f"))
        with self.assertRaisesRegex(ValueError, "DB row 8110 at byte 1: invalid packed table ID"):
            load_db_row(8110, bytes.fromhex("04 ffffffff10 00"))


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to the extracted disk cache")
class SailingPackedCacheTests(unittest.TestCase):
    def test_cargo_inventory_sizes_match_the_packed_inv_types(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        files = read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 5)
        self.assertEqual(tuple(INV_CARGO_HOLD.values()), (963, 964, 965, 966, 967))
        for inv_id in INV_CARGO_HOLD.values():
            self.assertEqual(files[inv_id], b"\x02" + INV_SIZES[inv_id].to_bytes(2, "big") + b"\x00")

    def test_revision_243_boat_definitions(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        raw = cache.read_group(255, 2)
        self.assertEqual(
            sha256(raw[:container_size(raw)]).hexdigest(),
            "e60bc58e0824bcba3fa217eeb7c25dafbb5e6470ab7a3708a0b151a1c6cc90b4",
        )
        db = DbRepository(cache)
        rows = db.get_rows(166)
        self.assertEqual([row.id for row in rows], [8110, 8111, 8112, 8113, 17348])
        self.assertNotIn(3, rows[0].columns)
        self.assertEqual(db.get_column(rows[0], 3).values, (("",),))

        definitions = load_sailing_boat_definitions(cache)
        self.assertEqual(
            [(boat.row_id, boat.name, boat.level_required, boat.player_capacity, boat.retrieval_cost)
             for boat in (definitions[0], definitions[1], definitions[2])],
            [(8110, "Raft", 1, 2, 250), (8111, "Skiff", 15, 5, 3750),
             (8112, "Sloop", 50, 10, 50000)],
        )
