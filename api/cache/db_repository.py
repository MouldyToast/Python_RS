"""Revision-243 DB row and table loaders for JS5 config groups 38 and 39.

Wire format follows TSPS client/rs/config/db at 62775a1694d0.
"""

import struct
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.cache_store import (
    ArchiveIndex, CacheStore, read_group_files, read_short_smart, read_uleb128,
)

_STRING_TYPES = frozenset({36, 42})
# TSPS ScriptVarType plus integer-backed types present in the packed 2796 groups.
_INT_TYPES = frozenset({
    0, 1, 6, 7, 8, 9, 10, 11, 13, 14, 17, 22, 23, 25, 26, 28, 30, 31, 32,
    33, 37, 39, 40, 41, 55, 59, 62, 73, 74, 118, 209,
})
DbValue = int | str


@dataclass(frozen=True)
class DbColumn:
    types: tuple[int, ...]
    values: tuple[tuple[DbValue, ...], ...] = ()


@dataclass(frozen=True)
class DbRow:
    id: int
    table_id: int
    columns: Mapping[int, DbColumn]


class _DbBuffer:
    def __init__(self, data: bytes, label: str):
        self.data = data
        self.label = label
        self.offset = 0

    def error(self, message: str, offset: int | None = None) -> ValueError:
        return ValueError(f"{self.label} at byte {self.offset if offset is None else offset}: {message}")

    def read(self, size: int) -> bytes:
        end = self.offset + size
        if end > len(self.data):
            raise self.error("unexpected end of file")
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def byte(self) -> int:
        if not 0 <= self.offset < len(self.data):
            raise self.error("unexpected end of file")
        value = self.data[self.offset]
        self.offset += 1
        return value

    def smart(self) -> int:
        try:
            value, self.offset = read_short_smart(self.data, self.offset)
        except (IndexError, struct.error) as error:
            raise self.error("truncated unsigned short smart") from error
        return value

    def packed_id(self) -> int:
        start = self.offset
        try:
            value, self.offset = read_uleb128(self.data, start)
        except IndexError as error:
            # Packed fields consume the available prefix. Short smarts commit atomically.
            if 0 <= start < len(self.data):
                self.offset = len(self.data)
            raise self.error("unexpected end of file") from error
        except ValueError as error:
            self.offset = start + 5
            raise self.error("invalid packed table ID", start) from error
        return value - 0x100000000 if value >= 0x80000000 else value

    def value(self, type_id: int) -> DbValue:
        if type_id in _STRING_TYPES:
            end = self.data.find(b"\x00", self.offset)
            if end < 0:
                raise self.error("unterminated string")
            value = self.data[self.offset:end].decode("cp1252", errors="replace")
            self.offset = end + 1
            return value
        return int.from_bytes(self.read(4), "big", signed=True)

    def column_type(self) -> int:
        offset = self.offset
        type_id = self.smart()
        if type_id not in _STRING_TYPES and type_id not in _INT_TYPES:
            raise self.error(f"unknown script variable type {type_id}", offset)
        return type_id

    def column(self, has_values: bool) -> DbColumn:
        types = tuple(self.column_type() for _ in range(self.byte()))
        if not has_values:
            return DbColumn(types)
        count = self.smart()
        return DbColumn(types, tuple(tuple(self.value(type_id) for type_id in types)
                                     for _ in range(count)))


def load_db_row(file_id: int, data: bytes) -> DbRow:
    buffer = _DbBuffer(data, f"DB row {file_id}")
    columns = {}
    table_id = -1
    while opcode := buffer.byte():
        if opcode == 3:
            buffer.byte()  # Declared column count
            while (column_id := buffer.byte()) != 255:
                columns[column_id] = buffer.column(has_values=True)
        elif opcode == 4:
            table_id = buffer.packed_id()
        else:
            raise buffer.error(f"unknown opcode {opcode}", buffer.offset - 1)
    return DbRow(file_id, table_id, MappingProxyType(columns))


def load_db_table(file_id: int, data: bytes) -> Mapping[int, DbColumn]:
    buffer = _DbBuffer(data, f"DB table {file_id}")
    columns = {}
    while opcode := buffer.byte():
        if opcode != 1:
            raise buffer.error(f"unknown opcode {opcode}", buffer.offset - 1)
        buffer.byte()  # Declared column count
        while (settings := buffer.byte()) != 255:
            columns[settings & 127] = buffer.column(has_values=bool(settings & 128))
    return MappingProxyType(columns)


