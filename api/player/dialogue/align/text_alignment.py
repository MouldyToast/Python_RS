"""Server-side dialogue wrapping using the world's cached font advances."""
from dataclasses import dataclass
from functools import cached_property

from api.cache.font_decoder import FontType


class TextAlignment:
    DIALOGUE_FONT = 497  # font.q8_full in fontmetrics.sym
    LINES_PER_PAGE = 4
    MAX_PAGE_COUNT = 2
    MAX_TOTAL_LINE_COUNT = LINES_PER_PAGE * MAX_PAGE_COUNT
    CHAT_MAX_LINE_PIXEL_WIDTH = 380
    MESBOX_MAX_LINE_PIXEL_WIDTH = 470
    LINE_SEPARATOR = "<br>"

    @dataclass(frozen=True, slots=True)
    class Page:
        text: str
        line_count: int

    def __init__(self, fonts: dict[int, FontType]):
        self._fonts = fonts

    @cached_property
    def _dialogue_font(self) -> FontType:
        return self._fonts[self.DIALOGUE_FONT]

    def generate_chat_page_list(self, text: str) -> list[Page]:
        return self.generate_page_list(text, self.CHAT_MAX_LINE_PIXEL_WIDTH, self._dialogue_font)

    def generate_mes_page_list(self, text: str) -> list[Page]:
        return self.generate_page_list(text, self.MESBOX_MAX_LINE_PIXEL_WIDTH, self._dialogue_font)

    def generate_page_list(self, text: str, line_width: int, font: FontType) -> list[Page]:
        lines = self._split_text(text, line_width, font)
        if not lines:
            raise NotImplementedError("Page list of size 0 is not implemented.")
        pages = []
        for start in range(0, len(lines), self.LINES_PER_PAGE):
            page = lines[start:start + self.LINES_PER_PAGE]
            pages.append(self.Page(self.LINE_SEPARATOR.join(page), len(page)))
        return pages

    @classmethod
    def _split_text(cls, text: str, width_per_line: int, font: FontType) -> list[str]:
        lines = []
        parts = []
        width = word_width = line_start = extra_spacing = previous = 0
        last_word = tag_start = -1

        def emit(end):
            if len(lines) == cls.MAX_TOTAL_LINE_COUNT:
                raise IndexError("Dialogue exceeds the eight-line buffer")
            lines.append("".join(parts[line_start:end]))

        for i, char in enumerate(text):
            if char == "<":
                tag_start = i
                continue
            if tag_start != -1:
                if char != ">":
                    continue
                tag = text[tag_start + 1:i]
                tag_start = -1
                if tag == "br":
                    emit(len(parts))
                    line_start = len(parts)
                    width = previous = 0
                    last_word = -1
                    continue
                parts.append(f"<{tag}>")
                if tag.startswith("img="):
                    width += 13
                    previous = 0
                glyph = {"lt": 60, "gt": 62}.get(tag, 0)
            else:
                glyph = ord(char)
                if glyph:
                    parts.append(char)
            if glyph:
                width += font.glyph_advances[32 if glyph == 160 else glyph & 255]
                if font.kerning and previous:
                    width += font.kerning[(previous << 8) | glyph]
                previous = glyph

            if char == " ":
                last_word, word_width, extra_spacing = len(parts), width, 1
            if width > width_per_line and last_word >= 0:
                emit(last_word - extra_spacing)
                line_start = last_word
                last_word = -1
                width -= word_width
                previous = 0
            if char == "-":
                last_word, word_width, extra_spacing = len(parts), width, 0

        if len(parts) > line_start:
            emit(len(parts))
        return lines

    @staticmethod
    def chat_line_height(line_count: int) -> int:
        return {2: 28, 3: 20}.get(line_count, 16)

    @staticmethod
    def mes_line_height(line_count: int) -> int:
        return {2: 31, 3: 24, 4: 17}.get(line_count, 0)
