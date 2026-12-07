from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump


class WeaponAttackAnimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def test_colossal_blade_gets_shared_two_handed_weapon_styles(self):
        self.assertEqual(self.equipment.weapon_fx(27021).category, "TwoHandedSword")
        for child, attack_type, sequence in ((0, "slash", 407), (2, "crush", 406), (3, "slash", 407)):
            self.assertEqual(self.equipment.stance_type_style(27021, child)[0], attack_type)
            self.assertEqual(
                self.equipment.weapon_attack_animation(27021, child, attack_type, against_npc=True),
                sequence,
            )

    def test_soulreaper_uses_an_item_override_per_attack_type(self):
        self.assertEqual(self.equipment.weapon_attack_animation(28338, 0, "slash", against_npc=True), 10171)
        self.assertEqual(self.equipment.weapon_attack_animation(28338, 2, "crush", against_npc=True), 10172)

    def test_longrange_uses_button_three_and_npc_profile(self):
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 3, "range", against_npc=True), 7552)
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 3, "range", against_npc=False), 4230)
        # Crossbows do not have a style on button two.
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 2, "range", against_npc=True), 422)

    def test_ranged_item_override_wins_over_bow_profile(self):
        self.assertEqual(self.equipment.weapon_attack_animation(27610, 3, "range", against_npc=True), 9858)

    def test_obligator_has_its_revision_243_weapon_category(self):
        self.assertEqual(self.equipment.weapon_fx(34715).category, "ExtendingChainmace")
        self.assertEqual(self.equipment.weapon_attack_animation(34715, 0, "crush", against_npc=True), 15123)
