"""Sailing shop catalogs for the Boat Emporium and Seb's Shipyard Supplies.

Boat prices come from packed Omnishop rows, as in TSPS BoatShop.Sailing.js
and Omnishop.plugin.js at 62775a1694d0. The traditional shop's supplies
and rates come from the same pin's shops.json, shop 1411.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from api.cache.catalog_tables import CatalogTables
from api.cache.db_repository import DbRepository, read_db_table
from api.cache.inv_type import load_inv_capacity
from api.mechanics.shop_stock import COINS, ShopStock
from api.sailing.boat_definitions import BOAT_TABLE, BOAT_TYPE_IDS, SailingBoatDefinition

BOAT_SHOP_ROW = 8548
INV_SHIPYARD_SHOP = 969
SHIPYARD_SUPPLY_NAME = "Seb's Shipyard Supplies"
_INHERIT = -(2 ** 31)

# The packed InvType supplies capacity. TSPS shop 1411 supplies the ordered stock.
SHOP_STOCK = (
    (4819, 1000),
    (4820, 1000),
    (1941, 2500),
    (31964, 500),
    (33074, 100),
)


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
    if BOAT_SHOP_ROW not in catalog.stock_by_shop:
        raise ValueError(f"Cache {db.cache_dir}: missing boat shop row {BOAT_SHOP_ROW}")
    shop = catalog.shops.rows[BOAT_SHOP_ROW]

    def invalid(row, message):
        raise ValueError(f"Cache {db.cache_dir}: boat shop stock row {row}: {message}")

    by_row = {boat.row_id: boat for boat in boats.values()}
    result = []
    seen = set()
    for rid in catalog.stock_by_shop[BOAT_SHOP_ROW]:
        stock = catalog.stock.rows[rid]
        boat = by_row.get(db.require_scalar(stock, 23, 74))
        if (boat is None or boat.type_id not in BOAT_TYPE_IDS.values()
                or boat.type_id in seen or boat_rows.scalar(boat.row_id, 40)):
            invalid(rid, "invalid or duplicate purchasable boat reference")
        seen.add(boat.type_id)

        # The existing transaction supports a single, unrestricted purchase.
        # Any different pricing/quantity/permission contract requires a
        # dedicated consumer rather than silently applying coin-only logic.
        if (db.require_scalar(stock, 11, 0) not in (0, 1)
                or db.require_scalar(stock, 15, 0) != 1
                or any(db.require_scalar(stock, col, 0) for col in (12, 13, 14))
                or db.require_scalar(stock, 21, 1)
                or db.require_scalar(stock, 18, 1) != 1):
            invalid(rid, "unsupported stock purchase policy")
        costs = catalog.costs_by_stock[rid]
        if len(costs) != 1:
            invalid(rid, "expected one explicit currency cost")
        currency, amount = costs[0]
        if (currency not in catalog.currencies_by_shop[BOAT_SHOP_ROW]
                or catalog.currencies.field(currency, 0).values != ((COINS,),)
                or amount < 0):
            invalid(rid, "unsupported currency or cost")
        # A fixed price is the only supported pricing regime here. The
        # packed shop and stock defaults determine whether it is fixed.
        override = db.require_scalar(stock, 8, 0)
        rate = db.require_scalar(shop, 6, 0) if override == _INHERIT else override
        haggle_override = db.require_scalar(stock, 10, 0)
        haggle = db.require_scalar(shop, 8, 0) if haggle_override == _INHERIT else haggle_override
        if haggle != 0 or rate != 1000 or amount == 0:
            invalid(rid, "unsupported non-flat purchase price")
        result.append(BoatStock(
            rid, boat.type_id, db.require_scalar(stock, 0, 13), db.require_scalar(stock, 2, 33),
            boat.level_required, amount, boat_rows.scalar(boat.row_id, 7),
            boat.player_capacity, boat_rows.scalar(boat.row_id, 36),
            boat_rows.scalar(boat.row_id, 34),
        ))
    if not result:
        invalid(BOAT_SHOP_ROW, "empty catalog")
    return tuple(result)


def load_shipyard_shop(cache, obj_types, *, inv_capacities=None) -> ShopStock:
    capacity = load_inv_capacity(cache, INV_SHIPYARD_SHOP, capacities=inv_capacities)
    return ShopStock(INV_SHIPYARD_SHOP, capacity,
                     SHOP_STOCK, obj_types, sells_at=1300, buys_at=500)


@dataclass(frozen=True)
class SailingShopCatalogs:
    boat_stock: tuple[BoatStock, ...]
    supplies: ShopStock


def load_sailing_shop_catalogs(cache, db: DbRepository, catalog: CatalogTables,
                               boats: Mapping[int, SailingBoatDefinition], obj_types, *,
                               inv_capacities=None) -> SailingShopCatalogs:
    """Load the ordered deeds and the world's shared supply stock at startup."""
    return SailingShopCatalogs(load_boat_stock(db, catalog, boats),
                               load_shipyard_shop(cache, obj_types, inv_capacities=inv_capacities))
