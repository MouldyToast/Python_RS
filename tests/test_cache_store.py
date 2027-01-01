"""Disk fixtures independent of the production header decoder."""
import asyncio
import hashlib
import unittest
import zlib
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, call, patch

from api.cache.cache_store import CacheStore
from game_server import OsrsServer
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


def entry(length, sector):
    return length.to_bytes(3) + sector.to_bytes(3)


def header(group, ordinal=0, link=0, archive=2):
    return (group.to_bytes(4 if group > 65535 else 2) + ordinal.to_bytes(2)
            + link.to_bytes(3) + bytes([archive]))


class DiskTests(unittest.TestCase):
    def store(self, group, slot, sectors, archive=2):
        root = Path(self.enterContext(TemporaryDirectory()))
        with (root / f"main_file_cache.idx{archive}").open("wb") as index:
            index.seek(group * 6)
            index.write(slot)
        (root / "main_file_cache.dat2").write_bytes(bytes(520) + sectors)
        return self.enterContext(closing(CacheStore(root)))

    def check(self, group, slot, sectors, expected=None):
        with self.subTest(group=group, slot=slot, prefix=sectors[:10], size=len(sectors)):
            cache = self.store(group, slot, sectors)
            for _ in range(2):
                self.assertEqual(cache.read_group(2, group), expected)
            self.assertEqual(cache.group_cache_hits, int(bool(expected)))
            self.assertEqual(cache.group_cache_misses, 2 - int(bool(expected)))
            self.assertEqual(cache._group_cache_bytes, len(expected or b""))
            self.assertEqual(cache._group_cache, {(2, group): expected} if expected else {})
            cache.close()
            self.assertTrue(cache._dat_file.closed)
            self.assertTrue(all(f.closed for f in cache._idx_files.values()))

    def test_sector_boundaries_and_empty_slots(self):
        for group in (65535, 65536):
            raw = header(group) + b"abc"
            padded = raw.ljust(520, b"\0")
            for length in range(6):
                self.check(group, entry(3, 1)[:length], padded)
            for slot in (entry(0, 0), entry(3, 0), entry(3, 3), entry(0, 3)):
                self.check(group, slot, padded)
            self.check(group, entry(0, 1), padded, b"")
            for body in (raw, padded, header(group, link=1) + b"abc"):
                self.check(group, entry(3, 1), body, b"abc")
            for length in range(len(raw)):
                self.check(group, entry(3, 1), raw[:length])

    def test_all_headers_checked_even_on_final_sector(self):
        for group in (65535, 65536):
            for offset in (0, 1):
                first = header(group, link=2).ljust(520, b"x") if offset else b""
                size = len(first) - offset * len(header(group)) + 3
                for field in (0, 1, 2, 3):
                    fields = [group, offset, 0, 2]
                    fields[field] = [group ^ 1, offset + 1, 99, 3][field]
                    bad = header(*fields).ljust(520, b"y")
                    self.check(group, entry(size, 1), first + bad)

    def test_fragmentation_cycles_early_end_and_short_last_sector(self):
        for group in (65535, 65536):
            data = b"x" * (520 - len(header(group)))
            slot = entry(len(data) + 3, 1)
            for link in (0, 1, 2, 3):
                self.check(group, slot, header(group, link=link) + data)
            first = header(group, link=2) + data
            last = header(group, 1) + b"abc"
            self.check(group, slot, first + last, data + b"abc")
            self.check(group, slot, first + last[:-1])
            self.check(group, entry(len(data), 1), first, data)
            self.check(group, entry(len(data) + 3, 2),
                       last.ljust(520, b"\0") + header(group, link=1) + data, data + b"abc")
            self.check(group, entry(2 * len(data) + 1, 1), first + header(group, 1, 1) + data)

    def test_disk_size_limits(self):
        for archive, limit in ((2, 1_000_000), (255, 750_000)):
            blocks = bytearray()
            for ordinal, start in enumerate(range(0, limit + 1, 512)):
                blocks.extend(header(1, ordinal, ordinal + 2 if start + 512 < limit else 0, archive))
                blocks.extend(bytes(512))
            for size in (limit, limit + 1):
                cache = self.store(1, entry(size, 1), blocks, archive)
                result = cache.read_group(archive, 1)
                self.assertEqual(result, bytes(limit) if size == limit else None)

    def test_lazy_handles_admission_and_close(self):
        for budget in (0, 2, 3):
            cache = self.store(1, entry(3, 1) + entry(1, 2),
                               (header(1) + b"abc").ljust(520, b"\0") + header(2) + b"d")
            cache.group_cache_budget = budget
            self.assertFalse(cache._idx_files)
            self.assertIsNone(cache.read_group(3, 1))
            self.assertIsNone(cache.read_group(2, 0))
            data = cache.read_group(2, 1)
            self.assertIs(type(data), bytes)
            self.assertEqual(data, b"abc")
            self.assertEqual(cache.read_group(2, 2), b"d")
            self.assertEqual(cache._group_cache_bytes, {0: 0, 2: 1, 3: 3}[budget])
            self.assertEqual(list(cache._idx_files), [2])
            cache.close()
            cache.close()
            if budget == 3:
                self.assertIs(cache.read_group(2, 1), data)
            with self.assertRaises(ValueError):
                cache.read_group(4, 1)

    def test_invalid_ids_do_not_open_indexes(self):
        cache = self.store(1, entry(3, 1), header(1) + b"abc")
        for key in ((-1, 1), (256, 1), (2, -1), (2, 1 << 32)):
            self.assertIsNone(cache.read_group(*key))
        self.assertFalse(cache._idx_files)

    def test_read_lengths_seeks_and_cache_hits(self):
        for group in (65535, 65536):
            data = bytes(520 - len(header(group)))
            blocks = header(group, link=2) + data + header(group, 1) + b"abc"
            cache = self.store(group, entry(len(data) + 3, 1), blocks)
            with patch.object(cache, "_dat_file", wraps=cache._dat_file, closed=False) as source:
                for _ in range(2):
                    self.assertEqual(cache.read_group(2, group), data + b"abc")
                source.seek.assert_called_once_with(520)
                self.assertEqual(source.read.call_args_list, [call(520), call(len(header(group)) + 3)])

    def test_zero_length_reference_has_no_master_entry_data(self):
        cache = self.store(0, entry(0, 1), bytes(520), archive=255)
        self.assertEqual(cache.build_master_index(), bytes.fromhex("00 00000008") + bytes(8))
        self.assertEqual(cache.read_group(255, 0), b"")

    def test_one_close_failure_does_not_strand_other_handles(self):
        cache = self.store(1, entry(3, 1), header(1) + b"abc")
        self.assertEqual(cache.read_group(2, 1), b"abc")
        with patch.object(cache._dat_file, "close", side_effect=OSError("close failed")):
            with self.assertRaises(OSError):
                cache.close()
        self.assertTrue(cache._idx_files[2].closed)

    def test_io_error_does_not_admit_a_prefix(self):
        cache = self.store(1, entry(513, 1), header(1, link=2) + bytes(512) + header(1, 1) + b"z")
        reads = [header(1, link=2) + bytes(512), OSError("disk failure")]
        with patch.object(cache._dat_file, "read", side_effect=reads):
            with self.assertRaisesRegex(OSError, "disk failure"):
                cache.read_group(2, 1)
        self.assertFalse(cache._group_cache)
        self.assertEqual(cache.read_group(2, 1), bytes(512) + b"z")


