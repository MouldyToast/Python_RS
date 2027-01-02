import logging

from api.cache.cache_store import ArchiveIndex, I32, U16, read_group_files
from api.cache.definition_reader import I64

logger = logging.getLogger("rsprox.enum_type")
CONFIG_ARCHIVE = 2
ENUM_GROUP = 8


def load_enum(cache, enum_id: int) -> dict[int, int | str]:
    index = ArchiveIndex.parse(cache, CONFIG_ARCHIVE)
    if enum_id not in index.group_file_ids.get(ENUM_GROUP, ()):
        return {}
    try:
        files = read_group_files(cache, CONFIG_ARCHIVE, index, ENUM_GROUP)
    except ValueError as error:
        logger.warning("Cannot load enum %d: %s", enum_id, error)
        return {}

    data = files.get(enum_id)
    if data is None:
        return {}
    entries = {}
    pos = 0
    while True:
        opcode = data[pos]
        pos += 1
        if opcode == 0:
            break
        if opcode in (1, 2):
            pos += 1
        elif opcode == 3:
            pos = data.index(0, pos) + 1
        elif opcode in (4, 8):
            pos += 4 if opcode == 4 else 8
        elif opcode in (5, 6, 7):
            count, = U16.unpack_from(data, pos)
            pos += 2
            for _ in range(count):
                key, = I32.unpack_from(data, pos)
                pos += 4
                if opcode == 5:
                    end = data.index(0, pos)
                    entries[key] = data[pos:end].decode("cp1252", errors="replace")
                    pos = end + 1
                else:
                    field = I64 if opcode == 7 else I32
                    entries[key], = field.unpack_from(data, pos)
                    pos += field.size
        else:
            logger.warning("Enum %d: unknown opcode %d", enum_id, opcode)
            break
    return entries
