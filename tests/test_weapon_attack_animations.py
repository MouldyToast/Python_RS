from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.combat.combat_commons import AttackStyle, AttackType, CombatState
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style, get_attack_type
from api.combat.combat_scripts.combat_nvp import _player_block_anim
from api.combat.combat_scripts.combat_pvn import _player_attack_mode
from api.combat.combat_formulas.pvn_formulas import RangedAccuracyOperations, RangedMaxHitOperations
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_RANGED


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

    def test_shared_crossbow_style_resolves_slot_and_launch_sound(self):
        session = SimpleNamespace(worn=[None] * 14, varps=SimpleNamespace(get_varp=lambda _: 3))
        session.worn[3] = (9185, 1)
        longrange = self.equipment.ranged_fight_style(9185, 3)
        self.assertEqual(tuple(longrange), (3, "longrange", "heavy", 2695))
        self.assertEqual(get_attack_type(session, self.equipment), AttackType.Heavy)
        self.assertEqual(get_attack_style(session, self.equipment), AttackStyle.LongrangeRanged)
        accurate = self.equipment.ranged_fight_style(9185, 2)
        self.assertEqual(tuple(accurate), (0, "accurate", "heavy", 2695))
        self.assertEqual(self.equipment.weapon_attack_animation(9185, accurate.child, "range", against_npc=True),
                         7552)

    def test_ranged_profiles_supply_dart_and_venator_launch_sounds(self):
        self.assertEqual(tuple(self.equipment.ranged_fight_style(806, 1)), (1, "rapid", "light", 2696))
        self.assertEqual(tuple(self.equipment.ranged_fight_style(27610, 3)), (3, "longrange", "standard", 6797))

    def test_pvn_range_uses_item_cache_and_interface_in_order(self):
        for item, base, longrange in (
            (29000, 6, 8),  # Atlatl profile overrides cache range 5
            (4214, 10, 10),  # Crystal bow item profile with absent cache range
            (27610, 6, 8),  # Venator cache range overrides shortbow profile
            (9185, 7, 9),  # Rune crossbow
            (11235, 10, 10),  # Dark bow at the cap
        ):
            for child, distance in ((0, base), (1, base), (2, base), (3, longrange)):
                with self.subTest(item=item, child=child):
                    session = SimpleNamespace(
                        worn=[None] * 14,
                        varps=SimpleNamespace(get_varp=lambda _: child, get_varbit=lambda _: 0),
                    )
                    session.worn[3] = (item, 1)
                    self.assertEqual(
                        _player_attack_mode(self.equipment, {}, session, CombatState()),
                        ("ranged", distance),
                    )
        with patch.object(self.equipment.defs.objs[9185], "param_int", return_value=0):
            equipment = EquipmentDefs(self.equipment.defs)
            self.assertEqual(equipment.weapon_fx(9185).attack_range, 7)

    def test_ranged_formulas_use_the_resolved_style(self):
        session = SimpleNamespace(stats={STAT_RANGED: (99, 0)}, worn=[None] * 14)
        with (
            patch("api.combat.combat_formulas.pvn_formulas.ranged_attack_prayer_pct", return_value=100),
            patch("api.combat.combat_formulas.pvn_formulas.ranged_strength_prayer_pct", return_value=100),
        ):
            for operations in (RangedAccuracyOperations, RangedMaxHitOperations):
                self.assertEqual(operations.calculate_effective_ranged(session, "accurate"), 110)
                self.assertEqual(operations.calculate_effective_ranged(session, "rapid"), 107)

    def test_ranged_item_override_wins_over_bow_profile(self):
        self.assertEqual(self.equipment.weapon_attack_animation(27610, 3, "range", against_npc=True), 9858)

    def test_obligator_has_its_revision_243_weapon_category(self):
        self.assertEqual(self.equipment.weapon_fx(34715).category, "ExtendingChainmace")
        self.assertEqual(self.equipment.weapon_attack_animation(34715, 0, "crush", against_npc=True), 15123)

    def test_banner_uses_revision_243_tab_and_shared_xp_on_pound(self):
        session = SimpleNamespace(worn=[None] * 14, varps=SimpleNamespace(get_varp=lambda _: 2))
        session.worn[3] = (4037, 1)
        self.assertEqual(self.equipment.stance_type_style(4037, 2), ("crush", "controlled"))
        self.assertEqual(get_attack_type(session, self.equipment), AttackType.Crush)
        self.assertEqual(get_attack_style(session, self.equipment), AttackStyle.ControlledMelee)
        self.assertEqual(self.equipment.weapon_attack_animation(4037, 2, "crush", against_npc=True), 1428)

    def test_keris_partisan_inherits_shared_attack_and_sound(self):
        self.assertEqual(self.equipment.weapon_fx(25979).category, "Partisan")
        self.assertEqual(self.equipment.stance_type_style(25979, 0), ("stab", "accurate"))
        self.assertEqual(self.equipment.weapon_attack_animation(25979, 0, "stab", against_npc=True), 381)
        self.assertEqual(self.equipment.melee_attack_sound(25979, 0), 2562)
        self.assertEqual(self.equipment.melee_attack_sound(13652, 0), 4139)

    def test_live_block_resolves_imported_weapon_and_shield_sequences(self):
        session = SimpleNamespace(worn=[None] * 14)
        session.worn[3] = (27021, 1)
        self.assertEqual(_player_block_anim(self.equipment, session), 410)
        self.assertEqual(self.equipment.weapon_fx(27021).block_anim, 410)
        session.worn[3] = (4151, 1)
        session.worn[5] = (12954, 1)
        self.assertEqual(_player_block_anim(self.equipment, session), 4177)
        session.worn[5] = (1187, 1)
        self.assertEqual(_player_block_anim(self.equipment, session), 424)
