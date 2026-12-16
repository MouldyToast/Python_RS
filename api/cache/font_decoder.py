"""Server dialogue metrics for revision 243, cache 2796."""
from dataclasses import dataclass
import struct

from api.cache.cache_store import ArchiveIndex, CacheStore, decompress, split_group_files


@dataclass(frozen=True, slots=True)
class FontType:
    id: int
    glyph_advances: bytes
    ascent: int
    kerning: tuple[int, ...] = ()


class FontDecoder:
    SPRITES = 8
    FONTS = 13

    def __init__(self, cache: CacheStore):
        self._cache = cache

    def _file(self, archive: int, group: int, index: ArchiveIndex) -> bytes | None:
        ids = index.group_file_ids.get(group, ())
        if 0 not in ids:
            return None
        raw = self._cache.read_group(archive, group)
        if raw is None:
            return None
        data = decompress(raw)
        if not data:
            raise ValueError(f"Unreadable font group {archive}/{group}")
        return split_group_files(data, ids).get(0)

    def load_all_fonts(self) -> dict[int, FontType]:
        sprites = ArchiveIndex.parse(self._cache, self.SPRITES)
        metrics = ArchiveIndex.parse(self._cache, self.FONTS)
        fonts = {}
        for group in metrics.group_file_ids:
            glyphs = self._file(self.SPRITES, group, sprites)
            if glyphs is None:
                continue
            data = self._file(self.FONTS, group, metrics)
            if data is not None:
                fonts[group] = self.decode(group, glyphs, data)
        return fonts

    @staticmethod
    def decode(group: int, glyphs: bytes, data: bytes) -> FontType:
        # All 25 font groups in 2796 have 256 glyphs and compact, unkerned metrics.
        count = int.from_bytes(glyphs[-2:], "big")
        header = len(glyphs) - 7 - count * 8
        if count != 256 or header < 0:
            raise ValueError(f"Invalid font sprites for {group}")
        # SpriteData stores offsets, dimensions and palette after the pixel streams.
        palette = header - glyphs[header + 4] * 3
        dimensions = struct.unpack_from(">512H", glyphs, header + 5 + 4 * count)
        pos = 0
        for width, height in zip(dimensions[:count], dimensions[count:]):
            if pos >= palette or glyphs[pos] not in (0, 1):
                raise ValueError(f"Invalid font sprite encoding for {group}")
            pos += 1 + width * height
        if pos != palette:
            raise ValueError(f"Invalid font sprite size for {group}")
        if len(data) != 257:
            raise ValueError(f"Invalid font metrics for {group}")
        return FontType(group, data[:256], data[256])
