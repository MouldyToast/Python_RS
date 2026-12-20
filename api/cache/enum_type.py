import logging
import struct

from api.cache.cache_store import ArchiveIndex, read_group_files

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

    data = files.get(enum_id, b"")
    entries = {}
    pos = 0
    while pos < len(data):
        opcode = data[pos]
        pos += 1
        if opcode == 0:
            break
        if opcode in (1, 2):
            pos += 1
        elif opcode == 3:
            pos = data.index(0, pos) + 1
        elif opcode == 4:
            pos += 4
        elif opcode in (5, 6):
            count, = struct.unpack_from(">H", data, pos)
            pos += 2
            for _ in range(count):
                key, = struct.unpack_from(">i", data, pos)
                pos += 4
                if opcode == 5:
                    end = data.index(0, pos)
                    entries[key] = data[pos:end].decode("cp1252", errors="replace")
                    pos = end + 1
                else:
                    entries[key], = struct.unpack_from(">i", data, pos)
                    pos += 4
        else:
            logger.warning("Enum %d: unknown opcode %d", enum_id, opcode)
            break
    return entries
