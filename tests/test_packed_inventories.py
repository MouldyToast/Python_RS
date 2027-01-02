"""InvDefinition capacity projection, revision symbols and player save boundaries."""
import asyncio
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.account.character.character_applier import CharacterApplier
from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.cache.inv_type import decode_inv_capacity, load_inv_capacities, load_inv_capacity
from api.parsers import sym_resolve
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.sailing.boat_shop import INV_SHIPYARD_SHOP, SHOP_STOCK, load_shipyard_shop
from content.interfaces.tournament_supplies.tournament_loadout_defs import INV_PREVIEW, INV_SIZE, WORN_SIZE
from engine.game.inv import INV_BANK, INV_SIZES, get_inv, verify_inv_sizes
from tests.fixtures import DUMPS, TEST_CACHE


class PackedInventories(unittest.TestCase):
    def test_repeated_sizes_parameters_and_boundaries(self):
        for record, size in [
            ("00", 0), ("02ffff00", 65535), ("02000502000700", 7),
            ("02001cf901000000010000000700", 28),
            ("f90201000002610002000003010203040506070802000400", 4),
        ]:
            data = bytes.fromhex(record)
            self.assertEqual(decode_inv_capacity(data), size)
            for bad in [data[:n] for n in range(len(data))] + [data + b"\0", data[:-1] + b"\x03\0"]:
                with self.subTest(data=bad), self.assertRaises(ValueError):
                    decode_inv_capacity(bad)

    def test_missing_unusable_interrupted_and_retry(self):
        self.enterContext(patch.object(ArchiveIndex, "parse", return_value=ArchiveIndex({}, {})))
        read = self.enterContext(patch("api.cache.inv_type.read_group_files"))
        good = bytes.fromhex("02000500")
        read.return_value = {969: good, 970: b"\x02"}
        with self.assertRaisesRegex(ValueError, "2/5/970"):
            load_inv_capacities(None)
        self.assertEqual(load_inv_capacity(None, 969), 5)
        with self.assertRaisesRegex(ValueError, "Missing"):
            load_inv_capacity(None, 971)
        read.return_value = {969: b"\0"}
        with self.assertRaisesRegex(ValueError, "no usable"):
            load_inv_capacities(None)
        for error in (OSError, asyncio.CancelledError):
            read.side_effect = error
            with self.assertRaises(error):
                load_inv_capacities(None)
        read.side_effect = None
        read.return_value = {969: good}
        self.assertEqual(load_inv_capacities(None), {969: 5})
        for capacities in ({}, {**INV_SIZES, INV_BANK: 1409}):
            with self.assertRaises(ValueError):
                verify_inv_sizes(capacities)

    def test_inventory_names_ignore_warm_pickle_and_keep_aliases(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "symbols").mkdir()
        (root / "symbols/varp.sym").write_text("3\tbase\tint\n")
        (root / "symbols/varbit.sym").write_text("1\tbit\n")
        path = root / "symbols/inv.sym"
        path.write_text("0\tfirst\n0\talias\n")
        first = DumpsLoader(root)
        first._load_inventory_names({0: 1})
        first._save_cache(root / ".dumps_cache.pkl")
        self.enterContext(patch.object(sym_resolve, "_loader", first))
        self.assertEqual(sym_resolve.resolve_sym("inv", "first"), 0)
        self.assertEqual(sym_resolve.resolve_sym("inv", "alias"), 0)
        self.assertEqual(sym_resolve.resolve_sym("inv", 12345), 12345)
        self.assertEqual(first.inv_ids, {0: "alias"})
        path.write_text("0\tsecond\n")
        with patch.object(DumpsLoader, "_load_symbols", side_effect=AssertionError):
            other = DumpsLoader(root).load(inv_capacities={0: 1})
        self.assertEqual(other.inv_names, {"second": 0})
        self.assertEqual(first.inv_names, {"first": 0, "alias": 0})
        for text in ("", "bad", "1\tmissing", "0\ta\n1\ta"):
            path.write_text(text)
            with self.assertRaises(ValueError):
                other._load_inventory_names({0: 1})
            self.assertEqual(other.inv_names, {"second": 0})
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            other.load(inv_capacities={0: 1})

    def test_last_slot_and_failed_load_preserve_all_containers(self):
        self.assertEqual(INV_SIZES[INV_PREVIEW], WORN_SIZE + INV_SIZE)
        applier = CharacterApplier()
        for inv_id, size in {**INV_SIZES, 99999: 28}.items():
            player = Player()
            inv = get_inv(player, inv_id)
            self.assertEqual(len(inv), size)
            row = {"slot": size - 1, "obj": 995, "count": 1}
            save = {"invs": [{"type": inv_id, "objs": [row]}]}
            applier.apply(player, save)
            self.assertEqual(inv[size - 1], (995, 1))
            self.assertEqual(player.to_save_dict()["invs"], save["invs"] if inv.scope == "perm" else [])
            save["invs"].insert(0, {"type": 98765, "objs": []})
            for invalid in (-1, size, 0.5, True, "0"):
                row["slot"] = invalid
                with self.subTest(inv_id=inv_id, slot=invalid), self.assertRaisesRegex(ValueError, "outside container"):
                    applier.apply(player, save)
                self.assertNotIn(98765, player.invs)
                self.assertEqual(inv[size - 1], (995, 1))

    def test_legacy_rows_use_the_same_bounds(self):
        player = Player()
        applier = CharacterApplier()
        for key, inv_id in (("debug_inv", 93), ("worn", 94)):
            row = {"slot": INV_SIZES[inv_id] - 1, "obj": 385, "count": 1}
            applier.apply(player, {key: [row]})
            self.assertIs(getattr(player, key), player.invs[inv_id])
            row["slot"] += 1
            with self.assertRaisesRegex(ValueError, "outside container"):
                applier.apply(player, {key: [row]})
            self.assertEqual(player.invs[inv_id][-1], (385, 1))

    @unittest.skipUnless(TEST_CACHE, "Requires cache 2796")
    def test_all_ids_sizes_names_and_shared_shipyard(self):
        with closing(CacheStore(TEST_CACHE)) as cache:
            sizes = load_inv_capacities(cache)
            files = read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 5)
        self.assertEqual(len(sizes), 1037)
        self.assertEqual(files, {i: b"\x02" + size.to_bytes(2, "big") + b"\0" for i, size in sizes.items()})
        definitions = _parse_config_dump(DUMPS / "config/dump.inv")
        self.assertEqual(sizes, {i: int(d.raw["size"]) for i, d in definitions.items()})
        self.assertEqual(len(INV_SIZES), 21)
        verify_inv_sizes(sizes)
        loader = DumpsLoader(DUMPS)
        loader._load_inventory_names(sizes)
        self.assertEqual(loader.inv_ids, {i: d.sym_name for i, d in definitions.items()})
        self.assertEqual(loader.inv_names, {d.sym_name: i for i, d in definitions.items()})
        types = {item: SimpleNamespace(cost=1) for item, _ in SHOP_STOCK}
        shop = load_shipyard_shop(None, types, inv_capacities=sizes)
        display = shop.display()
        self.assertEqual((display.inv_id, display.size, display.scope), (INV_SHIPYARD_SHOP, 5, "shared"))
        self.assertEqual(list(display), list(SHOP_STOCK))
        self.assertIsNot(display, shop.display())
