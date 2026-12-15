"""Read-only ordered catalog and currency table reader.

Preserves the packed row order, references, explicit costs and defaults.
No price calculation or purchase behavior is inferred from the schema.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table


@dataclass(frozen=True)
class CatalogTables:
    shops: DbTableView
    stock: DbTableView
    currencies: DbTableView
    stock_by_shop: Mapping[int, tuple[int, ...]]
    currencies_by_shop: Mapping[int, tuple[int, ...]]
    default_currency_by_shop: Mapping[int, int]
    costs_by_stock: Mapping[int, tuple[tuple[int, int], ...]]


def _check_reference(source, row_id, column, target, target_table):
    if target not in target_table.rows:
        raise ValueError(f"Cache {source.cache_dir}: table {source.id}, row {row_id}, "
                         f"column {column}: missing table {target_table.id} row {target}")


def read_catalog_tables(db: DbRepository, shop_table: int, stock_table: int,
                        currency_table: int) -> CatalogTables:
    shops = read_db_table(db, shop_table, {2: (74,), 5: (74,), 9: (74,)})
    stock = read_db_table(db, stock_table, {0: (13,), 2: (33,), 7: (74, 0)})
    currencies = read_db_table(db, currency_table, {0: (13,)})

    stock_by_shop = {}
    currencies_by_shop = {}
    default_currency_by_shop = {}
    costs_by_stock = {}
    for row_id in shops.rows:
        stock_ids = tuple(value for value, in shops.field(row_id, 5).values)
        currency_ids = tuple(value for value, in shops.field(row_id, 2).values)
        default_currency = shops.field(row_id, 9).scalar()
        for stock_id in stock_ids:
            _check_reference(shops, row_id, 5, stock_id, stock)
        for currency_id in currency_ids:
            _check_reference(shops, row_id, 2, currency_id, currencies)
        _check_reference(shops, row_id, 9, default_currency, currencies)
        stock_by_shop[row_id] = stock_ids
        currencies_by_shop[row_id] = currency_ids
        default_currency_by_shop[row_id] = default_currency

    for row_id in stock.rows:
        costs = stock.field(row_id, 7).values
        for currency_id, _ in costs:
            _check_reference(stock, row_id, 7, currency_id, currencies)
        costs_by_stock[row_id] = costs

    return CatalogTables(shops, stock, currencies, MappingProxyType(stock_by_shop),
                         MappingProxyType(currencies_by_shop), MappingProxyType(default_currency_by_shop),
                         MappingProxyType(costs_by_stock))
