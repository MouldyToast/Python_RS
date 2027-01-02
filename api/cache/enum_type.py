"""Revision 243 EnumComposition (2/8). Keep entry order separate from map policy."""

from dataclasses import dataclass
import logging
import struct

from api.cache.cache_store import ArchiveIndex, I32, U16, read_group_files
from api.cache.definition_reader import I64
from api.cache.text import read_string

logger = logging.getLogger("rsprox.enum_type")
CONFIG_ARCHIVE = 2
ENUM_GROUP = 8
_INT_PAIR = struct.Struct(">ii")
_LONG_PAIR = struct.Struct(">iq")


@dataclass(frozen=True, slots=True)
class EnumType:
    key_type: int = 0
    value_type: int = 0
    default_string: str = "null"
    default_int: int = 0
    default_long: int = 0
    entries: tuple[tuple[int, int | str], ...] = ()

    def lookup(self, key: int) -> int | str:
        """Client lookup takes the first matching key, even in an unsorted list."""
        for candidate, value in self.entries:
            if candidate == key:
                return value
        if self.value_type == ord("s"):
            return self.default_string
        return self.default_long if self.value_type == 207 else self.default_int


_EMPTY = EnumType()


def decode_enum(enum_id: int, data: bytes) -> EnumType:
    if data == b"\0":
        return _EMPTY
    key_type = value_type = default_int = default_long = 0
    default_string = "null"
    entries = ()
    pos = 0
    while True:
        opcode = data[pos]
        pos += 1
        if opcode == 0:
            if pos != len(data):
                raise ValueError(f"2/8/{enum_id} at byte {pos}: trailing bytes")
            return EnumType(key_type, value_type, default_string, default_int, default_long, entries)
        if opcode == 1:
            key_type = data[pos]
            pos += 1
        elif opcode == 2:
            value_type = data[pos]
            pos += 1
        elif opcode == 3:
            default_string, pos = read_string(data, pos)
        elif opcode == 4:
            default_int, = I32.unpack_from(data, pos)
            pos += I32.size
        elif opcode == 8:
            default_long, = I64.unpack_from(data, pos)
            pos += I64.size
        elif opcode in (5, 6, 7):
            count, = U16.unpack_from(data, pos)
            pos += U16.size
            if opcode == 5:
                strings = []
                for _ in range(count):
                    key, = I32.unpack_from(data, pos)
                    value, pos = read_string(data, pos + I32.size)
                    strings.append((key, value))
                entries = tuple(strings)
            else:
                pair = _LONG_PAIR if opcode == 7 else _INT_PAIR
                end = pos + pair.size * count
                if end > len(data):
                    raise IndexError(f"2/8/{enum_id} at byte {pos}: truncated pairs")
                entries = tuple(pair.iter_unpack(data[pos:end]))
                pos = end
        else:
            raise ValueError(f"2/8/{enum_id} at byte {pos - 1}: unknown opcode {opcode}")


def load_enums(cache):
    index = ArchiveIndex.parse(cache, CONFIG_ARCHIVE)
    files = read_group_files(cache, CONFIG_ARCHIVE, index, ENUM_GROUP)
    definitions = {}
    for enum_id, data in files.items():
        try:
            definitions[enum_id] = decode_enum(enum_id, data)
        except (IndexError, struct.error, ValueError) as error:
            raise ValueError(f"Invalid enum 2/8/{enum_id}: {error}") from error
    return definitions


def load_enum(cache, enum_id: int) -> dict[int, int | str]:
    """Standalone explicit server map. Repeated keys keep their last value."""
    index = ArchiveIndex.parse(cache, CONFIG_ARCHIVE)
    if enum_id not in index.group_file_ids.get(ENUM_GROUP, ()):
        return {}
    try:
        files = read_group_files(cache, CONFIG_ARCHIVE, index, ENUM_GROUP)
    except ValueError as error:
        logger.warning("Cannot load enum %d: %s", enum_id, error)
        return {}
    data = files.get(enum_id)
    return {} if data is None else dict(decode_enum(enum_id, data).entries)
