"""Data integrity and real consumers of the shared worn-equipment groups."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_commons.types import Spellbook
from api.combat.combat_formulas.combat_attributes import (
    CombatMagicAttributeCollector, CombatRangedAttributeCollector,
    CombatRangedAttributes, CombatSpellAttributes, CombatStaffAttributes,
)
from api.combat.combat_formulas.pvn_formulas import (
    MagicAccuracyOperations, RangedAccuracyOperations, RangedMaxHitOperations,
)
from api.combat.combat_weapon.combat_equipment import (
    EquipmentDefs, WEARPOS_FRONT, WEARPOS_HANDS, WEARPOS_HAT, WEARPOS_LEGS,
    WEARPOS_RIGHTHAND, WEARPOS_TORSO, PARAM_MAGIC_DAMAGE, magic_damage_bonus_base,
    offensive_magic_bonus, offensive_magic_bonus_raw,
)
from api.combat.ranged.ranged_data import BOW_OF_FAERDHINEN_ARROWS
from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.equipment_group_definitions import (
    EQUIPMENT_GROUPS_PATH, _parse_equipment_groups, load_equipment_groups,
)
from api.player.worn import equipment_checks as checks
from content.items.tumekens_shadow import TUMEKENS_SHADOW


class EquipmentGroupDefinitionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.objs = _parse_config_dump(dump)
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=cls.objs))
        cls.groups = load_equipment_groups()
        cls.magic = CombatMagicAttributeCollector(cls.equipment)
        cls.ranged = CombatRangedAttributeCollector(cls.equipment)

    def session(self, **gear):
        slots = {"hat": WEARPOS_HAT, "body": WEARPOS_TORSO, "legs": WEARPOS_LEGS,
                 "weapon": WEARPOS_RIGHTHAND, "gloves": WEARPOS_HANDS, "amulet": WEARPOS_FRONT}
        worn = [None] * 14
        for slot, item in gear.items():
            worn[slots[slot]] = (item, 1) if item is not None else None
        return SimpleNamespace(worn=worn, username="equipment-test",
                               varps=SimpleNamespace(get_varbit=lambda _: 0))

    def test_catalogue_is_revision_243_and_shares_crystal_registrations(self):
        data = json.loads(EQUIPMENT_GROUPS_PATH.read_text(encoding="utf-8"))
        self.assertEqual((data["revision"], data["cache"]), (243, 2796))
        self.assertEqual(len(self.groups), 22)
        self.assertEqual(sum(map(len, self.groups.values())), 94)
        self.assertEqual(sum(len(group["items"]) for group in data["groups"]), 83)
        for group in data["groups"]:
            for row in group["items"]:
                self.assertEqual(self.objs[row["id"]].sym_name, row["symbol"])
        self.assertEqual(self.groups["crystal_bows"], {23983, *BOW_OF_FAERDHINEN_ARROWS})
        self.assertIs(load_equipment_groups(), self.groups)
        with self.assertRaises(TypeError):
            self.groups["new_group"] = frozenset()

    def test_invalid_catalogue_records_rejected(self):
        row = {"name": "example", "items": [{"id": 1, "symbol": "example"}]}
        for groups in ([row, row],
                       [{**row, "items": row["items"] * 2}],
                       [{**row, "includeRangedRegistration": "unknown"}],
                       [{**row, "items": []}],
                       [{**row, "items": [{"id": True, "symbol": "example"}]}]):
            with self.subTest(groups=groups):
                with self.assertRaises(ValueError):
                    _parse_equipment_groups({"revision": 243, "cache": 2796, "groups": groups})
        with self.assertRaises(ValueError):
            _parse_equipment_groups({"revision": 239, "cache": 2796, "groups": [row]})

    def test_crystal_bow_and_armour_attributes_reach_ranged_collector(self):
        for bow in self.groups["crystal_bows"]:
            session = self.session(weapon=bow, hat=27705, body=27709, legs=27773)
            attrs = self.ranged.collect(session, "standard", "rapid")
            self.assertTrue({CombatRangedAttributes.CrystalBow,
                             CombatRangedAttributes.CrystalHelm,
                             CombatRangedAttributes.CrystalBody,
                             CombatRangedAttributes.CrystalLegs} <= attrs)
        session = self.session(weapon=25862, hat=23973, body=23977, legs=23981)
        self.assertFalse(self.ranged.collect(session, "standard", "rapid"))
        for group, attribute in (("twisted_bows", CombatRangedAttributes.TwistedBow),
                                 ("dragon_hunter_crossbows", CombatRangedAttributes.DragonHunterCrossbow)):
            for weapon in self.groups[group]:
                self.assertIn(attribute, self.ranged.collect(
                    self.session(weapon=weapon), "standard", "rapid"))

    def test_void_formula_and_magic_bonus_paths_preserve_mixed_set_behavior(self):
        elite = self.session(hat=26475, body=27003, legs=27004, gloves=27002)
        mixed = self.session(hat=24184, body=13072, legs=8840, gloves=8842)
        incomplete = self.session(hat=11664, body=13072, legs=13073)
        self.assertEqual(RangedAccuracyOperations._offensive_void_bonus(elite), 1.1)
        self.assertEqual(RangedMaxHitOperations._void_bonus(elite), 1.125)
        self.assertEqual(RangedAccuracyOperations._offensive_void_bonus(mixed), 1.1)
        self.assertEqual(RangedMaxHitOperations._void_bonus(mixed), 1.0)
        self.assertEqual(RangedMaxHitOperations._void_bonus(incomplete), 1.0)
        mage = self.session(hat=27005, body=27003, legs=27004, gloves=27002)
        self.assertEqual(MagicAccuracyOperations._offensive_void_bonus(mage), 1.45)
        raw = sum(self.equipment.param(item[0], PARAM_MAGIC_DAMAGE) for item in mage.worn if item)
        self.assertEqual(magic_damage_bonus_base(self.equipment, mage), raw + 50)
        mage.worn[WEARPOS_HANDS] = None
        self.assertEqual(MagicAccuracyOperations._offensive_void_bonus(mage), 1.0)

    def test_magic_staff_and_ahrim_collectors(self):
        roll = SimpleNamespace(randrange=lambda _: 0)
        for weapon in self.groups["smoke_staves"]:
            attrs = self.magic.spell_collect(self.session(weapon=weapon), 4176,
                                             Spellbook.Standard, False, roll)
            self.assertIn(CombatSpellAttributes.SmokeStaff, attrs)
        shadow = self.session(weapon=TUMEKENS_SHADOW, hat=26241)
        self.assertEqual(TUMEKENS_SHADOW, checks.TUMEKENS_SHADOW)
        self.assertIn(CombatStaffAttributes.TumekensShadow, self.magic.staff_collect(shadow, roll))
        self.assertEqual(offensive_magic_bonus(self.equipment, shadow),
                         3 * offensive_magic_bonus_raw(self.equipment, shadow))
        self.assertNotIn(CombatStaffAttributes.TumekensShadow,
                         self.magic.staff_collect(self.session(weapon=27277), roll))
        ahrim = self.session(hat=4856, body=4869, legs=4876, weapon=4865, amulet=12851)
        self.assertIn(CombatSpellAttributes.AhrimPassive,
                      self.magic.spell_collect(ahrim, 4176, Spellbook.Standard, False, roll))
        ahrim.worn[WEARPOS_HAT] = (4708, 1)  # Existing pristine variant exclusion.
        self.assertNotIn(CombatSpellAttributes.AhrimPassive,
                         self.magic.spell_collect(ahrim, 4176, Spellbook.Standard, False, roll))
        self.assertTrue(checks.is_virtus_mask((30437, 1)))
        self.assertTrue(checks.is_virtus_robe_top((30439, 1)))
        self.assertTrue(checks.is_virtus_robe_bottom((30441, 1)))
        self.assertFalse(checks.is_virtus_mask(None))

    def test_virtus_bonus_still_reaches_equipment_stats_interface(self):
        for hat, body, legs in ((26241, 26243, 26245), (30437, 30439, 30441)):
            session = self.session(hat=hat, body=body, legs=legs)
            self.assertEqual(magic_damage_bonus_base(self.equipment, session), 60)
            texts = equipment_bonus_texts(SimpleNamespace(equipment=self.equipment), session)
            self.assertIn("Magic DMG: +15.0%", texts.values())
