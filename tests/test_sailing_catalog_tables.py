"""Ordered catalog schema and packed-stock audit against the existing caller."""

import os
from pathlib import Path
import unittest

from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.cache.catalog_tables import read_catalog_tables
from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.sailing.boat_definitions import load_sailing_boat_definitions
from api.sailing.boat_shop import BOAT_SHOP_ROW, SHOP_STOCK, load_boat_stock, load_sailing_shop_catalogs
from engine.game.obj_type_decoder import decode_obj


class CatalogReaderTests(unittest.TestCase):
    def fixture(self, cost_currency=30):
        db = DbRepository.__new__(DbRepository)
        db.cache_dir = "fixture"
        db.tables = {
            1: {2: DbColumn((74,)), 5: DbColumn((74,)), 9: DbColumn((74,), ((30,),))},
            2: {0: DbColumn((13,)), 2: DbColumn((33,)), 7: DbColumn((74, 0))},
            3: {0: DbColumn((13,))},
        }
        db._rows_by_table = {
            1: (DbRow(10, 1, {5: DbColumn((74,), ((22,), (21,)))}),),
            2: (DbRow(21, 2, {7: DbColumn((74, 0), ((cost_currency, 0),))}), DbRow(22, 2, {})),
            3: (DbRow(30, 3, {}),),
        }
        return db

    def test_order_defaults_and_explicit_zero_cost_are_preserved(self):
        catalog = read_catalog_tables(self.fixture(), 1, 2, 3)
        self.assertEqual(catalog.stock_by_shop[10], (22, 21))
        self.assertEqual(catalog.default_currency_by_shop[10], 30)
        self.assertEqual(catalog.shops.field(10, 9).source, "default")
        self.assertEqual(catalog.costs_by_stock[21], ((30, 0),))
        self.assertEqual(catalog.costs_by_stock[22], ())
        self.assertEqual(catalog.stock.field(22, 7).source, "absent")

    def test_unknown_currency_reference_is_reported(self):
        with self.assertRaisesRegex(ValueError, "table 2, row 21, column 7: missing table 3 row 31"):
            read_catalog_tables(self.fixture(cost_currency=31), 1, 2, 3)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedCatalogReaderTests(unittest.TestCase):
    def test_shared_catalog_loads_packed_boat_stock_and_supply_inventory(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        db = DbRepository(cache)
        catalog = read_catalog_tables(db, 39, 40, 41)
        self.assertEqual((len(catalog.shops.rows), len(catalog.stock.rows),
                          len(catalog.currencies.rows)), (32, 337, 48))
        shop = BOAT_SHOP_ROW
        boats = load_sailing_boat_definitions(db)
        object_files = read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 10)
        obj_types = {item: decode_obj(item, object_files[item]) for item, _ in SHOP_STOCK}
        shops = load_sailing_shop_catalogs(cache, db, catalog, boats, obj_types)
        entries = shops.boat_stock
        self.assertEqual(shops.supplies.inv_id, 969)
        self.assertEqual(shops.supplies.capacity, 5)
        self.assertEqual(tuple(shops.supplies.display()), SHOP_STOCK)
        self.assertEqual(catalog.stock_by_shop[shop], tuple(entry.row_id for entry in entries))
        self.assertEqual([(e.type_id, e.level_required, e.cost) for e in entries],
                         [(0, 1, 1000), (1, 15, 15000), (2, 50, 200000)])
        self.assertEqual([e.player_capacity for e in entries], [2, 5, 10])
        self.assertEqual([e.facility_count for e in entries], [1, 7, 13])
        for entry in entries:
            self.assertEqual(catalog.stock.field(entry.row_id, 0).scalar(), entry.deed_id)
            self.assertEqual(catalog.stock.field(entry.row_id, 2).scalar(), entry.display_id)

        # Unknown pricing/permissions fail closed instead of charging inline
        # values. Mutate the packed in-memory fixture, never the game cache.
        for column, value in ((8, 500), (18, 0), (23, 999999)):
            with self.subTest(column=column):
                original = db._rows_by_table[40]
                db._rows_by_table[40] = tuple(
                    DbRow(row.id, row.table_id, {**row.columns,
                        column: DbColumn(db.tables[40][column].types, ((value,),))})
                    if row.id == entries[0].row_id else row for row in original)
                try:
                    with self.assertRaisesRegex(ValueError, "boat shop stock row"):
                        load_boat_stock(db, read_catalog_tables(db, 39, 40, 41), boats)
                finally:
                    db._rows_by_table[40] = original


if __name__ == "__main__":
    unittest.main()
