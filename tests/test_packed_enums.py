"""Independent enum wire controls and server consumers for 2/8."""

import asyncio
from contextlib import closing
from pathlib import Path
import pickle
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.enum_type import decode_enum
from api.parsers.dumps_loader import DumpsLoader
from content.interfaces.tournament_supplies import tournament_supplies as supplies
from tests.fixtures import DUMPS, TEST_CACHE, dump_enums


class PackedEnums(unittest.TestCase):
    def test_first_match_explicit_map_and_defaults(self):
        empty = decode_enum(0, b"\0")
        self.assertEqual((empty.key_type, empty.value_type, empty.default_string,
                          empty.default_long, empty.lookup(-1)), (0, 0, "null", 0, 0))
        for tag, default, payload, fallback, first, last in [
            ("69", "04 80000000", "06 0002 ffffffff 00000000 ffffffff 00000008", -2**31, 0, 8),
            ("73", "03 808100", "05 0002 ffffffff 00 ffffffff 4100", "€?", "", "A"),
            ("cf", "08 ffffffffffffffff",
             "07 0002 ffffffff 8000000000000000 ffffffff 7fffffffffffffff", -1, -2**63, 2**63-1),
        ]:
            data = bytes.fromhex("01 d0 02 " + tag + default + payload + "00")
            enum = decode_enum(7, data)
            self.assertEqual((enum.key_type, enum.value_type), (208, int(tag, 16)))
            self.assertEqual(enum.entries, ((-1, first), (-1, last)))
            self.assertEqual((enum.lookup(-1), enum.lookup(1), dict(enum.entries)[-1]),
                             (first, fallback, last))
            for cut in range(len(data)):
                with self.assertRaises((IndexError, struct.error, ValueError)):
                    decode_enum(7, data[:cut])
            for bad in (data + b"\0", data[:-1] + b"\x09\0"):
                with self.assertRaisesRegex(ValueError, "2/8/7"):
                    decode_enum(7, bad)

    def test_failure_retry_aliases_and_stale_pickle(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "symbols").mkdir()
        path = root / "symbols/enum.sym"
        path.write_text("0\tzero\n0\talias\n")
        loader = DumpsLoader(root)
        self.enterContext(patch.object(ArchiveIndex, "parse", return_value=ArchiveIndex({}, {})))
        read = self.enterContext(patch("api.cache.enum_type.read_group_files"))
        read.return_value = {0: b"\0"}
        loader._load_enums(None)
        self.assertEqual(loader.resolve_enum("zero"), 0)
        self.assertEqual(loader.resolve_enum(0), 0)
        self.assertEqual(loader.enum_ids, {0: "alias"})
        old = loader.enums
        read.return_value = {0: b"\0", 1: b"\x06"}
        with self.assertRaisesRegex(ValueError, "2/8/1"):
            loader._load_enums(None)
        for error in (OSError, asyncio.CancelledError, KeyboardInterrupt):
            read.side_effect = error
            with self.assertRaises(error):
                loader._load_enums(None)
        self.assertIs(loader.enums, old)
        read.side_effect = None
        read.return_value = {0: b"\0"}
        for text in ("0\tbad\n1\tbad", "1\tmissing", "", "bad"):
            path.write_text(text)
            with self.assertRaises(ValueError):
                loader._load_enums(None)
        path.write_text("0\tnew\n")
        other = DumpsLoader(root)
        other._load_enums(None)
        self.assertEqual(other.enum_names, {"new": 0})
        self.assertEqual(loader.resolve_enum("alias"), 0)
        path = root / ".dumps_cache.pkl"
        loader._save_cache(path)
        blob = pickle.loads(path.read_bytes())
        self.assertNotIn("enums", blob)
        blob.update(enums={99: None}, enum_ids={99: "stale"})
        path.write_bytes(pickle.dumps(blob))
        self.assertTrue(other._try_load_cache(path))
        self.assertEqual(list(other.enums), [0])
        self.assertEqual(other.enum_ids, {0: "new"})

    def test_catalogue_gaps_and_disabled_beta(self):
        base = SimpleNamespace(entries=((2, 42), (0, 0), (1, 7), (4, 44)))
        beta = SimpleNamespace(entries=((0, 9), (1, -1), (2, 99)))
        loader = SimpleNamespace(enums=SimpleNamespace(definitions={1124: base, 1906: beta}))
        server = SimpleNamespace(dumps_loader=loader)
        self.assertEqual(supplies._table(server), [0, 7, 42])
        with patch.object(supplies, "INCLUDE_BETA_EXTRA", True):
            self.assertEqual(supplies._table(SimpleNamespace(dumps_loader=loader)), [0, 7, 42, 9])

    @unittest.skipUnless(TEST_CACHE, "Requires cache 2796")
    def test_all_explicit_maps_and_live_catalogue(self):
        loader = DumpsLoader(DUMPS)
        loader._load_interface_names()
        loader._load_inventory_names(None)
        with closing(CacheStore(TEST_CACHE)) as cache:
            loader._load_enums(cache)
        enums = loader.enums
        expected = dump_enums()
        self.assertEqual(enums.keys(), expected.keys())
        self.assertEqual(len(enums), 5993)
        self.assertEqual(sum(len(e.entries) for e in enums.definitions.values()), 47682)
        repeats = {i for i, e in enums.definitions.items() if len(dict(e.entries)) != len(e.entries)}
        self.assertEqual(len(repeats), 14)
        for i, key, first, last in ((2674, 1, 2316, 2317), (3782, 37, 6, 8), (5943, 1, 8320, 8321)):
            enum = enums.definitions[i]
            self.assertEqual((enum.lookup(key), dict(enum.entries)[key]), (first, last))
        for i in expected:
            for field in ("values", "str_values"):
                self.assertEqual(list(enums[i][field].items()), list(expected[i][field].items()), i)
        self.assertEqual(enums[1124]["values"][67], "antivenom+4")
        self.assertEqual(enums[55]["str_values"]["airrune"], "1")
        server = SimpleNamespace(dumps_loader=loader)
        self.assertEqual(len(supplies._table(server)), 648)
        self.assertIs(supplies._table(server), server._tournament_supplies_items)
