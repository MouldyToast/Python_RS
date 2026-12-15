"""Ordered catalog schema and packed-stock audit against the existing caller."""

import os
from pathlib import Path
import unittest

from api.cache.cache_store import CacheStore
from api.cache.catalog_tables import read_catalog_tables
from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.sailing.boat_definitions import load_sailing_boat_definitions
from content.skills.sailing import sailing_shipyard as shipyard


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
    def test_existing_boat_stock_order_ids_and_costs_match_packed_rows(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        db = DbRepository(cache)
        catalog = read_catalog_tables(db, 39, 40, 41)
        self.assertEqual((len(catalog.shops.rows), len(catalog.stock.rows),
                          len(catalog.currencies.rows)), (32, 337, 48))
        shop = shipyard.DBROW_SAILING_BOAT_SHOP
        self.assertEqual(catalog.stock_by_shop[shop], tuple(row[0] for row in shipyard._BOAT_STOCK))
        boats = {item.row_id: item for item in load_sailing_boat_definitions(db).values()}
        for row_id, type_id, deed, level, cost, _ in shipyard._BOAT_STOCK:
            with self.subTest(row=row_id):
                self.assertEqual(catalog.stock.field(row_id, 0).scalar(), deed)
                self.assertEqual(catalog.stock.field(row_id, 2).source, "row")
                boat = boats[catalog.stock.field(row_id, 23).scalar()]
                self.assertEqual((boat.type_id, boat.level_required), (type_id, level))
                costs = [amount for currency, amount in catalog.costs_by_stock[row_id]
                         if (shipyard.OBJ_COINS,) in catalog.currencies.field(currency, 0).values]
                self.assertEqual(costs, [cost])


if __name__ == "__main__":
    unittest.main()