class DbRepository:
    def __init__(self, cache: CacheStore):
        self.cache_dir = cache.cache_dir
        try:
            index = ArchiveIndex.parse(cache, 2)
            table_files = read_group_files(cache, 2, index, 39)
            row_files = read_group_files(cache, 2, index, 38)
            tables = {file_id: load_db_table(file_id, data) for file_id, data in table_files.items()}
            rows_by_table: dict[int, list[DbRow]] = {}
            for file_id, data in row_files.items():
                row = load_db_row(file_id, data)
                rows_by_table.setdefault(row.table_id, []).append(row)
        except ValueError as error:
            raise ValueError(f"Cache {cache.cache_dir}: {error}") from error
        self.tables = MappingProxyType(tables)
        self._rows_by_table = {table_id: tuple(rows) for table_id, rows in rows_by_table.items()}

    def get_rows(self, table_id: int) -> tuple[DbRow, ...]:
        return self._rows_by_table.get(table_id, ())

    def get_column(self, row: DbRow, column_id: int) -> DbColumn | None:
        column = row.columns.get(column_id)
        if column is not None:
            return column
        default = self.tables.get(row.table_id, {}).get(column_id)
        return default if default and default.values else None

    def require_column(self, row: DbRow, column_id: int, types: tuple[int, ...]):
        schema = self.tables.get(row.table_id, {}).get(column_id)
        column = self.get_column(row, column_id)
        if schema is None or schema.types != types or column is None or column.types != types:
            raise self._column_error(row, column_id, f"expected column types {types}")
        return column.values

    def require_scalar(self, row: DbRow, column_id: int, type_id: int):
        values = self.require_column(row, column_id, (type_id,))
        if len(values) != 1:
            raise self._column_error(row, column_id, "expected one value")
        return values[0][0]

    def require_reference(self, rows, row: DbRow, column_id: int, target: int, target_table: int) -> DbRow:
        result = rows.get(target)
        if result is None:
            raise self._column_error(row, column_id, f"missing table {target_table} row {target}")
        return result

    def _column_error(self, row: DbRow, column_id: int, message: str) -> ValueError:
        return ValueError(f"Cache {self.cache_dir}: table {row.table_id}, row {row.id}, "
                          f"column {column_id}: {message}")


@dataclass(frozen=True)
class DbField:
    """A field with its schema and origin preserved, even when it has no value."""

    types: tuple[int, ...]
    values: tuple[tuple[DbValue, ...], ...]
    source: str  # row, default, or absent

    def scalar(self):
        if len(self.types) != 1 or len(self.values) != 1:
            raise ValueError("expected a single scalar value")
        return self.values[0][0]


@dataclass(frozen=True)
class DbTableView:
    """Validated read-only view of a packed table, including schema-only tables."""

    cache_dir: object
    id: int
    schema: Mapping[int, DbColumn]
    rows: Mapping[int, DbRow]

    def field(self, row_id: int, column_id: int) -> DbField:
        row = self.rows.get(row_id)
        if row is None:
            raise ValueError(f"Cache {self.cache_dir}: missing table {self.id} row {row_id}")
        schema = self.schema.get(column_id)
        if schema is None:
            raise ValueError(f"Cache {self.cache_dir}: table {self.id}, row {row_id}, "
                             f"column {column_id}: not present in packed schema")
        column = row.columns.get(column_id)
        if column is not None:
            return DbField(column.types, column.values, "row")
        if schema.values:
            return DbField(schema.types, schema.values, "default")
        return DbField(schema.types, (), "absent")


    def scalar(self, row_id: int, column_id: int, *, optional=False):
        field = self.field(row_id, column_id)
        if optional and not field.values:
            return None
        try:
            return field.scalar()
        except ValueError as error:
            raise ValueError(f"Cache {self.cache_dir}: table {self.id}, row {row_id}, "
                             f"column {column_id}: expected a single scalar value") from error

    def integer_index(self, column_id: int) -> Mapping[int, DbRow]:
        """Index scalar integer keys, never silently overwrite duplicate IDs."""
        schema = self.schema.get(column_id)
        if schema is None or schema.types != (0,):
            raise ValueError(f"Cache {self.cache_dir}: table {self.id}, column {column_id}: "
                             "expected integer ID column")
        result = {}
        for row_id, row in self.rows.items():
            key = self.scalar(row_id, column_id)
            if key in result:
                raise ValueError(f"Cache {self.cache_dir}: table {self.id}, row {row_id}, "
                                 f"column {column_id}: duplicate identity {key}")
            result[key] = row
        return MappingProxyType(result)


def read_db_table(db: DbRepository, table_id: int,
                  expected: Mapping[int, tuple[int, ...]] | None = None) -> DbTableView:
    """Validate a selected table against its packed schema and optional type contract.

    Unlike require_column, this reader permits absent values and empty row
    lists; consumers must decide which fields are required.
    """
    schema = db.tables.get(table_id)
    if schema is None:
        raise ValueError(f"Cache {db.cache_dir}: missing table {table_id}")
    for column_id, types in (expected or {}).items():
        if column_id not in schema or schema[column_id].types != types:
            raise ValueError(f"Cache {db.cache_dir}: table {table_id}, column {column_id}: "
                             f"expected column types {types}")
    rows = {}
    for row in db.get_rows(table_id):
        if row.table_id != table_id or row.id in rows:
            raise ValueError(f"Cache {db.cache_dir}: table {table_id}, row {row.id}: invalid row identity")
        for column_id, column in row.columns.items():
            if column_id not in schema or schema[column_id].types != column.types:
                raise db._column_error(row, column_id, "row column does not match packed schema")
        rows[row.id] = row
    return DbTableView(db.cache_dir, table_id, MappingProxyType(dict(schema)), MappingProxyType(rows))
