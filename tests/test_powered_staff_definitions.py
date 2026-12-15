"""Validate static powered-staff definitions and their registered consumers."""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.powered_staff_definitions import (
    cast_profile, item_pairs, load_powered_staff_definitions, resource_costs,
)
from content.items import accursed_sceptre, eye_of_ayak, sanguinesti_staff, trident, warped_sceptre
from engine.events.event_bus import EventBus
from engine.game.item import item_meta, item_stack
from engine.game.proj_types import PROJ_MAGIC_SPELL, proj_end_time


def _item_refs(value):
    if isinstance(value, dict):
        if "id" in value and "symbol" in value:
            yield value
        for item in value.values():
            yield from _item_refs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _item_refs(item)


def _cast_refs(data):
    yield data["castDefaults"]
    for family in data["families"].values():
        yield family["cast"]
        yield from family.get("spellVariants", {}).values()


def _asset_ids(data):
    sequences, spotanims, synths = set(), set(), set()
    for profile in _cast_refs(data):
        for field, value in profile.items():
            if value is None:
                continue
            if field == "cast_animation":
                sequences.add(value)
            elif field.endswith("_graphic"):
                spotanims.add(value)
            elif field.endswith("_sound"):
                synths.add(value)
    return sequences, spotanims, synths


class PoweredStaffDefinitionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_powered_staff_definitions()
        cls.dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps"

    def test_item_symbols_and_asset_ids_resolve_in_revision_243_dump(self):
        self.assertEqual((self.data["revision"], self.data["cache"]), (243, 2796))
        self.assertEqual(len(self.data["families"]), 5)
        objs = _parse_config_dump(self.dump / "config/dump.obj")
        rows = list(_item_refs(self.data["families"]))
        ids = {row["id"] for row in rows}
        self.assertEqual(len(ids), 44)
        for row in rows:
            self.assertEqual(objs[row["id"]].sym_name, row["symbol"])
        seqs, spots, sounds = _asset_ids(self.data)
        self.assertLessEqual(seqs, set(_parse_config_dump(self.dump / "config/dump.seq")))
        self.assertLessEqual(spots, set(_parse_config_dump(self.dump / "config/dump.spot")))
        synths = {int(line.split("\t", 1)[0]) for line in
                  (self.dump / "symbols/synth.sym").read_text(encoding="utf-8").splitlines()}
        self.assertLessEqual(sounds, synths)

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_all_referenced_item_and_cast_assets_exist_in_packed_cache(self):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        configs = ArchiveIndex.parse(cache, 2).group_file_ids
        seqs, spots, sounds = _asset_ids(self.data)
        self.assertLessEqual({row["id"] for row in _item_refs(self.data["families"])}, set(configs[10]))
        self.assertLessEqual(seqs, set(configs[12]))
        self.assertLessEqual(spots, set(configs[13]))
        self.assertLessEqual(sounds, ArchiveIndex.parse(cache, 4).group_file_ids.keys())

    def test_ordered_pairs_and_recipe_costs(self):
        self.assertEqual(trident.RECIPES[0].pairs, ((11905, 11908), (11907, 11908),
                                                    (33323, 33434), (33322, 33434)))
        self.assertEqual(trident.RECIPES[0].full_ids, (11905, 33323))
        self.assertEqual([r.max_charges for r in trident.RECIPES], [2500, 2500, 20000, 20000])
        self.assertEqual(trident.RUNES, ((560, 1), (562, 1), (554, 5)))
        self.assertEqual((sanguinesti_staff.BLOOD_RUNE, sanguinesti_staff.RUNES_PER_CHARGE), (565, 2))
        self.assertEqual(warped_sceptre.RUNES, ((562, 2), (557, 5)))
        self.assertEqual(eye_of_ayak.RECIPES, {"tears": ((31111, 1),), "runes": ((560, 2), (562, 1))})
        self.assertEqual(accursed_sceptre.ACTIVATION_ETHER, 1000)
        self.assertEqual(accursed_sceptre.MAX_CHARGES, 16000)
        self.assertEqual(accursed_sceptre.SWAP[27665], 27679)
        self.assertEqual(accursed_sceptre.SWAP[27679], 27665)

    def test_cast_inheritance_and_explicit_null_overrides(self):
        defaults = cast_profile()
        self.assertEqual(defaults["attack_range"], 7)
        self.assertEqual(defaults["attack_speed"], 4)
        self.assertEqual(defaults["projectile"].start_height, 92)
        self.assertIs(cast_profile("warpedSceptre")["projectile"], PROJ_MAGIC_SPELL)
        self.assertIsNone(cast_profile("warpedSceptre")["cast_sound"])
        self.assertIsNone(cast_profile("accursedSceptre")["impact_sound"])
        self.assertFalse(cast_profile("accursedSceptre")["swap_when_empty"])
        with self.assertRaises(TypeError):
            defaults["attack_range"] = 1

    def test_invalid_pair_or_resource_entries_refused(self):
        item = {"id": 1, "symbol": "some_item"}
        pair = {"charged": item, "uncharged": {"id": 2, "symbol": "some_empty_item"}}
        with self.assertRaises(ValueError):
            item_pairs([pair, pair])
        with self.assertRaises(ValueError):
            resource_costs([{**item, "quantity": 0}])
        with self.assertRaises(ValueError):
            resource_costs([{**item, "quantity": 1}] * 2)

    def test_plugin_registration_and_charge_conversion(self):
        registry = WeaponRegistry()
        server = SimpleNamespace(weapon_repo=WeaponRepository(registry), weapon_registry=registry,
                                 weapon_attack_manager=Mock(), combat_system=Mock())
        bus = EventBus()
        for plugin in (trident.TridentPlugin, sanguinesti_staff.SanguinestiStaffPlugin,
                       warped_sceptre.WarpedSceptrePlugin, eye_of_ayak.EyeOfAyakPlugin,
                       accursed_sceptre.AccursedSceptrePlugin):
            plugin().startup(bus, server)
        self.assertEqual(len(registry._weapons), 30)
        self.assertEqual(len(bus._keyed), 210)
        self.assertEqual(sum(map(len, bus._unbound.values())), 8)
        full = registry.get_magic(33323)
        self.assertIs(full, registry.get_magic(33434))
        self.assertEqual(full.charges_of((33323, 1)), 2500)
        self.assertEqual(full.with_charges((33323, 1), 2499)[0], 33322)
        self.assertEqual(full.with_charges((33323, 1), 0)[0], 33434)
        self.assertEqual(full.hit_delay(7, proj_end_time(full.projectile, 7)), 5)
        eye = registry.get_magic(31113)
        self.assertEqual((eye.attack_range, eye.attack_speed), (6, 3))
        self.assertEqual(eye.projectile_end(1), 53)
        sceptre = registry.get_magic(27665)
        self.assertIsNone(registry.get_magic(27679))  # Autocasting variant is not a built-in cast.
        emptied = sceptre.with_charges(item_stack(27665, 1, {accursed_sceptre.DEPOSIT_META: True}), 0)
        self.assertEqual(emptied[0], 27665)
        self.assertEqual(item_meta(emptied), {accursed_sceptre.DEPOSIT_META: True})
