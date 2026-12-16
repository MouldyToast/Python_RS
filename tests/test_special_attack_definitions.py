"""Validate migrated special attack data and its revision-243 references."""

from dataclasses import asdict, replace
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_weapon.special_attack_registry import (
    SpecialAttackRegistry, standalone_registry, get_spec, get_special_animation_overrides,
)
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.special_attack_definitions import SPECIAL_ATTACKS_PATH, load_special_attack_definitions
from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.dragon_halberd import sweep_spotanim
from content.combat.specials.zaryte_crossbow import EVOKE


class SpecialAttackDefinitionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.registry = standalone_registry()
        cls.methods = tuple(cls.registry.methods.values())
        cls.definitions = load_special_attack_definitions()
        cls.data = json.loads(SPECIAL_ATTACKS_PATH.read_text(encoding="utf-8"))
        cls.objs = _parse_config_dump(root / "data/osrs-dumps/config/dump.obj")
        cls.symbols = {
            kind: {int(line.split("\t")[0]) for line in (root / "data/osrs-dumps/symbols" / filename).read_text(encoding="utf-8").splitlines() if line.split("\t")[0].isdigit()}
            for kind, filename in (("seq", "seq.sym"), ("spot", "graphic.sym"), ("synth", "synth.sym"))
        }

    def test_all_item_registrations_match_revision_243_dump(self):
        self.assertEqual(len(self.definitions.profiles) + len(self.methods), 88)
        self.assertEqual(len(self.definitions.weapons) + sum(len(m.item_ids) for m in self.methods), 263)
        self.assertEqual(len(self.definitions.animation_overrides), 9)
        for row in self.data["weapons"]:
            with self.subTest(item=row["id"]):
                self.assertEqual(self.objs[row["id"]].sym_name, row["symbol"])
                spec, energy = get_spec(row["id"])
                self.assertIs(spec, self.registry.profiles[row["special"]])
                self.assertEqual(energy, row["energyTenths"])

    def test_registered_methods_supply_both_dispatch_and_tab_costs(self):
        expected = {
            "dark_bow": ("Descent of Darkness", dict.fromkeys(
                (11235, 12765, 12766, 12767, 12768, 20408, 27853, 29599, 29611), 550)),
            "toxic_blowpipe": ("Toxic Siphon", {12926: 500, 28688: 500}),
            "rosewood_blowpipe": ("Rapid Burst", {31583: 250}),
            "accursed_sceptre": ("Condemn", {27665: 500, 27679: 500}),
            "eye_of_ayak": ("Soul Rend", {31113: 500}),
            "eclipse_atlatl": ("Eclipse", {29000: 500, 29851: 500}),
            "armadyl_crossbow": ("Armadyl Eye", {11785: 500, 23611: 500}),
            "ballista": ("Concentrated Shot", dict.fromkeys((19478, 19481, 23630, 26712, 27188), 650)),
            "magic_longbow": ("Powershot", {859: 350, 10284: 350}),
            "magic_shortbow": ("Snapshot", {861: 550, 12788: 500, 20558: 550}),
            "zaryte_crossbow": ("Evoke", {26374: 750, 27186: 750}),
        }
        for method in self.methods:
            name, items = expected.pop(method.id)
            self.assertIs(self.registry.profiles[name], method.profile)
            self.assertEqual(self.registry.item_ids(name), tuple(items))
            for item, cost in items.items():
                with self.subTest(item=item):
                    self.assertIn(item, self.objs)
                    self.assertIs(self.registry.get_for_weapon_id(item).method, method)
                    self.assertEqual(get_spec(item), (method.profile, cost))
        self.assertFalse(expected)
        for item in (860, 14569, 10285, 16054, 31584):
            self.assertIsNone(get_spec(item))

    def test_lms_copies_match_equipped_originals(self):
        for copy, original in ((23611, 11785), (27186, 26374), (23630, 19481)):
            a, b = self.objs[copy], self.objs[original]
            self.assertEqual(a.name, b.name)
            for key in ("model", "wearpos", "category"):
                self.assertEqual(a.raw.get(key), b.raw.get(key))
            self.assertIs(self.registry.get_for_weapon_id(copy).method, self.registry.get_for_weapon_id(original).method)

    def test_registry_rejects_duplicate_ownership_and_invalid_costs(self):
        first, second = self.methods[:2]
        for other in (replace(second, id=first.id), replace(second, profile=first.profile),
                      replace(second, item_ids=first.item_ids), replace(second, item_ids=(1305,))):
            with self.assertRaises(ValueError):
                registry = SpecialAttackRegistry()
                registry.register(first)
                registry.register(other)
        with self.assertRaises(ValueError):
            replace(first, energy_tenths=1001)
        with self.assertRaises(ValueError):
            replace(first, energy_overrides=((1305, 500),))

    def test_all_special_and_sweep_asset_ids_exist_in_dump(self):
        profiles = [asdict(method.profile) for method in self.methods]
        overrides = [r.get("animationOverrides", {}) for r in self.data["weapons"]]
        for row in [*self.data["profiles"], *profiles, *overrides]:
            for field, value in row.items():
                kind = ("seq" if field == "seq_id" else
                        "spot" if field.endswith("spotanim_id") else
                        "synth" if field.endswith("synth_id") else None)
                if kind is not None and value is not None:
                    with self.subTest(field=field, value=value):
                        self.assertIn(value, self.symbols[kind])
        for arcs in self.definitions.sweep_arcs.values():
            self.assertEqual(set(arcs), {"north", "south", "east", "west"})
            self.assertTrue(set(arcs.values()) <= self.symbols["spot"])

    def test_crossbow_handlers_share_profile_visual_values(self):
        for name, handler in (("Armadyl Eye", ARMADYL_EYE), ("Evoke", EVOKE)):
            spec = self.registry.profiles[name]
            self.assertEqual((handler.sequence, handler.projectile, handler.sound),
                             (spec.seq_id, spec.projectile_spotanim_id, spec.attack_synth_id))
        axe_ids = self.registry.item_ids("Behead")
        self.assertEqual(axe_ids, (25484, 28338, 33335))
        for item in axe_ids:
            self.assertEqual(get_spec(item), (self.registry.profiles["Behead"], 0))

    def test_directional_sweep_preserves_large_npc_and_variant_resolution(self):
        npc = SimpleNamespace(cur_x=10, cur_z=10, size=3)
        for item, expected in (
            (3204, (506, 478, 1172, 1231)),
            (23987, (1233, 1232, 1234, 1235)),
            (24125, (1233, 1232, 1234, 1235)),
            (28049, (506, 478, 1172, 1231)),
        ):
            for (x, z), graphic in zip(((11, 8), (11, 14), (8, 11), (14, 11)), expected):
                with self.subTest(item=item, x=x, z=z):
                    self.assertEqual(sweep_spotanim(SimpleNamespace(cur_x=x, cur_z=z), npc, item), graphic)
        self.assertEqual(get_special_animation_overrides(23987)["target_spotanim_id"], 1235)
