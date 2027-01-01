"""World-entity definition reader for the server's JS5 configuration archive.

Field widths and defaults follow the existing browser WorldEntityType decoder
(Python_RS 9da965ca). This module owns metadata only: scene layout, collision,
and movement rules remain the responsibility of their respective consumers.
"""

import struct
from dataclasses import dataclass
from types import MappingProxyType

from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files, read_smart2or4

CONFIG_ARCHIVE = 2
WORLD_ENTITY_GROUP = 72


@dataclass(frozen=True)
class WorldEntityType:
    id: int
    base_plane: int = 0
    base_x_offset: int = 0
    base_y_offset: int = 0
    bounds_x: int = 0
    bounds_y: int = 0
    bounds_width: int = 0
    bounds_height: int = 0
    name: str = "null"
    is_interactable: bool = False
    actions: tuple[str | None, ...] = (None,) * 5
    idle_animation_id: int = -1
    sprite_id: int = -1
    scene_tint_hsl: int = 39188


class _Buffer:
    def __init__(self, file_id: int, data: bytes):
        self.file_id = file_id
        self.data = data
        self.offset = 0

    def error(self, message: str, offset: int | None = None) -> ValueError:
        return ValueError(f"World entity {self.file_id} at byte "
                          f"{self.offset if offset is None else offset}: {message}")

    def integer(self, size: int = 1, *, signed: bool = False) -> int:
        end = self.offset + size
        if end > len(self.data):
            raise self.error("unexpected end of file")
        value = int.from_bytes(self.data[self.offset:end], "big", signed=signed)
        self.offset = end
        return value

    def string(self) -> str:
        end = self.data.find(b"\x00", self.offset)
        if end == -1:
            raise self.error("unterminated string")
        # The corresponding browser reader maps each byte directly to a character.
        value = self.data[self.offset:end].decode("latin-1")
        self.offset = end + 1
        return value

    def big_smart(self) -> int:
        try:
            value, self.offset = read_smart2or4(self.data, self.offset, nullable=True)
        except (IndexError, struct.error) as error:
            raise self.error("unexpected end of file") from error
        return value


# opcode -> (property, byte width, signed)
_INTEGER_FIELDS = {
    2: ("base_plane", 1, False),
    4: ("base_x_offset", 2, True),
    5: ("base_y_offset", 2, True),
    6: ("bounds_x", 2, True),
    7: ("bounds_y", 2, True),
    8: ("bounds_width", 2, False),
    9: ("bounds_height", 2, False),
    25: ("idle_animation_id", 2, False),
    27: ("scene_tint_hsl", 2, False),
}


def load_world_entity_type(file_id: int, data: bytes) -> WorldEntityType:
    buffer = _Buffer(file_id, data)
    fields = {}
    actions = [None] * 5
    while opcode := buffer.integer():
        if opcode in _INTEGER_FIELDS:
            name, width, signed = _INTEGER_FIELDS[opcode]
            fields[name] = buffer.integer(width, signed=signed)
        elif opcode == 12:
            fields["name"] = buffer.string()
        elif opcode == 14:
            fields["is_interactable"] = True
        elif 15 <= opcode <= 19:
            action = buffer.string()
            actions[opcode - 15] = None if action.lower() == "hidden" else action
            fields["is_interactable"] = True
        elif opcode == 26:
            fields["sprite_id"] = buffer.big_smart()
        elif opcode in (20, 23, 24):
            # Widths are known, but the browser does not expose their meanings.
            buffer.integer(2 if opcode == 20 else 1)
        else:
            raise buffer.error(f"unknown opcode {opcode}", buffer.offset - 1)
    return WorldEntityType(file_id, actions=tuple(actions), **fields)


class WorldEntityRepository:
    def __init__(self, cache: CacheStore):
        try:
            index = ArchiveIndex.parse(cache, CONFIG_ARCHIVE)
            files = read_group_files(cache, CONFIG_ARCHIVE, index, WORLD_ENTITY_GROUP)
            if files.keys() != set(index.group_file_ids[WORLD_ENTITY_GROUP]):
                raise ValueError("world entity group returned incomplete files")
            definitions = {file_id: load_world_entity_type(file_id, data)
                           for file_id, data in files.items()}
        except ValueError as error:
            raise ValueError(f"Cache {cache.cache_dir}: {error}") from error
        self.types = MappingProxyType(definitions)

    def get(self, file_id: int) -> WorldEntityType | None:
        return self.types.get(file_id)
