"""Validate migrated special attack data and its revision-243 references."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_weapon.special_attack_registry import (
    get_ammo_projectile, get_spec, get_spec_type, get_special_animation_overrides,
)
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.item_gameplay_definitions import load_legacy_item_gameplay
from api.parsers.special_attack_definitions import SPECIAL_ATTACKS_PATH, load_special_attack_definitions
from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.dragon_halberd import sweep_spotanim
from content.combat.specials.soulreaper_axe import AXE_IDS
from content.combat.specials.zaryte_crossbow import EVOKE


class SpecialAttackDefinitionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.definitions = load_special_attack_definitions()
        cls.data = json.loads(SPECIAL_ATTACKS_PATH.read_text(encoding="utf-8"))
        cls.objs = _parse_config_dump(root / "data/osrs-dumps/config/dump.obj")
        cls.symbols = {
            kind: {int(line.split("\t")[0]) for line in (root / "data/osrs-dumps/symbols" / filename).read_text(encoding="utf-8").splitlines() if line.split("\t")[0].isdigit()}
            for kind, filename in (("seq", "seq.sym"), ("spot", "graphic.sym"), ("synth", "synth.sym"))
        }

    def test_all_item_registrations_match_revision_243_dump(self):
        self.assertEqual(len(self.definitions.profiles), 88)
        self.assertEqual(len(self.definitions.weapons), 263)
        self.assertEqual(len(self.definitions.animation_overrides), 9)
        for row in self.data["weapons"]:
            with self.subTest(item=row["id"]):
                self.assertEqual(self.objs[row["id"]].sym_name, row["symbol"])
                spec, energy = get_spec(row["id"])
                self.assertIs(spec, get_spec_type(row["special"]))
                self.assertEqual(energy, row["energyTenths"])

    def test_all_special_and_sweep_asset_ids_exist_in_dump(self):
        for row in [*self.data["profiles"], *(r.get("animationOverrides", {}) for r in self.data["weapons"])]:
            for field, value in row.items():
                kind = ("seq" if field == "seq_id" else
                        "spot" if field.endswith("spotanim_id") else
                        "synth" if field.endswith("synth_id") else None)
                if kind is not None:
                    with self.subTest(field=field, value=value):
                        self.assertIn(value, self.symbols[kind])
        for arcs in self.definitions.sweep_arcs.values():
            self.assertEqual(set(arcs), {"north", "south", "east", "west"})
            self.assertTrue(set(arcs.values()) <= self.symbols["spot"])

    def test_crossbow_handlers_share_profile_visual_values(self):
        for name, handler in (("Armadyl Eye", ARMADYL_EYE), ("Evoke", EVOKE)):
            spec = get_spec_type(name)
            self.assertEqual((handler.sequence, handler.projectile, handler.sound),
                             (spec.seq_id, spec.projectile_spotanim_id, spec.attack_synth_id))
        self.assertEqual(AXE_IDS, (25484, 28338, 33335))
        for item in AXE_IDS:
            self.assertEqual(get_spec(item), (get_spec_type("Behead"), 0))

    def test_legacy_ammo_has_one_source_including_double_graphics(self):
        rows = load_legacy_item_gameplay().by_id
        self.assertEqual(sum(row.ammo_fx is not None for row in rows.values()), 175)
        self.assertEqual(sum(row.ammo_double_launch_graphic is not None for row in rows.values()), 33)
        arrow = get_ammo_projectile(11212)
        self.assertEqual((arrow.travel_id, arrow.launch_id, arrow.double_id), (1120, 1116, 1111))
        javelin = get_ammo_projectile(829)
        self.assertEqual((javelin.travel_id, javelin.launch_id, javelin.double_id), (204, None, None))
        self.assertIsNone(get_ammo_projectile(995))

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
