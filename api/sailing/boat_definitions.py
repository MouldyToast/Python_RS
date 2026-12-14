"""Boat definitions from revision-243 DB table 166."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository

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


def load_sailing_boat_definitions(db: DbRepository) -> Mapping[int, SailingBoatDefinition]:
    definitions = {}
    if BOAT_TABLE not in db.tables:
        raise ValueError(f"Cache {db.cache_dir}: missing table {BOAT_TABLE}")
    for row in db.get_rows(BOAT_TABLE):
        definition = SailingBoatDefinition(
            row_id=row.id,
            type_id=db.require_scalar(row, 0, 0),
            name=db.require_scalar(row, 1, 36),
            level_required=db.require_scalar(row, 4, 0),
            player_capacity=db.require_scalar(row, 5, 0),
            retrieval_cost=db.require_scalar(row, 18, 0),
        )
        if definition.player_capacity < 1:
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {row.id}, column 5: "
                             "capacity must include the captain")
        if definition.type_id in definitions:
            raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, row {row.id}, column 0: "
                             f"duplicate boat type ID {definition.type_id}")
        definitions[definition.type_id] = definition
    missing = set(BOAT_TYPE_IDS.values()) - definitions.keys()
    if missing:
        raise ValueError(f"Cache {db.cache_dir}: table {BOAT_TABLE}, column 0: "
                         f"missing boat type IDs {sorted(missing)}")
    return MappingProxyType(definitions)
