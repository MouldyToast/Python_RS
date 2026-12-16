from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless

from api.cache.cache_store import CacheStore
from api.cache.font_decoder import FontDecoder, FontType
from api.player.dialogue.align.text_alignment import TextAlignment
from api.player.dialogue.dialogue_module import DialogueModule
from engine.module.injector import Injector
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_module_loader import PluginModuleLoader
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


def alignment(fonts):
    graph = Injector()
    graph.bind_instance(dict[int, FontType], fonts)
    module, = PluginModuleLoader.load(PluginClasspathScan("api.player.dialogue"))
    assert isinstance(module, DialogueModule)
    module.bind(graph)
    graph.validate()
    return graph.get(TextAlignment)


class TextAlignmentTests(TestCase):
    def setUp(self):
        self.font = FontType(497, bytes([1]) * 256, 15)
        self.align = alignment({497: self.font})

    def wrap(self, text, width):
        return self.align.generate_page_list(text, width, self.font)

    def test_overflow_breaks_after_hyphens_and_drops_only_breaking_spaces(self):
        self.assertEqual(self.wrap("abc def", 7), [TextAlignment.Page("abc def", 1)])
        self.assertEqual(self.wrap("abc def", 6), [TextAlignment.Page("abc<br>def", 2)])
        self.assertEqual(self.wrap("ab-cd", 3), [TextAlignment.Page("ab-<br>cd", 2)])
        self.assertEqual(self.wrap("abcde", 1), [TextAlignment.Page("abcde", 1)])
        self.assertEqual(self.wrap("a\xa0b c", 3), [TextAlignment.Page("a\xa0b<br>c", 2)])

    def test_tags_and_image_width_preserve_markup(self):
        text = "<col=ff00ff>a</col> <lt><gt>"
        self.assertEqual(self.wrap(text, 4), [TextAlignment.Page(text, 1)])
        self.assertEqual(self.wrap(text, 3), [TextAlignment.Page(text.replace(" ", "<br>"), 2)])
        self.assertEqual(self.wrap("a <img=7>", 14), [TextAlignment.Page("a<br><img=7>", 2)])
        self.assertEqual(self.wrap("a <img=7>", 15), [TextAlignment.Page("a <img=7>", 1)])
        self.assertEqual(self.wrap("a<br><br>b<br>", 2), [TextAlignment.Page("a<br><br>b", 3)])

    def test_two_page_limit_and_line_heights(self):
        text = "1<br>2<br>3<br>4<br>5<br>6<br>7<br>8"
        self.assertEqual(self.align.generate_mes_page_list(text), [
            TextAlignment.Page("1<br>2<br>3<br>4", 4), TextAlignment.Page("5<br>6<br>7<br>8", 4)])
        with self.assertRaises(IndexError):
            self.align.generate_chat_page_list(text + "<br>9")
        with self.assertRaises(NotImplementedError):
            self.align.generate_chat_page_list("")
        self.assertEqual([self.align.chat_line_height(i) for i in range(1, 5)], [16, 28, 20, 16])
        self.assertEqual([self.align.mes_line_height(i) for i in range(1, 5)], [0, 31, 24, 17])

    def test_signed_pair_adjustment_and_reset_at_explicit_break(self):
        pairs = [0] * 65536
        pairs[ord("A") << 8 | ord("V")] = -1
        self.font = FontType(497, bytes([1]) * 256, 15, tuple(pairs))
        self.assertEqual(self.wrap("a AV", 3), [TextAlignment.Page("a AV", 1)])
        self.assertEqual(self.wrap("A<br>V xy", 3), [TextAlignment.Page("A<br>V<br>xy", 3)])

    def test_font_is_lazy_and_local_to_the_provider_world(self):
        fonts = {}
        other = alignment(fonts)
        with self.assertRaises(KeyError):
            other.generate_mes_page_list("hello")
        fonts[497] = FontType(497, bytes([10]) * 256, 15)
        text = "a " * 19 + "b"
        self.assertEqual(other.generate_chat_page_list(text)[0].line_count, 2)
        self.assertEqual(self.align.generate_chat_page_list(text)[0].line_count, 1)
        fonts.clear()
        self.assertEqual(other.generate_mes_page_list(text)[0].line_count, 1)

    def test_invalid_font_records_fail_without_fallback(self):
        sprites = bytes(256 + 7 + 8 * 256 - 2) + b"\x01\x00"
        for invalid in (sprites[:-1], sprites[1:], b"\x02" + sprites[1:]):
            with self.assertRaises(ValueError):
                FontDecoder.decode(497, invalid, bytes(257))
        for length in (0, 256, 258):
            with self.assertRaisesRegex(ValueError, "metrics"):
                FontDecoder.decode(497, sprites, bytes(length))

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_q8_full_through_cache_and_discovered_game_module(self):
        cache = CacheStore(Path(TEST_CACHE))
        self.addCleanup(cache.close)
        graph = GameServerModule.create_injector(
            SimpleNamespace(), PluginClasspathScan("api.player.dialogue"), cache=cache)
        align = graph.get(TextAlignment)
        self.assertIs(graph.get(TextAlignment), align)
        font = graph.get(dict[int, FontType])[497]
        self.assertEqual((font.ascent, font.glyph_advances[87], font.glyph_advances[32]), (15, 16, 7))
        text = "W" * 23 + " W"
        self.assertEqual(align.generate_chat_page_list(text), [TextAlignment.Page("W" * 23 + "<br>W", 2)])
        self.assertEqual(align.generate_mes_page_list(text), [TextAlignment.Page(text, 1)])
        self.assertEqual(align.generate_page_list("W\xa0W W", 38, font),
                         [TextAlignment.Page("W\xa0W<br>W", 2)])
