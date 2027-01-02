"""Disk-independent JS5 vectors from the revision 243 layout."""

import asyncio
import bz2
from contextlib import closing
import gzip
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.cache import cache_store as js5


def raw(data):
    return pack(">Bi", 0, len(data)) + data


def table(protocol=7, flags=5):
    # Group 2, files 2 and 7. Group hashes are signed, CRCs unsigned.
    return (bytes([protocol]) + (bytes.fromhex("80000001") if protocol >= 6 else b"")
            + bytes([flags]) + bytes.fromhex("0001 0002")
            + (bytes.fromhex("fffffffd") if flags & 1 else b"")
            + bytes.fromhex("fffffff1")
            + (bytes.fromhex("00000020 00000011") if flags & 4 else b"")
            + bytes.fromhex("00010002 0002 0002 0005")
            + (bytes.fromhex("00000000 fffffffe") if flags & 1 else b""))


def parse(data, crc=False):
    store = SimpleNamespace(read_group=lambda *_: raw(data))
    return js5.ArchiveIndex.parse(store, 2, include_crcs=crc)


class ReferenceTests(unittest.TestCase):
    def test_layout_and_crc_projection(self):
        for protocol in (5, 6, 7):
            for flags in (0, 1, 4, 5, 0x20, 0xf5):
                for crc in (True, False):
                    with self.subTest(protocol=protocol, flags=flags, crc=crc):
                        index = parse(table(protocol, flags), crc)
                        self.assertEqual(index.group_file_ids, {2: [2, 7]})
                        self.assertEqual(index.name_to_group, {-3: 2} if flags & 1 else {})
                        self.assertEqual(index.group_crcs, {2: 0xfffffff1} if crc else {})

    def test_duplicate_name_uses_first_group(self):
        data = bytes.fromhex("0501 0002 0002 0005 00000007 00000007") + bytes(16)
        data += bytes.fromhex("0001 0001 0000 0000") + bytes(8)
        index = parse(data)
        self.assertEqual(index.name_to_group, {7: 2})
        self.assertEqual(index.group_file_ids, {2: [0], 7: [0]})

    def test_structural_failures_never_return_partial_tables(self):
        for protocol in (5, 6, 7):
            data = table(protocol)
            for damaged in [data[:cut] for cut in range(1, len(data))] + [
                data + b"x", table(protocol, 2), table(protocol, 8),
                table(protocol, 2) + bytes(64), table(4), table(8),
                table(protocol, 0)[:-2] + bytes(2),
                bytes.fromhex("0500 0002 0002 0000") + bytes(20),
                table(7, 0)[:-4] + bytes.fromhex("ffffffff 0001"),
                bytes.fromhex("070000000000 ffffffff"),
            ]:
                with self.subTest(data=damaged.hex()), self.assertRaisesRegex(ValueError, "255/2"):
                    parse(damaged)

    def store(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "main_file_cache.dat2").touch()
        return self.enterContext(closing(js5.CacheStore(root)))

    def test_startup_reuse_is_private_and_scoped_to_one_store(self):
        a, b = self.store(), self.store()
        a._group_cache[255, 2] = raw(table())
        b._group_cache[255, 2] = raw(table(flags=0))
        with patch.object(js5, "decompress", wraps=js5.decompress) as inflate:
            with a.startup_config(), b.startup_config():
                result = js5.ArchiveIndex.parse(a, 2)
                self.assertFalse(result.group_crcs)
                result.group_file_ids[2].clear()
                result.name_to_group.clear()
                self.assertFalse(js5.ArchiveIndex.parse(b, 2).name_to_group)
                other = js5.ArchiveIndex.parse(a, 2, include_crcs=True)
                self.assertEqual(other.name_to_group, {-3: 2})
                self.assertEqual(other.group_file_ids, {2: [2, 7]})
                self.assertEqual(other.group_crcs, {2: 0xfffffff1})
                other.group_crcs.clear()
                self.assertFalse(js5.ArchiveIndex.parse(a, 2).group_crcs)
                self.assertEqual(js5.ArchiveIndex.parse(a, 2, include_crcs=True).group_crcs,
                                 {2: 0xfffffff1})
                self.assertEqual(inflate.call_count, 2)
            js5.ArchiveIndex.parse(a, 2)
            self.assertEqual(inflate.call_count, 3)

    def test_retry_and_unwind(self):
        store = self.store()
        with self.assertRaises(asyncio.CancelledError), store.startup_config():
            self.assertFalse(js5.ArchiveIndex.parse(store, 2).group_file_ids)
            with patch.object(store, "read_group", return_value=raw(table(4))), self.assertRaises(ValueError):
                js5.ArchiveIndex.parse(store, 2)
            store._group_cache[255, 2] = raw(table())
            self.assertTrue(js5.ArchiveIndex.parse(store, 2).group_file_ids)
            raise asyncio.CancelledError
        self.assertIsNone(store._startup_config)
        store.close()
        self.assertTrue(js5.ArchiveIndex.parse(store, 2).group_file_ids)


