"""Independent revision 243 parameter, struct and settings controls."""

from contextlib import closing
from pathlib import Path
import pickle
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.inv_type import decode_inv, decode_inv_capacity
from api.cache.struct_type import ParamType, decode_param, decode_struct
from api.parsers.dumps_loader import DumpsLoader
from content.interfaces.settings_plugin import build_index, catalog, index_catalog, send_settings_catalog
from engine.game.npc_type_decoder import decode_npc
from engine.game.obj_type_decoder import decode_obj
from engine.map.map_loader import _decode_loc_type
from engine.world import WorldState, world_scope
from tests.fixtures import DUMPS, TEST_CACHE, load_dump_settings

# Replayed through pd and ok. The second block repeats key 1 with a different kind.
BLOCKS = bytes.fromhex("f903 00 000001 00000007 01 000002 808100 02 ffffff 8000000000000000"
                       "f901 03 000001 00000008")
TYPES = {1: ParamType(), 2: ParamType(36), 0xffffff: ParamType(49)}


class PackedStructs(unittest.TestCase):
    def test_param_type_order_defaults_and_membership(self):
        for raw, expected in (
            ("00", ParamType()),
            ("017300", ParamType(36)),
            ("082a02ffffffff00", ParamType(42, -1)),
            ("0173083107800000000000000002040302010400", ParamType(49, 0x04030201, -(1 << 63), None, False)),
            ("083101730580810000", ParamType(36, default_string="€?")),
            ("013100", ParamType()),
        ):
            data = bytes.fromhex(raw)
            self.assertEqual(decode_param(7, data), expected)
            for cut in range(len(data)):
                with self.assertRaisesRegex(ValueError, "2/11/7"):
                    decode_param(7, data[:cut])
        self.assertIsNone(ParamType(36).default)
        self.assertEqual(ParamType(42, -1).default, -1)
        for i in (49, 56, 71, 110, 115, 116, 213):
            self.assertEqual(ParamType(i, 1, -9).default, -9)
        for raw in ("010000", "08010300", "08dc00", "0000", "0500"):
            with self.assertRaises(ValueError):
                decode_param(1, bytes.fromhex(raw))

    def test_first_across_blocks_all_consumers(self):
        expected = {1: 7, 2: "€?", 0xffffff: -(1 << 63)}
        data = BLOCKS + b"\0"
        self.assertEqual(decode_struct(1, data, TYPES), expected)
        self.assertEqual(decode_struct(1, data, {**TYPES, 1: ParamType(49)}), expected)
        for reader in (decode_obj, decode_npc):
            self.assertEqual(reader(1, data).params, expected)
        self.assertEqual(_decode_loc_type(BLOCKS + b"\x0e\x03\0")["width"], 3)
        inv = b"\2\0\2" + BLOCKS + b"\2\0\4\0"
        self.assertEqual(decode_inv(inv), (4, expected))
        self.assertEqual(decode_inv_capacity(inv), 4)
        for cut in range(len(data)):
            with self.assertRaisesRegex(ValueError, "2/34/1"):
                decode_struct(1, data[:cut], TYPES)
            with self.assertRaises(ValueError):
                decode_inv_capacity(data[:cut])
        for bad in (b"\1\0", data + b"\0"):
            with self.assertRaises(ValueError):
                decode_struct(1, bad, TYPES)
        for types in ({}, {**TYPES, 2: ParamType()}, {**TYPES, 0xffffff: ParamType()}):
            with self.assertRaisesRegex(ValueError, "parameter"):
                decode_struct(1, data, types)

    @patch.object(ArchiveIndex, "parse", return_value=object())
    @patch("api.cache.struct_type.read_group_files")
    def test_groups_retry_aliases_and_pickle(self, read, parse):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "symbols").mkdir()
        param = root / "symbols/param.sym"
        struct = root / "symbols/struct.sym"
        param.write_text("0\tkey\tint\n0\talias\tint\n")
        struct.write_text("3\trow\n3\tother\n")
        groups = {11: {0: b"\0"}, 34: {3: bytes.fromhex("f90100000000ffffffff00")}}
        read.side_effect = lambda cache, archive, index, group: groups[group]
        loader = DumpsLoader(root)
        loader._load_structs(None)
        self.assertEqual(loader.structs, {3: {0: -1}})
        self.assertEqual(loader.param_names, {"key": 0, "alias": 0})
        self.assertEqual(loader.struct_ids, {3: "other"})
        self.assertEqual(loader.struct_names, {"row": 3, "other": 3})
        original = loader.structs
        for group, i in ((11, 0), (34, 3)):
            old = groups[group][i]
            groups[group][i] = b""
            with self.assertRaisesRegex(ValueError, f"2/{group}/{i}"):
                loader._load_structs(None)
            groups[group][i] = old
        for path in (param, struct):
            old = path.read_text()
            for bad in ("", "1\tmissing", "1\ta\n2\ta", "bad"):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    loader._load_structs(None)
            path.write_text(old)
        self.assertIs(loader.structs, original)
        path = root / ".dumps_cache.pkl"
        loader._save_cache(path)
        blob = pickle.loads(path.read_bytes())
        self.assertTrue({"params", "structs", "struct_ids", "param_names"}.isdisjoint(blob))
        blob.update(structs={3: {}}, param_names={"stale": 0})
        path.write_bytes(pickle.dumps(blob))
        param.write_text("0\tupdated\tint\n")
        other = DumpsLoader(root)
        other._load_structs(None)
        self.assertTrue(other._try_load_cache(path))
        self.assertEqual(other.param_names, {"updated": 0})
        self.assertEqual(other.structs, original)
        self.assertIsNot(other.structs[3], original[3])

    def test_catalogues_are_atomic_and_world_local(self):
        dumps = DumpsLoader(DUMPS)
        load_dump_settings(dumps)
        browser = SimpleNamespace(browser_client=True)
        with world_scope(WorldState()):
            self.assertEqual(build_index(dumps), 541)
            original = send_settings_catalog()
            with world_scope(WorldState()):
                self.assertIsNone(send_settings_catalog())
                self.assertEqual(catalog(browser), ({}, []))
                row = dumps.structs[4452]
                row[dumps.param_names["param_1086"]] = "second"
                build_index(dumps)
                self.assertEqual(catalog(browser)[0][2][-1][-1], "second")
                row[dumps.param_names["param_1077"]] = -1
                with self.assertRaises(ValueError):
                    build_index(dumps)
                self.assertEqual(catalog(browser)[0][2][-1], (303, 0, "second"))
            self.assertIs(send_settings_catalog(), original)
            self.assertEqual(catalog(browser)[0][2][-1][-1], "Show dialogue in the chatbox")

    @unittest.skipUnless(TEST_CACHE, "Requires cache 2796")
    def test_full_population_and_offline_settings(self):
        loader = DumpsLoader(DUMPS)
        with closing(CacheStore(TEST_CACHE)) as store:
            loader._load_structs(store)
            loader._load_enums(store)
        self.assertEqual(len(loader.params), 2784)
        self.assertEqual(sum(not p.members_only for p in loader.params.values()), 64)
        self.assertEqual(len(loader.structs), 4051)
        values = [v for row in loader.structs.values() for v in row.values()]
        self.assertEqual((len(values), sum(isinstance(v, str) for v in values)), (20921, 6147))
        self.assertEqual(loader.params[loader.param_names["param_1086"]].default, "Missing name")
        expected = DumpsLoader(DUMPS)
        load_dump_settings(expected)
        self.assertEqual(loader.structs.keys(), expected.structs.keys())
        self.assertEqual(index_catalog(loader), index_catalog(expected))