class ServerDiskTests(unittest.IsolatedAsyncioTestCase):
    def server(self, root):
        with patch("game_server.GameServer") as game, patch("game_server.get_modulus_hex", return_value="1"):
            game.return_value.configure_mock(bots=[], start_tick_loop=AsyncMock(), stop_tick_loop=AsyncMock())
            server = OsrsServer(root, "127.0.0.1", 0, rsa_key=object())
        self.addAsyncCleanup(server.stop)
        return server

    async def test_failed_bind_and_interrupted_tick_start_close_store(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "main_file_cache.dat2").touch()
        server = self.server(root)
        with patch("asyncio.start_server", side_effect=OSError("bind")), self.assertRaises(OSError):
            await server.start()
        self.assertTrue(server.cache._dat_file.closed)
        server = self.server(root)
        server.game.start_tick_loop.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await server.start()
        self.assertFalse(server._server.is_serving())
        self.assertTrue(server.cache._dat_file.closed)

    async def test_interrupted_stop_drains_handlers_and_closes_store(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "main_file_cache.dat2").touch()
        server = self.server(root)
        await server.start()
        reader, writer = await asyncio.open_connection("127.0.0.1", server._server.sockets[0].getsockname()[1])
        self.addCleanup(writer.close)
        writer.write(b"\x0f" + (243).to_bytes(4) + bytes(16))
        self.assertEqual(await reader.readexactly(1), b"\0")
        server.game.stop_tick_loop.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await server.stop()
        self.assertTrue(server.cache._dat_file.closed)
        self.assertFalse(server._handlers)
        self.assertEqual(await asyncio.wait_for(reader.read(), 2), b"")
        server.game.logout_process.shutdown.assert_called_once()

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    async def test_last_partial_sector_and_adjacent_native_frames(self):
        server = self.server(TEST_CACHE)
        await server.start()
        reader, writer = await asyncio.open_connection("127.0.0.1", server._server.sockets[0].getsockname()[1])
        self.addCleanup(writer.close)
        writer.write(b"\x0f" + (243).to_bytes(4) + bytes(16) + bytes.fromhex("0118000013 0102000005"))
        self.assertEqual(await reader.readexactly(1), b"\0")
        frame = await asyncio.wait_for(reader.readexactly(274), 3)
        self.assertEqual(hashlib.sha256(frame).hexdigest(),
                         "29707d3eca7a888e91cd0c2fbc689ff9c9af77e81a68716fbff371f5ef861542")
        raw = server.cache.read_group(24, 19)
        self.assertEqual(raw, frame[4:] + b"\0\1")
        self.assertEqual(zlib.crc32(raw[:-2]), 0xffa04e2a)
        rest = await asyncio.wait_for(reader.readexactly(796), 3)
        self.assertEqual(rest[:4], bytes.fromhex("02000005"))
        writer.write(bytes.fromhex("01ff0000ff"))
        master = await asyncio.wait_for(reader.readexactly(209), 3)
        self.assertEqual(master[:4], bytes.fromhex("ff0000ff"))
        self.assertEqual(hashlib.sha256(master[4:]).hexdigest(),
                         "dec93009064e0c02ec766690261fb014ba4259202b085b9fee81b85efdd39375")
