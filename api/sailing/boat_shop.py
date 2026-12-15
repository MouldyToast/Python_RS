"""Read a boat shop's supported purchase metadata from the shared catalog.

Reference: TSPS 62775a1694d0, BoatShop.Sailing.js and
interface/Omnishop.plugin.js; price fields verified against the configured
cache and the omnishop cost scripts. The existing Python_RS purchase handler
only supports one boat and a fixed inventory-currency price per transaction.
Reject rows outside that contract instead of guessing their behavior.
"""

from dataclasses import dataclass
from collections.abc import Mapping

from api.cache.catalog_tables import CatalogTables
from api.cache.db_repository import DbRepository, read_db_table
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition

BOAT_SHOP_ROW = 8548
COIN_ITEM = 995
_INHERIT = -(2 ** 31)


@dataclass(frozen=True)
class BoatStock:
    row_id: int
    type_id: int
    deed_id: int
    display_id: int
    level_required: int
    cost: int
    size_description: str
    player_capacity: int
    crew_capacity: int
    facility_count: int


def load_boat_stock(db: DbRepository, catalog: CatalogTables,
                    boats: Mapping[int, SailingBoatDefinition]) -> tuple[BoatStock, ...]:
    boat_rows = read_db_table(db, BOAT_TABLE, {7: (36,), 34: (0,), 36: (0,), 40: (1,)})
    shops = read_db_table(db, catalog.shops.id, {6: (0,), 8: (0,)})
    stock = read_db_table(db, catalog.stock.id, {
        0: (13,), 2: (33,), 8: (0,), 10: (0,), 11: (0,),
        12: (0,), 13: (0,), 14: (0,), 15: (0,), 18: (1,), 21: (1,), 23: (74,),
    })
    currencies = catalog.currencies
    if BOAT_SHOP_ROW not in catalog.stock_by_shop:
        raise ValueError(f"Cache {db.cache_dir}: missing boat shop row {BOAT_SHOP_ROW}")

    def invalid(row, message):
        raise ValueError(f"Cache {db.cache_dir}: boat shop stock row {row}: {message}")

    by_row = {boat.row_id: boat for boat in boats.values()}
    result = []
    seen = set()
    for rid in catalog.stock_by_shop[BOAT_SHOP_ROW]:
        boat = by_row.get(stock.scalar(rid, 23))
        if (boat is None or boat.type_id not in BOAT_TYPE_IDS.values()
                or boat.type_id in seen or boat_rows.scalar(boat.row_id, 40)):
            invalid(rid, "invalid or duplicate purchasable boat reference")
        seen.add(boat.type_id)

        # The existing transaction supports a single, unrestricted purchase.
        # Any different pricing/quantity/permission contract requires a
        # dedicated consumer rather than silently applying coin-only logic.
        if (stock.scalar(rid, 11) not in (0, 1)
                or stock.scalar(rid, 15) != 1
                or any(stock.scalar(rid, col) for col in (12, 13, 14, 21))
                or stock.scalar(rid, 18) != 1):
            invalid(rid, "unsupported stock purchase policy")
        costs = catalog.costs_by_stock[rid]
        if len(costs) != 1:
            invalid(rid, "expected one explicit currency cost")
        currency, amount = costs[0]
        if (currency not in catalog.currencies_by_shop[BOAT_SHOP_ROW]
                or currencies.field(currency, 0).values != ((COIN_ITEM,),)
                or amount < 0):
            invalid(rid, "unsupported currency or cost")
        # A fixed price is the only supported pricing regime here. The
        # packed shop and stock defaults determine whether it is fixed.
        override = stock.scalar(rid, 8)
        rate = shops.scalar(BOAT_SHOP_ROW, 6) if override == _INHERIT else override
        haggle_override = stock.scalar(rid, 10)
        haggle = shops.scalar(BOAT_SHOP_ROW, 8) if haggle_override == _INHERIT else haggle_override
        if haggle != 0 or rate != 1000 or amount == 0:
            invalid(rid, "unsupported non-flat purchase price")
        result.append(BoatStock(
            rid, boat.type_id, stock.scalar(rid, 0), stock.scalar(rid, 2),
            boat.level_required, amount, boat_rows.scalar(boat.row_id, 7),
            boat.player_capacity, boat_rows.scalar(boat.row_id, 36),
            boat_rows.scalar(boat.row_id, 34),
        ))
    if not result:
        invalid(BOAT_SHOP_ROW, "empty catalog")
    return tuple(result)
