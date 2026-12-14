"""Cargo hold eligibility from revision-243 DB table 196."""

from dataclasses import dataclass

from api.cache.db_repository import DbRepository

CARGO_WHITELIST_TABLE = 196
COURIER_CARGO_CATEGORY = 2294
SALVAGE_CATEGORY = 2296


@dataclass(frozen=True)
class SailingCargoWhitelist:
    item_ids: frozenset[int]
    categories: frozenset[int]

    def allows(self, obj_id, obj_types, *, category=None):
        obj = obj_types.get(obj_id)
        if obj is None or obj.certtemplate >= 0:
            return False
        if category is not None:
            return obj.category == category and category in self.categories
        return obj_id in self.item_ids or obj.category in self.categories

    def side_mask(self, inventory, obj_types):
        return sum(1 << slot for slot, item in enumerate(inventory)
                   if item is not None and item[1] > 0 and self.allows(item[0], obj_types))


def load_sailing_cargo_whitelist(db: DbRepository) -> SailingCargoWhitelist:
    rows = db.get_rows(CARGO_WHITELIST_TABLE)
    if len(rows) != 1:
        raise ValueError(f"Cache {db.cache_dir}: table {CARGO_WHITELIST_TABLE}: expected one cargo whitelist row")
    row = rows[0]
    return SailingCargoWhitelist(
        item_ids=frozenset(obj_id for obj_id, in db.require_column(row, 0, (33,))),
        categories=frozenset(category for category, in db.require_column(row, 1, (41,))),
    )
