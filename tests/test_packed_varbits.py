"""Packed variable ownership, including synthetic cases absent from cache 2796."""
import asyncio
from contextlib import closing
import pickle
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.parsers.dumps_loader import DumpsLoader
from engine.game.varbits import PlayerVarps, VarbitStore
from tests.fixtures import DUMPS, TEST_CACHE
from tools.cache_diff import read_dump_varbits


class PackedVarbits(unittest.TestCase):
    def test_no_partial_publication_and_retry(self):
        store = VarbitStore()
        store.defs[99] = (8, 0, 0)
        old = store.defs
        index = ArchiveIndex({}, {14: [1, 2], 16: [3, 4]})
        good = bytes.fromhex("01 0003 04 06 00")
        self.enterContext(patch.object(ArchiveIndex, "parse", return_value=index))
        read = self.enterContext(patch("engine.game.varbits.read_group_files"))
        for bad in [good[:i] for i in range(len(good))] + [
            b"\0", b"\x7f\0", good + b"\0", good[:-1] + b"\x02\0",
            bytes.fromhex("010003060400"), bytes.fromhex("010003002000"),
            bytes.fromhex("010005040600"),
        ]:
            read.return_value = {1: good, 2: bad}
            with self.subTest(data=bad), self.assertRaisesRegex(ValueError, "2/14/2"):
                store._load(None)
            self.assertIs(store.defs, old)
        for error in (ValueError, OSError, asyncio.CancelledError):
            read.side_effect = error
            with self.assertRaises(error):
                store._load(None)
            self.assertIs(store.defs, old)
        read.side_effect = None
        read.return_value = {1: good, 2: good[:-1] + bytes.fromhex("010004030500")}
        store._load(None)
        self.assertEqual(store.defs, {1: (3, 4, 6), 2: (4, 3, 5)})

    def test_signed_parent_full_width_dirty_resync_and_save(self):
        store = VarbitStore()
        store.defs = {1: (3, 0, 31), 2: (3, 31, 31), 3: (3, 4, 6)}
        store.long_varps.update((5753, 5754))
        pv = PlayerVarps(store)
        self.assertEqual(store.get_mask(1), (3, 0xffffffff, 0))
        self.assertEqual(store.get_mask(2), (3, 0x80000000, 31))
        with self.assertLogs("rsprox.varbits", "WARNING"):
            self.assertEqual(pv.get_varbit(999), 0)
            pv.set_varbit(999, 1)
        pv.resync_varbit(999)
        self.assertFalse(pv.dirty)
        pv.set_varbit(2, 1)
        self.assertEqual(pv.get_varbit(1), -2147483648)
        pv.set_varp(5753, 0x123456789abcdef0)
        pv.set_varbit(1, -1)
        self.assertEqual(pv.get_varbit(1), -1)
        pv.set_varbit(3, 9)
        self.assertEqual(pv.get_varbit(3), 1)
        self.assertEqual(pv.get_varp(3), -97)
        self.assertEqual(list(pv.dirty), [3, 5753])
        with patch("net.protocol.encode_varp", side_effect=ValueError), self.assertRaises(ValueError):
            pv.flush_changed()
        self.assertEqual(list(pv.dirty), [3, 5753])
        self.assertEqual([b.hex() for _, b, _ in pv.flush_changed()], ["1f8300", "56781234def09abc7916"])
        pv.set_varbit(3, 1)
        self.assertFalse(pv.dirty)
        pv.resync_varbit(2)
        self.assertEqual(list(pv.dirty), [3])
        with TemporaryDirectory() as root:
            repo = CharacterRepository(root)
            pv.set_varp(5754, -(1 << 62))
            repo.save("Saved", {"varps": pv.varps})
            pv.reset()
            self.assertFalse(pv.dirty)
            CharacterApplier().apply_varps(SimpleNamespace(varps=pv), repo.load("Saved"))
        self.assertNotIn(5753, pv.varps)  # transient exchange offer price
        self.assertEqual(pv.varps, {3: -97, 5754: -(1 << 62)})

    def test_symbols_are_world_local_even_on_warm_or_stale_pickle(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        symbols = root / "symbols"
        symbols.mkdir()
        (symbols / "inv.sym").write_text("0\tinv\n")
        parent = symbols / "varp.sym"
        parent.write_text("3\tbase\tint\n4\tprice\tlong\n")
        bits = symbols / "varbit.sym"
        bits.write_text("1\told\n1\talias\n")
        first, second = VarbitStore(), VarbitStore()
        first.defs[1] = (3, 4, 6)
        second.defs[1] = (3, 5, 6)
        loader = DumpsLoader(root)
        loader._load_variables(first)
        self.assertEqual(loader.resolve_var("old"), ("varbit", 1))
        self.assertEqual(loader.resolve_var("alias"), ("varbit", 1))
        self.assertEqual(first.varbit_names[1], "alias")
        self.assertIs(first.defs, loader.varbit_defs)
        path = root / ".dumps_cache.pkl"
        loader._save_cache(path)
        blob = pickle.loads(path.read_bytes())
        self.assertFalse(set(blob) & {"varbit_defs", "varp_ids", "varbit_ids", "varbit_names", "varp_names"})
        blob.update(varbit_defs={1: (99, 9, 9)}, varp_names={"stale": 0})
        path.write_bytes(pickle.dumps(blob))
        bits.write_text("1\tnew\n")
        parent.write_text("3\tbase\tint\n4\tprice\tint\n")
        other = DumpsLoader(root)
        with patch.object(other, "_load_symbols", side_effect=AssertionError):
            other.load(second)
        self.assertIs(other.varbit_defs, second.defs)
        self.assertEqual(other.varbit_names, {"new": 1})
        self.assertEqual(first.long_varps, {4})
        self.assertFalse(second.long_varps)
        self.assertEqual(first.varbit_names[1], "alias")
        for text in ("", "invalid", "2\tmissing", "1\ta\n2\ta"):
            bits.write_text(text)
            with self.assertRaises(ValueError):
                first.load_names(root)
            self.assertEqual(first.long_varps, {4})
        bits.unlink()
        with self.assertRaises(FileNotFoundError):
            other.load(second)

    @unittest.skipUnless(TEST_CACHE, "Requires cache 2796")
    def test_all_tuples_names_and_long_markers(self):
        with closing(CacheStore(TEST_CACHE)) as cache:
            store = VarbitStore(cache)
            index = ArchiveIndex.parse(cache, 2)
            varps = read_group_files(cache, 2, index, 16)
            files = read_group_files(cache, 2, index, 14)
        loader = DumpsLoader(DUMPS)
        loader._load_variables(store)
        self.assertEqual(len(files), 19926)
        self.assertEqual(store.defs, read_dump_varbits(loader))
        self.assertEqual(files, {i: bytes([1, p >> 8, p & 255, lo, hi, 0])
                                 for i, (p, lo, hi) in store.defs.items()})
        for kind, count in (("varbit", 19926), ("varp", 6274)):
            rows = [row.split("\t") for row in (DUMPS / "symbols" / f"{kind}.sym").read_text().splitlines()]
            self.assertEqual(len(rows), count)
            self.assertEqual(getattr(loader, kind + "_names"), {r[1]: int(r[0]) for r in rows})
            self.assertEqual(getattr(store, kind + "_names"), {int(r[0]): r[1] for r in rows})
        self.assertEqual(store.long_varps, {int(r[0]) for r in rows if r[2] == "long"})
        self.assertEqual(len(store.long_varps), 118)
        self.assertTrue(all(varps[i] == b"\0" for i in store.long_varps))
