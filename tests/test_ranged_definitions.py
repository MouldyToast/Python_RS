"""Verify the extracted RangedData and WeaponProfile registrations and precedence."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_manager.ranged_ammo import check_ammo, shot_ammo
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.combat.combat_weapon.ascension_crossbows import ASCENSION_BOLT_PROJECTILES
from api.combat.combat_weapon.weapon_attack_animations import attack_animation, weapon_category, weapon_interface
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN_ARROWS
from api.combat.ranged.ranged_data import (
    AMMUNITION, ATLATL_DARTS, BALLISTA_WEAPONS, CROSSBOW_WEAPONS,
    DARK_BOW_WEAPONS, DART_AMMUNITION, RANGED_REGISTRATIONS_PATH, RANGED_WEAPONS,
    VENATOR_BOWS, ammunition_base_id,
)
from api.combat.weapon_profile import (
    ITEM_ATTACK_SPEEDS, WEAPON_PROFILES_PATH, attack_speed, bolt_effect_chance_multiplier,
    item_attack_animations, ranged_attack_distance, ranged_launch_profile,
    ranged_profile, uses_melee_strength,
)
from api.parsers.entity_defs import _parse_config_dump


class RangedDefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.objs = _parse_config_dump(root / "data/osrs-dumps/config/dump.obj")
        cls.registrations = json.loads(RANGED_REGISTRATIONS_PATH.read_text(encoding="utf-8"))
        cls.profiles = json.loads(WEAPON_PROFILES_PATH.read_text(encoding="utf-8"))
        cls.symbols = {
            kind: {
                int(line.split("\t")[0])
                for line in (root / "data/osrs-dumps/symbols" / filename).read_text(encoding="utf-8").splitlines()
                if line.split("\t")[0].isdigit()
            }
            for kind, filename in (("seq", "seq.sym"), ("spot", "graphic.sym"), ("synth", "synth.sym"))
        }

    def test_all_registration_and_profile_item_ids_match_dump(self):
        for row in [*self.registrations["ammunition"], *self.registrations["aliases"],
                    *self.registrations["unregistered"], *self.profiles["items"]]:
            with self.subTest(item_id=row["id"]):
                self.assertEqual(self.objs[row["id"]].sym_name, row["symbol"])
        for group in self.registrations["weapons"]:
            for item_id in [*group["itemIds"], *group["ammunitionIds"]]:
                self.assertIn(item_id, self.objs)
        self.assertEqual(len(AMMUNITION), 140)
        self.assertEqual(len(DART_AMMUNITION), 9)
        self.assertEqual(len(RANGED_WEAPONS), 214)
        self.assertEqual(len(self.registrations["aliases"]), 103)
        self.assertEqual(len(self.profiles["items"]), 95)
        self.assertEqual(len(self.profiles["interfaces"]), 15)

    def test_weapon_speed_priority_and_plugin_overrides(self):
        # Item override, cache, interface profile, then weapon interface speed.
        self.assertEqual(attack_speed(6760, "POLESTAFF", 5, 6), 6)
        self.assertEqual(attack_speed(9185, "CROSSBOW", 3, 4), 3)
        self.assertEqual(attack_speed(9185, "CROSSBOW", 0, 4), 6)
        self.assertEqual(attack_speed(3204, "HALBERD", 0, 7), 7)
        equipment = EquipmentDefs(SimpleNamespace(objs=self.objs))
        for item in (23849, 23850, 23851, 23895, 23896, 23897):
            fx = equipment.weapon_fx(item)
            self.assertEqual((fx.speed, fx.attack_range), (4, 2))
        for item in (23855, 23856, 23857, 23901, 23902, 23903):
            fx = equipment.weapon_fx(item)
            self.assertEqual((fx.speed, fx.attack_range), (5, 10))
        for item, speed in ((25110, 6), (25112, 5), (25114, 4), (6762, 6), (6764, 6)):
            self.assertEqual(equipment.weapon_fx(item).speed, speed, item)

    def test_every_registered_pair_has_a_slot_profile_and_flight(self):
        equipment = EquipmentDefs(SimpleNamespace(objs=self.objs))
        for item, weapon in RANGED_WEAPONS.items():
            self.assertEqual(self.objs[item].raw.get("wearpos"), "righthand", item)
            profile = ranged_profile(item, weapon_interface(item), weapon.projectile_type)
            self.assertIsNotNone(profile, item)
            self.assertTrue(profile.shots, item)
            for ammo in weapon.ammunition_ids:
                with self.subTest(item=item, ammo=ammo):
                    worn = [None] * 14
                    worn[3], worn[13] = (item, 1), (ammo, 1)
                    slot, stack, flight = shot_ammo(item, worn)
                    self.assertEqual(slot, 3 if weapon.uses_weapon_slot_ammo else 13)
                    self.assertEqual(flight, ammo)
                    self.assertIsNotNone(equipment.ammo_fx(flight)[0])
                    # These bows additionally require charges on the individual stack.
                    if item not in (25865, 22550, 27655):
                        self.assertTrue(check_ammo(equipment, None, item, stack))

    def test_all_migrated_graphic_sequence_and_sound_ids_exist_in_dump(self):
        for row in self.registrations["ammunition"]:
            for field in ("projectileId", "launchGraphic", "doubleLaunchGraphic"):
                if field in row:
                    self.assertIn(row[field], self.symbols["spot"])
        for row in self.profiles["shots"]:
            for field in ("travel_graphic", "launch_graphic"):
                if field in row:
                    self.assertIn(row[field], self.symbols["spot"])
        for row in [*self.profiles["items"], *self.profiles["interfaces"]]:
            for animation in row.get("attackAnimations", ()):
                self.assertIn(animation, self.symbols["seq"])
            for field in ("launchSound", "singleFireSound"):
                if field in row:
                    self.assertIn(row[field], self.symbols["synth"])

    def test_ammunition_views_and_aliases_keep_original_boundaries(self):
        self.assertIs(AMMUNITION[25849], DART_AMMUNITION[25849])
        self.assertIs(AMMUNITION[806], DART_AMMUNITION[806])
        self.assertEqual(DART_AMMUNITION[806].projectile_id, 226)
        self.assertEqual(ASCENSION_BOLT_PROJECTILES[34696], 4439)
        self.assertNotIn(34696, AMMUNITION)
        self.assertEqual(ammunition_base_id(21924), 21905)
        self.assertEqual(AMMUNITION[21905].projectile_id, 27)
        self.assertEqual(ammunition_base_id(11229), 11212)
        self.assertEqual(AMMUNITION[11212].double_launch_graphic, 1111)
        self.assertIsNone(ammunition_base_id(None))

    def test_registered_weapon_families_and_special_ammo_are_shared(self):
        self.assertIs(RANGED_WEAPONS[33251], CROSSBOW_WEAPONS[33251])
        self.assertIn(11235, DARK_BOW_WEAPONS)
        self.assertIn(33800, BALLISTA_WEAPONS)
        self.assertEqual(RANGED_WEAPONS[33800].ammunition_ids, {33801})
        self.assertEqual(ATLATL_DARTS, {29000: 28991, 29851: 29852})
        for item_id, graphics in BOW_OF_FAERDHINEN_ARROWS.items():
            self.assertEqual((AMMUNITION[item_id].projectile_id, AMMUNITION[item_id].launch_graphic), graphics)
            self.assertFalse(RANGED_WEAPONS[item_id].spends_ammo)
            self.assertTrue(RANGED_WEAPONS[item_id].uses_weapon_slot_ammo)

    def test_profile_precedence_and_timings(self):
        # Item override before interface before registered projectile family.
        king = ranged_profile(33251, "CROSSBOW", "bolt").shots[0]
        self.assertEqual((king.travel_graphic, king.projectile.start_height, king.projectile.progress), (3738, 145, 70))
        self.assertEqual(king.projectile_end(7, 2), 75)
        self.assertEqual(item_attack_animations(33251), (7218, 7555))
        self.assertEqual(attack_animation(33251, weapon_category(33251), 0, "range", True), 7555)
        dark = ranged_profile(11235, "DARK_BOW", "arrow")
        self.assertEqual((dark.ammo_required, dark.double_start_graphic, dark.single_fire_sound), (2, True, 3734))
        self.assertEqual(len(dark.shots), 2)
        self.assertEqual(dark.shots[1].hit_delay(7), 4)
        dart = ranged_profile(806, "DART", "thrown").shots[0]
        self.assertEqual(dart.projectile.start_height, 142)
        self.assertIsNone(ranged_profile(-1, None, None))
        for item in VENATOR_BOWS:
            self.assertEqual(ranged_profile(item, "SHORTBOW", "arrow").shots[0].travel_graphic, 2291)
            self.assertEqual(ranged_launch_profile(item, "SHORTBOW", 0), ("standard", 6797))

    def test_reach_speed_and_bolt_chance_preserve_precedence(self):
        self.assertEqual(ranged_attack_distance(34681, "CROSSBOW", 10), 6)
        self.assertEqual(ranged_attack_distance(9185, "CROSSBOW", 10), 10)
        self.assertEqual(ranged_attack_distance(9185, "CROSSBOW", 0), 7)
        self.assertEqual(bolt_effect_chance_multiplier(34681, "CROSSBOW"), 0.5)
        self.assertEqual(bolt_effect_chance_multiplier(9185, "CROSSBOW"), 1)
        self.assertEqual(bolt_effect_chance_multiplier(9185, "SHORTBOW"), 0)
        self.assertTrue(uses_melee_strength(29000))
        self.assertEqual(ITEM_ATTACK_SPEEDS[29000], 4)
        self.assertFalse(uses_melee_strength(9185))
