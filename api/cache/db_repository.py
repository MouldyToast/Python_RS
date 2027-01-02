"""Revision-243 DB row and table loaders for JS5 config groups 38 and 39.

Column layouts follow DBRowConfig, DbTableType and the injected aaj.aj type table.
"""

import struct
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.cache_store import (
    ArchiveIndex, CacheStore, I32, read_group_files, read_short_smart, read_uleb128,
)
from api.cache.definition_reader import DefinitionBuffer, I64, LONG_TYPES

# Non-null entries in aaj.aj. Only 36 selects a string, including in DB defaults.
_VALUE_TYPES = frozenset(range(123)) - {50} | {209, 212, 213, 214, 217}
DbValue = int | str


@dataclass(frozen=True, slots=True)
class DbColumn:
    types: tuple[int, ...]
    values: tuple[tuple[DbValue, ...], ...] = ()


@dataclass(frozen=True, slots=True)
class DbRow:
    id: int
    table_id: int
    columns: Mapping[int, DbColumn]


class _DbBuffer(DefinitionBuffer):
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
        if type_id == 36:
            return self.string()
        return self.integer(I64 if type_id in LONG_TYPES else I32)

    def column_type(self) -> int:
        offset = self.offset
        type_id = self.smart()
        if type_id not in _VALUE_TYPES:
            raise self.error(f"unknown script variable type {type_id}", offset)
        return type_id

    def typed_values(self, types):
        count = self.smart()
        if not types:
            return ()
        # Most packed columns are single scalars. Keep the same tuple shape.
        if count == 1 and len(types) == 1:
            return ((self.value(types[0]),),)
        return tuple(tuple(self.value(t) for t in types) for _ in range(count))

    def columns(self, defaults: list[DbColumn | None] | None = None) -> Mapping[int, DbColumn]:
        schema = defaults is not None
        limit = self.integer()
        columns = {}
        while (setting := self.integer()) != 255:
            column_id = setting & 127 if schema else setting
            start = self.offset - 1
            if column_id >= limit:
                raise self.error(f"column {column_id} outside declared count {limit}", start)
            width = self.integer()
            types = (self.column_type(),) if width == 1 else tuple(self.column_type() for _ in range(width))
            if not schema or setting & 128:
                column = DbColumn(types, self.typed_values(types))
                if schema:
                    if not defaults:
                        defaults.extend([None] * limit)
                    if column_id >= len(defaults):
                        raise self.error(f"column {column_id} outside default array", start)
                    defaults[column_id] = column
            else:
                # aas replaces types but retains the independent default array.
                column = defaults[column_id] if column_id < len(defaults) else None
                if column is None:
                    column = DbColumn(types)
                if column.types != types:
                    raise self.error(f"incompatible default for column {column_id}", start)
            columns[column_id] = column
        return MappingProxyType(columns)

    def finish(self):
        if self.offset != len(self.data):
            raise self.error("trailing bytes")


def load_db_row(file_id: int, data: bytes) -> DbRow:
    buffer = _DbBuffer(data, f"DB row {file_id}")
    columns = MappingProxyType({})
    table_id = -1
    while opcode := buffer.integer():
        if opcode == 3:
            columns = buffer.columns()
        elif opcode == 4:
            table_id = buffer.packed_id()
        else:
            raise buffer.error(f"unknown opcode {opcode}", buffer.offset - 1)
    buffer.finish()
    return DbRow(file_id, table_id, columns)


def load_db_table(file_id: int, data: bytes) -> Mapping[int, DbColumn]:
    buffer = _DbBuffer(data, f"DB table {file_id}")
    columns = MappingProxyType({})
    defaults = []
    while opcode := buffer.integer():
        if opcode != 1:
            raise buffer.error(f"unknown opcode {opcode}", buffer.offset - 1)
        columns = buffer.columns(defaults)
    buffer.finish()
    return columns


class DbRepository:
    _indexes = None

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

    def rows_by_id(self, table_id: int) -> Mapping[int, DbRow]:
        """Share ordered row identities across joins for this repository's lifetime."""
        rows = self.get_rows(table_id)
        if self._indexes is None:
            self._indexes = {}
        cached = self._indexes.get(table_id)
        if cached is not None and cached[0] is rows:
            return cached[1]
        result = {}
        for row in rows:
            if row.table_id != table_id or row.id in result:
                raise ValueError(f"Cache {self.cache_dir}: table {table_id}, row {row.id}: invalid row identity")
            result[row.id] = row
        index = MappingProxyType(result)
        self._indexes[table_id] = rows, index
        return index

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


@dataclass(frozen=True, slots=True)
class DbField:
    """A field with its schema and origin preserved, even when it has no value."""

    types: tuple[int, ...]
    values: tuple[tuple[DbValue, ...], ...]
    source: str  # row, default, or absent

    def scalar(self):
        if len(self.types) != 1 or len(self.values) != 1:
            raise ValueError("expected a single scalar value")
        return self.values[0][0]


@dataclass(frozen=True, slots=True)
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
    rows = db.rows_by_id(table_id)
    for row in rows.values():
        for column_id, column in row.columns.items():
            if column_id not in schema or schema[column_id].types != column.types:
                raise db._column_error(row, column_id, "row column does not match packed schema")
    return DbTableView(db.cache_dir, table_id, MappingProxyType(dict(schema)), rows)