class ContainerTests(unittest.TestCase):
    def test_container_and_version_share_bounds_and_codecs(self):
        for protocol in (5, 6, 7):
            data = table(protocol)
            version = 0 if protocol == 5 else -2147483647
            for kind, body in ((0, data), (1, bz2.compress(data, 1)[4:]), (2, gzip.compress(data))):
                container = pack(">Bi", kind, len(body)) + (pack(">i", len(data)) if kind else b"") + body
                for suffix in (b"", b"\0\1"):
                    self.assertEqual(js5.container_size(container + suffix), len(container))
                    self.assertEqual(js5.decompress(container + suffix), data)
                    self.assertEqual(js5.CacheStore._extract_index_version(container + suffix), version)
                for cut in range(len(container)):
                    with self.subTest(kind=kind, cut=cut):
                        self.assertIsNone(js5.decompress(container[:cut]))
                        self.assertEqual(js5.CacheStore._extract_index_version(container[:cut]), 0)
                if kind:
                    for length in (-1, len(data)-1, len(data)+1):
                        self.assertIsNone(js5.decompress(container[:5] + pack(">i", length) + body))
                    for bad in (body[:-1], body + b"!", body + body):
                        self.assertIsNone(js5.decompress(pack(">Bii", kind, len(bad), len(data)) + bad))
        for bad in (b"\0" + bytes.fromhex("ffffffff"), bytes.fromhex("00000000066162"),
                    bytes.fromhex("030000000000000000"), raw(b"x") + b"!"):
            self.assertIsNone(js5.decompress(bad))
        self.assertEqual(js5.decompress(raw(b"")), b"")
        self.assertEqual(js5.CacheStore._extract_index_version(raw(table(8))), 0)

    def test_stripe_order_empty_files_and_signed_deltas(self):
        split = js5.split_group_files
        self.assertEqual(split(b"", [7]), {7: b""})
        self.assertEqual(split(b"raw", [7]), {7: b"raw"})
        self.assertEqual(split(bytes(8) + b"\1", [2, 7]), {2: b"", 7: b""})
        payload = b"abCdefGH" + pack(">iiiiB", 2, -1, 3, -1, 2)
        self.assertEqual(list(split(payload, [2, 7]).items()), [(2, b"abdef"), (7, b"CGH")])
        self.assertEqual(split(payload, [2, 2]), {})

    def test_invalid_stripes_do_not_publish_files(self):
        index = js5.ArchiveIndex({}, {3: [2, 7]})
        for bad in (b"", b"\0", b"x\1", b"xy" + pack(">iiB", 1, -2, 1),
                    b"xy" + pack(">iiB", 1, 1, 1), b"xyz" + pack(">iiB", 1, 0, 1),
                    b"a" + pack(">iiiiB", 1, -2, 1, -1, 2)):
            with self.subTest(data=bad):
                self.assertEqual(js5.split_group_files(bad, [2, 7]), {})
                cache = SimpleNamespace(read_group=lambda *_: raw(bad))
                with self.assertRaisesRegex(ValueError, "archive 2 group 3"):
                    js5.read_group_files(cache, 2, index, 3)
