"""Packed chat source, failure policy and isolation between live worlds."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from api.cache.cache_store import CacheStore
from net.browser_server import relay_input
from net.huffman import HuffmanCodec, load_huffman
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry


class PackedChatTests(unittest.TestCase):
    def test_missing_and_damaged_store(self):
        # Protocol 5, one named group, one unnamed file. No filesystem access.
        groups = {}
        store = SimpleNamespace(read_group=lambda a, g: groups.get((a, g)))
        with self.assertLogs("rsprox.huffman", "WARNING"):
            self.assertIsNone(load_huffman(store))
        reference = bytes.fromhex("0501 0001 0001 4afc73ad 00000000 00000001 0001 0000 00000000")
        groups[255, 10] = b"\0" + len(reference).to_bytes(4) + reference
        with self.assertLogs("rsprox.huffman", "WARNING"):
            self.assertIsNone(load_huffman(store))
        for table in (bytes(255), bytes(256), bytes([8]) * 256):
            groups[10, 1] = b"\0" + len(table).to_bytes(4) + table
            with self.assertRaisesRegex(ValueError, "Huffman"):
                load_huffman(store)
        for i in (5, 6, 21):
            changed = bytearray(groups[255, 10])
            changed[5+i] ^= 2
            with self.subTest(offset=i), self.assertRaises(ValueError):
                load_huffman(SimpleNamespace(read_group=lambda *_: bytes(changed)))

    def test_world_codec_reaches_browser_without_global_state(self):
        codec = HuffmanCodec(bytes([8]) * 256)
        enabled = PlayerInfoState(1, registry=PlayerRegistry(huffman=codec))
        disabled = PlayerInfoState(1, registry=PlayerRegistry())
        self.assertIs(enabled.huffman, codec)
        self.assertIsNone(disabled.huffman)
        self.assertIsNone(PlayerInfoState(2).huffman)

        async def chat():
            yield json.dumps(dict(type="chat", payload=dict(messageType="public", text="Hi",
                                                            chatType=0, colorId=0, effectId=0)))

        native = SimpleNamespace(message_public=AsyncMock())
        for info in disabled, enabled:
            asyncio.run(relay_input(chat(), native, SimpleNamespace(player_info_state=info), None))
        native.message_public.assert_awaited_once_with(0, 0, 0, [], b"\x02Hi")

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_packed_source_and_injected_vectors(self):
        root = Path(os.environ["OSRS_CACHE_2796"])
        with closing(CacheStore(root)) as a, closing(CacheStore(root)) as b:
            with self.assertLogs("rsprox.huffman", "WARNING"):
                missing = SimpleNamespace(read_group=lambda archive, group:
                                          a.read_group(archive, group) if archive == 255 else None)
                self.assertIsNone(load_huffman(missing))
            first = load_huffman(a)
            second = load_huffman(b)
            self.assertIsNot(first, second)
            self.assertEqual(list(a._group_cache), [(255, 10), (10, 1)])
            self.assertEqual(first.bits, second.bits)
        for codec in first, second:
            for text, wire in (("hello", "05838c70"), ("A€Ÿ", "030680006a23e4e0")):
                self.assertEqual(codec.encode(text), bytes.fromhex(wire))
                self.assertEqual(codec.decode(bytes.fromhex(wire)), text)
