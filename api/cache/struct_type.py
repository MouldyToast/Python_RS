"""Revision 243 parameter definitions (2/11) and struct values (2/34)."""

from dataclasses import dataclass

from api.cache.cache_store import ArchiveIndex, I32, read_group_files
from api.cache.definition_reader import DefinitionBuffer, I64, LONG_TYPES


@dataclass(frozen=True, slots=True)
class ParamType:
    type_id: int = 0
    default_int: int = 0
    default_long: int = 0
    default_string: str | None = None
    members_only: bool = True

    @property
    def default(self):
        # ParamDefinition uses only type 36 for strings (ps.ax).
        if self.type_id == 36:
            return self.default_string
        return self.default_long if self.type_id in LONG_TYPES else self.default_int

    def accepts(self, kind):
        if kind == 1:
            return self.type_id == 36
        if kind == 2:
            return self.type_id in LONG_TYPES
        # The long getter also widens an integer node.
        return self.type_id != 36


_EMPTY = ParamType()


def decode_param(param_id, data):
    if data == b"\0":
        return _EMPTY
    reader = DefinitionBuffer(data, f"2/11/{param_id}")
    type_id = default_int = default_long = 0
    default_string = None
    members_only = True
    while True:
        opcode = reader.integer()
        if opcode == 0:
            if reader.offset != len(data):
                raise reader.error("trailing bytes")
            if type_id >= 220:  # aaj.aj length in revision 243
                raise reader.error(f"invalid parameter type {type_id}")
            return ParamType(type_id, default_int, default_long, default_string, members_only)
        if opcode == 1:
            tag = reader.integer()
            if not tag:
                raise reader.error("zero type character", reader.offset - 1)
            type_id = 36 if tag == ord("s") else 0
        elif opcode == 8:
            type_id = reader.integer()
        elif opcode == 2:
            default_int = reader.integer(I32)
        elif opcode == 4:
            members_only = False
        elif opcode == 5:
            default_string = reader.string()
        elif opcode == 7:
            default_long = reader.integer(I64)
        else:
            raise reader.error(f"unknown opcode {opcode}", reader.offset - 1)


def decode_struct(struct_id, data, definitions):
    reader = DefinitionBuffer(data, f"2/34/{struct_id}")
    values = {}
    while True:
        opcode = reader.integer()
        if opcode == 0:
            if reader.offset != len(data):
                raise reader.error("trailing bytes")
            return values
        if opcode != 249:
            raise reader.error(f"unknown opcode {opcode}", reader.offset - 1)
        reader.params(values, definitions)


def load_structs(cache):
    index = ArchiveIndex.parse(cache, 2)
    definitions = {i: decode_param(i, data)
                   for i, data in read_group_files(cache, 2, index, 11).items()}
    structs = {i: decode_struct(i, data, definitions)
               for i, data in read_group_files(cache, 2, index, 34).items()}
    return definitions, structs
