"""Boat definitions from revision-243 DB table 166."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.cache_store import CacheStore
from api.cache.db_repository import DbRepository, DbRow

BOAT_TABLE = 166
BOAT_TYPE_IDS = MappingProxyType({"raft": 0, "skiff": 1, "sloop": 2})


@dataclass(frozen=True)
class SailingBoatDefinition:
    row_id: int
    type_id: int
    name: str
    level_required: int
    player_capacity: int
    retrieval_cost: int


def _scalar(db: DbRepository, row: DbRow, column_id: int, type_id: int):
    schema = db.tables[BOAT_TABLE].get(column_id)
    column = db.get_column(row, column_id)
    if (schema is None or schema.types != (type_id,) or column is None
            or column.types != schema.types or len(column.values) != 1):
        raise ValueError(f"table {BOAT_TABLE}, row {row.id}, column {column_id}: "
                         f"expected one value of type {type_id}")
    return column.values[0][0]


def load_sailing_boat_definitions(cache: CacheStore) -> Mapping[int, SailingBoatDefinition]:
    db = DbRepository(cache)
    definitions = {}
    try:
        if BOAT_TABLE not in db.tables:
            raise ValueError(f"missing table {BOAT_TABLE}")
        for row in db.get_rows(BOAT_TABLE):
            definition = SailingBoatDefinition(
                row_id=row.id,
                type_id=_scalar(db, row, 0, 0),
                name=_scalar(db, row, 1, 36),
                level_required=_scalar(db, row, 4, 0),
                player_capacity=_scalar(db, row, 5, 0),
                retrieval_cost=_scalar(db, row, 18, 0),
            )
            if definition.player_capacity < 1:
                raise ValueError(f"table {BOAT_TABLE}, row {row.id}, column 5: "
                                 "capacity must include the captain")
            if definition.type_id in definitions:
                raise ValueError(f"table {BOAT_TABLE}, row {row.id}, column 0: "
                                 f"duplicate boat type ID {definition.type_id}")
            definitions[definition.type_id] = definition
        missing = set(BOAT_TYPE_IDS.values()) - definitions.keys()
        if missing:
            raise ValueError(f"table {BOAT_TABLE}, column 0: missing boat type IDs {sorted(missing)}")
    except ValueError as error:
        raise ValueError(f"Cache {cache.cache_dir}: {error}") from error
    return MappingProxyType(definitions)
