"""Read-only identity and stat metadata from packed crew table 173.

Fields omitted from its packed schema (including recruitment rules) are
not inferred. The raw table view remains available for auditing.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table

CREW_TABLE = 173


@dataclass(frozen=True)
class CrewDescriptor:
    row_id: int
    unique_id: int
    boat_npc: int
    cargo_npcs: tuple[int, ...]
    sprite: int
    stats: tuple[int, int, int]


@dataclass(frozen=True)
class CrewTables:
    table: DbTableView
    by_id: Mapping[int, CrewDescriptor]
    by_row: Mapping[int, CrewDescriptor]


def load_sailing_crew_tables(db: DbRepository) -> CrewTables:
    table = read_db_table(db, CREW_TABLE, {
        0: (0,), 2: (32,), 3: (32,), 4: (23,), 22: (0,), 23: (0,), 24: (0,),
    })
    definitions = {}
    for unique_id, row in table.integer_index(0).items():
        row_id = row.id
        definitions[unique_id] = CrewDescriptor(
            row_id, unique_id, table.scalar(row_id, 2),
            tuple(npc for npc, in table.field(row_id, 3).values),
            table.scalar(row_id, 4),
            tuple(table.scalar(row_id, column) for column in (22, 23, 24)),
        )
    return CrewTables(table, MappingProxyType(definitions),
                      MappingProxyType({entry.row_id: entry for entry in definitions.values()}))
