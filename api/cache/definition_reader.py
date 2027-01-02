"""Big-endian fields shared by the revision 243 config decoders."""

import struct

from api.cache.cache_store import I32
from api.cache.text import read_string, skip_string

I16 = struct.Struct(">h")
I64 = struct.Struct(">q")
# Long-backed entries in the injected aaj.aj dispatch table.
LONG_TYPES = frozenset({49, 56, 71, 110, 115, 116, 213})


class DefinitionBuffer:
    """Commit only complete fields and report the failing field's start."""

    def __init__(self, data: bytes, label: str):
        self.data = data
        self.label = label
        self.offset = 0

    def error(self, message: str, offset: int | None = None) -> ValueError:
        return ValueError(f"{self.label} at byte {self.offset if offset is None else offset}: {message}")

    def finish(self):
        if self.offset != len(self.data):
            raise self.error("trailing bytes")

    def string(self) -> str:
        try:
            value, self.offset = read_string(self.data, self.offset)
        except ValueError as error:
            raise self.error("unterminated string") from error
        return value

    def params(self, values, definitions=None):
        try:
            self.offset = read_params(self.data, self.offset, values, definitions)
        except (IndexError, struct.error, ValueError) as error:
            raise self.error(f"invalid parameters: {error}") from error

    def integer(self, field: struct.Struct | None = None) -> int:
        pos = self.offset
        if field is None:
            if not 0 <= pos < len(self.data):
                raise self.error("unexpected end of file")
            self.offset = pos + 1
            return self.data[pos]
        if pos < 0 or pos + field.size > len(self.data):
            raise self.error("unexpected end of file")
        value, = field.unpack_from(self.data, pos)
        self.offset = pos + field.size
        return value


def read_u16(data, pos):
    # The entity decoders expose IndexError on a missing byte.
    if pos < 0:
        raise IndexError(f"missing unsigned short at byte {pos}")
    return (data[pos] << 8) | data[pos + 1], pos + 2


def read_nullable_u16(data, pos):
    value, pos = read_u16(data, pos)
    return None if value == 65535 else value, pos


def read_u24(data, pos):
    if pos < 0:
        raise IndexError("negative medium offset")
    return data[pos] << 16 | data[pos + 1] << 8 | data[pos + 2]


def read_nullable_loc(data, pos):
    """IdType.LOC selects a signed medium. Only -1 denotes an absent loc."""
    value = read_u24(data, pos)
    if value >= 0x800000:
        value -= 0x1000000
    return None if value == -1 else value, pos + 3


def read_params(data, pos, params, definitions=None):
    """Consume a 249 list (lv.ao). Scenery discards the values."""
    if pos < 0:
        raise IndexError("negative parameter offset")
    count = data[pos]
    pos += 1
    for _ in range(count):
        kind = data[pos]
        if params is not None:
            key = read_u24(data, pos + 1)
        pos += 4
        if kind == 1:
            if params is None:
                pos = skip_string(data, pos)
            else:
                value, pos = read_string(data, pos)
        else:
            field = I64 if kind == 2 else I32
            if params is not None:
                value, = field.unpack_from(data, pos)
            pos += field.size
        # zc.al appends. zc.lq finds the earliest node across all 249 blocks.
        if params is not None and key not in params:
            if definitions is not None:
                if key not in definitions:
                    raise ValueError(f"unknown parameter {key}")
                if not definitions[key].accepts(kind):
                    raise ValueError(f"wrong kind {kind} for parameter {key}")
            params[key] = value
    if pos > len(data):
        raise IndexError("truncated parameter list")
    return pos


# EntityOps.decodeOpcode (pl.aa). The sub-action index widens for conditional rules.
SUB_ACTION = struct.Struct(">BB")
CONDITION = struct.Struct(">BHHii")
SUB_CONDITION = struct.Struct(">BHHHii")
_OP_FIELDS = (SUB_ACTION, CONDITION, SUB_CONDITION)


def read_entity_op(data, pos, actions, slot):
    """EntityOps ignores hidden updates. An empty label clears the base action."""
    text, pos = read_string(data, pos)
    if not text:
        actions.pop(slot, None)
    elif text.lower() != "hidden":
        actions[slot] = text
    return pos


def skip_entity_op(data, pos, kind):
    return skip_string(data, pos + _OP_FIELDS[kind].size)
