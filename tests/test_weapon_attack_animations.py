from pathlib import Path
from tests.movement_fixture import session_player
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.combat.combat_commons import AttackStyle, AttackType, CombatState
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_scripts.combat_attack_resolver import get_attack_style, get_attack_type
from api.combat.combat_scripts.combat_nvp import _player_block_anim
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, _swing, swing_ranged
from api.combat.pvn_combat import PvNCombat
from api.route.ray_cast_validator import RayCastValidator
from engine.map.coord_grid import CoordGrid
from api.combat.combat_formulas.pvn_formulas import RangedAccuracyOperations, RangedMaxHitOperations
from api.combat.combat_weapon.combat_equipment import (
    EquipmentDefs, PARAM_ATTACK_SLASH, PARAM_RANGED_STRENGTH, WEARPOS_QUIVER,
    WEARPOS_RIGHTHAND, worn_bonuses,
)
from api.combat.combat_manager.special_attack_manager import _ranged_setup
from content.combat.spec_attacks import try_spec_attack
from api.inv_plugin.combat_equipment_ops import _update_combat_tab
from api.parsers.entity_defs import _parse_config_dump
from api.player.worn.equipment_checks import is_crystal_bow
from api.stats.stats import STAT_RANGED
from engine.game.ground_obj import GroundObjRegistry
from content.items.blade_of_saeldor import BLADE
from content.items.bow_of_faerdhinen import BOW
from engine.game.item import item_meta, item_stack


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

    def test_unavailable_style_uses_first_valid_child_for_sound_and_animation(self):
        for item, child, expected_seq, expected_sound in (
            (6082, 0, 422, 2566), (6082, 1, 423, 2565), (6082, 2, 422, 2566),
            (21015, 3, 7507, 2503), (3204, 2, 440, 2549),
        ):
            with self.subTest(item=item, child=child):
                self.assertEqual(self.equipment.weapon_attack_animation(
                    item, child, "crush", against_npc=True), expected_seq)
                self.assertEqual(self.equipment.melee_attack_sound(item, child), expected_sound)
        self.assertIsNone(self.equipment.melee_fight_style(6082, 0))
        self.assertIsNone(self.equipment.melee_fight_style(21015, 3))

    def test_interface_presentation_does_not_require_a_ranged_registration(self):
        for item, seq in ((34772, 426), (818, 806), (31575, 5061)):
            self.assertEqual(self.equipment.weapon_fx(item).category, "Unarmed")
            self.assertEqual(self.equipment.weapon_attack_animation(item, 0, "range", against_npc=True), seq)

    def test_longrange_uses_button_three_and_npc_profile(self):
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 3, "range", against_npc=True), 7552)
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 3, "range", against_npc=False), 4230)
        # Crossbows do not have a style on button two.
        self.assertEqual(self.equipment.weapon_attack_animation(9185, 2, "range", against_npc=True), 7552)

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

    def test_imported_melee_categories_use_the_tab_and_fight_type(self):
        for item, category, sound in (
            (20785, 2, 2567),  # LMS dragon warhammer
            (30597, 2, 2567),  # Bronze collection staff has no cache attack rate
            (9044, 13, 2556),  # Legacy Pharaoh's sceptre when already worn
        ):
            session = SimpleNamespace(worn=[None] * 14, varps=Mock(get_varp=lambda _: 3))
            session.worn[WEARPOS_RIGHTHAND] = (item, 1)
            context = SimpleNamespace(equipment=self.equipment, varbit_weapon_category=357,
                                      comp_combat_title=None, comp_combat_category=None)
            with self.subTest(item=item):
                _update_combat_tab(context, session)
                session.varps.set_varbit.assert_called_once_with(357, category)
                self.assertEqual(get_attack_type(session, self.equipment), AttackType.Crush)
                self.assertEqual(get_attack_style(session, self.equipment), AttackStyle.DefensiveMelee)
                self.assertEqual(self.equipment.weapon_attack_animation(item, 3, "crush", against_npc=True), 401)
                self.assertEqual(self.equipment.melee_attack_sound(item, 3), sound)
                self.assertEqual(self.equipment.weapon_fx(item).speed, 6)
        for item in (4962, 9045, 16176):
            self.assertEqual(self.equipment.weapon_fx(item).category, "Unarmed")

    def test_wieldable_banners_use_all_four_tsps_fight_types(self):
        styles = (
            (0, "stab", AttackType.Stab, AttackStyle.AccurateMelee, 1428, 2549),
            (1, "slash", AttackType.Slash, AttackStyle.AggressiveMelee, 1428, 2548),
            (2, "crush", AttackType.Crush, AttackStyle.ControlledMelee, 1428, 2547),
            (3, "stab", AttackType.Stab, AttackStyle.DefensiveMelee, 1429, 2549),
        )
        for item in (25056, 25822, 28702, 30430, 33299):
            session = SimpleNamespace(worn=[None] * 14, varps=Mock())
            session.worn[WEARPOS_RIGHTHAND] = (item, 1)
            context = SimpleNamespace(equipment=self.equipment, varbit_weapon_category=357,
                                      comp_combat_title=None, comp_combat_category=None)
            _update_combat_tab(context, session)
            session.varps.set_varbit.assert_called_once_with(357, 25)
            self.assertEqual(self.equipment.weapon_fx(item).speed, 5)
            for child, attack_type, bonus_type, xp_style, animation, sound in styles:
                with self.subTest(item=item, child=child):
                    session.varps.get_varp.return_value = child
                    self.assertEqual(get_attack_type(session, self.equipment), bonus_type)
                    self.assertEqual(get_attack_style(session, self.equipment), xp_style)
                    self.assertEqual(self.equipment.weapon_attack_animation(
                        item, child, attack_type, against_npc=True), animation)
                    self.assertEqual(self.equipment.melee_attack_sound(item, child), sound)

    def test_scorching_bow_uses_quiver_arrows_and_its_own_launch_sound(self):
        session = SimpleNamespace(worn=[None] * 14, varps=Mock(get_varbit=lambda _: 0))
        weapon = 29591
        session.worn[WEARPOS_RIGHTHAND] = (weapon, 1)
        self.assertEqual(self.equipment.combat_tab_category(weapon), "Bow")
        self.assertEqual(self.equipment.weapon_fx(weapon).speed, 5)
        for child, xp_style in ((0, AttackStyle.AccurateRanged), (1, AttackStyle.RapidRanged),
                                (3, AttackStyle.LongrangeRanged)):
            session.varps.get_varp.return_value = child
            self.assertEqual(get_attack_style(session, self.equipment), xp_style)
            self.assertEqual(_player_attack_mode(self.equipment, session, CombatState()), ("ranged", 10))
            self.assertEqual(self.equipment.weapon_attack_animation(
                weapon, child, "range", against_npc=True), 426)
            self.assertEqual(self.equipment.ranged_fight_style(weapon, child).launch_sound, 2702)
        for arrow in (882, 4160, 21334, 11212, 33595):
            self.assertTrue(check_ammo(self.equipment, session, weapon, (arrow, 1)))
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            self.assertFalse(check_ammo(self.equipment, session, weapon, (9140, 1)))
            self.assertFalse(check_ammo(self.equipment, session, weapon, None))

    def test_faerdhinen_bows_use_the_weapon_slot_and_pay_after_the_roll(self):
        for bow, quiver, child, travel, launch, speed, final_charge in (
            (27187, None, 1, 1887, 1888, 4, False),
            (33021, (11212, 1), 3, 1922, 1923, 5, False),
            (25865, (11212, 1), 1, 1887, 1888, 4, True),
        ):
            session = SimpleNamespace(
                username="archer", slot_id=0, cur_x=3200, cur_z=3200,
                varps=Mock(get_varp=lambda _: child, get_varbit=lambda _: 0), worn=[None] * 14,
            )
            weapon = (bow, 1)
            if final_charge:
                weapon = BOW.with_charges(item_stack(bow, 1, {"test": True}), 1, 1999)
            session.worn[WEARPOS_RIGHTHAND] = weapon
            session.worn[WEARPOS_QUIVER] = quiver
            state = CombatState()
            npc = SimpleNamespace(slot_id=1, type_id=1, size=1, level=0, cur_x=3210,
                                  cur_z=3200, hp=10, name="Target", last_combat=0, retaliate_queue=[])
            npc_combat = Mock()
            npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 1
            def roll_accuracy(*_args, **_kwargs):
                self.assertIs(session.worn[WEARPOS_RIGHTHAND], weapon)
                return False

            npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.side_effect = roll_accuracy
            path = "api.combat.combat_scripts.combat_pvn."
            with (
                self.subTest(bow=bow),
                patch(path + "_play_player_anim") as animate,
                patch(path + "_play_npc_anim"),
                patch(path + "_send_player_spotanim") as spotanim,
                patch(path + "_synth_sound") as sound,
                patch(path + "_broadcast_proj_anim") as broadcast,
                patch(path + "add_ranged_xp"),
                patch(path + "spend_quiver_shot") as spend_quiver,
            ):
                self.assertTrue(is_crystal_bow(session.worn[WEARPOS_RIGHTHAND]))
                self.assertEqual(worn_bonuses(self.equipment, session)[PARAM_RANGED_STRENGTH], 106)
                self.assertEqual(self.equipment.combat_tab_category(bow), "Bow")
                self.assertEqual(_player_attack_mode(self.equipment, session, state), ("ranged", 10))
                self.assertEqual(swing_ranged(self.equipment, npc_combat, session, state, npc, 100),
                                 not final_charge)
                self.assertEqual(animate.call_args.args[2], 426)
                self.assertEqual(broadcast.call_args.args[1].spotanim, travel)
                spotanim.assert_called_once_with(session, launch, height=100, delay=0)
                sound.assert_called_once_with(session, 2702)
                self.assertEqual(state.pending_hits[0].delay, 4)
                self.assertEqual(state.action_delay, 100 + speed)
                if final_charge:
                    inactive = session.worn[WEARPOS_RIGHTHAND]
                    self.assertEqual(inactive, (25862, 1))
                    self.assertEqual(item_meta(inactive), {
                        BOW.charges_key: {"charges": 0, "used": 2000},
                        "test": True,
                    })
                else:
                    self.assertIs(session.worn[WEARPOS_RIGHTHAND], weapon)
                self.assertEqual(session.worn[WEARPOS_QUIVER], quiver)
                spend_quiver.assert_not_called()

        self.assertEqual(self.equipment.combat_tab_category(25862), "Bow")
        self.assertEqual(self.equipment.weapon_fx(25862).category, "Unarmed")

    def test_saeldor_spends_before_the_roll_and_converts_after_queuing(self):
        session = SimpleNamespace(
            worn=[None] * 14, varps=Mock(get_varp=lambda _: 1),
            username="swordsman", slot_id=0, stats=[[99]] * 24,
        )
        session.worn[WEARPOS_RIGHTHAND] = BLADE.with_charges((BLADE.charged, 1), 1, 999)
        npc = SimpleNamespace(slot_id=1, type_id=1, last_combat=0, hp=10,
                              name="Target", retaliate_queue=[])
        npc_combat = Mock()
        state = CombatState()
        context = object()
        module = "api.combat.combat_scripts.combat_pvn."

        def miss(*_args):
            blade = session.worn[WEARPOS_RIGHTHAND]
            self.assertEqual(blade[0], BLADE.charged)
            self.assertEqual(BLADE.charges_of(blade), 0)
            self.assertEqual(worn_bonuses(self.equipment, session)[PARAM_ATTACK_SLASH], 100)
            return 0

        def refresh_after_hit(*_args, **_kwargs):
            self.assertEqual(session.worn[WEARPOS_RIGHTHAND][0], BLADE.inactive)
            self.assertEqual(len(state.pending_hits), 1)
            self.assertEqual(state.pending_hits[0].damage, 0)

        with (
            patch(module + "_play_player_anim") as animate,
            patch(module + "_play_npc_anim"),
            patch(module + "_synth_sound") as sound,
            patch(module + "add_combat_xp"),
            patch("api.combat.method.impl.melee_combat_method.melee_attack_prayer_pct", return_value=0),
            patch("api.combat.method.impl.melee_combat_method.melee_strength_prayer_pct", return_value=0),
            patch("api.combat.method.impl.melee_combat_method.npc_defence_roll", return_value=1),
            patch(module + "hit_chance", side_effect=miss),
            patch("api.combat.method.impl.melee_combat_method.npc_effective_level", return_value=1),
            patch("api.inv_plugin.combat_equipment_ops.after_equipment_change",
                  side_effect=refresh_after_hit) as refresh,
        ):
            self.assertTrue(_swing(self.equipment, npc_combat, session, state, npc, 100,
                                   equip_ctx=context))
            self.assertEqual(state.action_delay, 104)
            self.assertEqual(animate.call_args.args[2], 390)
            self.assertEqual(sound.call_args.args[1], 2500)
            self.assertEqual(self.equipment.combat_tab_category(BLADE.inactive), "SlashSword")
            refresh.assert_called_once_with(context, session, preserve_special=True)
        blade = session.worn[WEARPOS_RIGHTHAND]
        self.assertEqual(item_meta(blade)[BLADE.charges_key], {"charges": 0, "used": 1000})
        self.assertEqual(worn_bonuses(self.equipment, session)[PARAM_ATTACK_SLASH], 0)

    def test_shortbow_registrations_apply_tsps_ammo_limits(self):
        for weapon, accepted, rejected in (
            (20401, 20600, 21326),  # LMS yew and LMS rune arrows
            (20403, 20388, 892),    # LMS maple and LMS adamant arrows
            (20558, 21326, 11212),
            (28794, 21334, 11212),  # Poisoned amethyst arrows
            (30434, 11212, 9144),
            (30436, 33595, 9144),
            (33245, 33595, 9144),
        ):
            with self.subTest(weapon=weapon), patch("api.combat.combat_manager.ranged_ammo._msg"):
                self.assertTrue(check_ammo(self.equipment, None, weapon, (accepted, 1)))
                self.assertFalse(check_ammo(self.equipment, None, weapon, (rejected, 1)))
                self.assertFalse(check_ammo(self.equipment, None, weapon, None))
                self.assertIsNotNone(self.equipment.ammo_fx(accepted)[0])
        with patch("api.combat.combat_manager.ranged_ammo._msg") as message:
            self.assertFalse(check_ammo(self.equipment, None, 16888, (882, 1)))
            message.assert_called_once_with(None, "Your crystal bow has no charges left.")

    def test_wieldable_staff_variants_get_the_imported_tab_and_style(self):
        for item, category, speed, first_type in (
            (20553, "Staff", 4, AttackType.Crush),
            (20556, "Staff", 4, AttackType.Crush),
            (20560, "Staff", 4, AttackType.Crush),
            (30070, "Staff", 4, AttackType.Crush),
            (33035, "BladedStaff", 4, AttackType.Stab),
            (33036, "BladedStaff", 4, AttackType.Stab),
        ):
            with self.subTest(item=item):
                session = SimpleNamespace(worn=[None] * 14, varps=Mock(get_varp=lambda _: 0))
                session.worn[WEARPOS_RIGHTHAND] = (item, 1)
                self.assertEqual(self.equipment.combat_tab_category(item), category)
                self.assertEqual(self.equipment.weapon_fx(item).speed, speed)
                self.assertEqual(get_attack_type(session, self.equipment), first_type)
                self.assertEqual(get_attack_style(session, self.equipment), AttackStyle.AccurateMelee)
                self.assertEqual(self.equipment.melee_attack_sound(item, 0), 2556)
        for item in (4866, 4938, 30574):
            self.assertEqual(self.equipment.weapon_fx(item).category, "Unarmed")

    def test_crossbow_registrations_select_ammunition_and_fire_their_profiles(self):
        for weapon, ammo, distance, reach, sequence, expected, delay in (
            (11165, 877, 4, 7, 7552, (27, 66, 155, 146, 11), 3),
            (11167, 877, 4, 7, 7552, (27, 66, 155, 146, 11), 3),
            (28053, 21905, 7, 9, 7552, (27, 81, 155, 146, 11), 3),
            (33460, 27192, 7, 9, 7552, (27, 81, 155, 146, 11), 3),
            (33251, 21946, 9, 10, 7555, (3738, 105, 145, 124, 70), 4),
        ):
            session = SimpleNamespace(
                username="archer", slot_id=0, cur_x=3200, cur_z=3200,
                varps=Mock(get_varp=lambda _: 3, get_varbit=lambda _: 0), worn=[None] * 14,
            )
            session.worn[WEARPOS_RIGHTHAND] = (weapon, 1)
            session.worn[WEARPOS_QUIVER] = (ammo, 1)
            state = CombatState()
            npc = SimpleNamespace(slot_id=1, type_id=1, size=1, level=0, cur_x=3200 + distance,
                                  cur_z=3200, hp=10, name="Target", last_combat=0, retaliate_queue=[])
            npc_combat = Mock()
            npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 1
            npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = False
            module = "api.combat.combat_scripts.combat_pvn."
            with (
                self.subTest(weapon=weapon),
                patch(module + "_play_player_anim") as animate,
                patch(module + "_play_npc_anim"),
                patch(module + "_synth_sound") as sound,
                patch(module + "_broadcast_proj_anim") as broadcast,
                patch(module + "add_ranged_xp"),
                patch("api.player_output.output._send_inv"),
                patch("api.combat.combat_manager.ranged_ammo._msg") as message,
                patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
                patch("content.combat.enchanted_bolts.random", Mock(random=lambda: 1.0)),
            ):
                self.assertEqual(self.equipment.combat_tab_category(weapon), "Crossbow")
                self.assertEqual(_player_attack_mode(self.equipment, session, state), ("ranged", reach))
                self.assertEqual(get_attack_type(session, self.equipment), AttackType.Heavy)
                self.assertFalse(check_ammo(self.equipment, session, weapon, (882, 1)))
                if weapon in (11165, 11167):
                    self.assertFalse(check_ammo(self.equipment, session, weapon, (9140, 1)))
                    self.assertTrue(check_ammo(self.equipment, session, weapon, (6062, 1)))
                else:
                    self.assertTrue(check_ammo(self.equipment, session, weapon, (21316, 1)))
                    self.assertTrue(check_ammo(self.equipment, session, weapon, (21928, 1)))
                message.reset_mock()
                self.assertTrue(swing_ranged(self.equipment, npc_combat, session, state, npc, 100))
                self.assertEqual(animate.call_args.args[2], sequence)
                projectile = broadcast.call_args.args[1]
                self.assertEqual((projectile.spotanim, projectile.end_time, projectile.start_height,
                                  projectile.end_height, projectile.progress), expected)
                sound.assert_called_once_with(session, 2695)
                self.assertEqual(state.pending_hits[0].delay, delay)
                self.assertEqual(state.action_delay, 106)
                self.assertIsNone(session.worn[WEARPOS_QUIVER])
                message.assert_not_called()
                self.assertFalse(check_ammo(self.equipment, None, weapon, None))
                message.assert_called_once_with(None, "There is no ammo left in your quiver.")

    def test_imported_interfaces_replace_unarmed_routing(self):
        for item, category, attack, seq in (
            (6605, "StabSword", "stab", 412), (20402, "SlashSword", "slash", 390),
            (20552, "Axe", "slash", 395), (20554, "StabSword", "stab", 386),
            (20555, "TwoHandedSword", "slash", 407), (20559, "TwoHandedSword", "slash", 407),
            (21206, "StabSword", "stab", 412), (34766, "StabSword", "stab", 412),
        ):
            with self.subTest(item=item):
                self.assertEqual(self.equipment.combat_tab_category(item), category)
                self.assertEqual(self.equipment.stance_type_style(item, 0)[0], attack)
                self.assertEqual(self.equipment.weapon_attack_animation(item, 0, attack, against_npc=True), seq)

    def test_powered_staff_category_without_a_generic_cast_sequence(self):
        for item in (11905, 28547, 28796, 33255):
            self.assertEqual(self.equipment.combat_tab_category(item), "PoweredStaff")
            self.assertIsNone(self.equipment.melee_fight_style(item, 0))
            self.assertIsNone(self.equipment.weapon_attack_animation(item, 0, "magic", against_npc=True))
            self.assertIsNone(self.equipment.melee_attack_sound(item, 0))

    def test_updated_item_overrides_by_attack_type_and_target(self):
        for item, child, attack, seq in (
            (28810, 0, "slash", 7004), (28810, 2, "crush", 3852),
            (28997, 0, "crush", 10989), (29850, 0, "crush", 10989),
            (6528, 0, "crush", 2661),
        ):
            for npc in (False, True):
                self.assertEqual(self.equipment.weapon_attack_animation(item, child, attack, against_npc=npc), seq)

    def test_historical_halberds_have_no_tsps_interface(self):
        for item in range(13080, 13102):
            self.assertEqual(self.equipment.weapon_fx(item), self.equipment.weapon_fx(None), item)
            self.assertEqual(self.equipment.combat_tab_category(item), "Unarmed")

    def combat_service(self, server, npc_combat=None):
        return PvNCombat(self.equipment, npc_combat, server.npc_world, None, None,
                         getattr(server, "weapon_registry", None), None, None, None, None, None,
                         RayCastValidator(server.npc_world.collision))

    def test_halberd_reach_checks_projectile_clipping_and_target_size(self):
        session = session_player(worn=[None] * 14, varps=Mock(get_varbit=lambda _: 0, get_varp=lambda _: 0),
                                 combat=CombatState(), cur_x=100, cur_z=100, cur_level=0)
        session.combat.target_index = 3
        session.combat.action_delay = 10
        npc = SimpleNamespace(slot_id=3, cur_x=97, cur_z=97, size=2)
        server = SimpleNamespace(npc_world=SimpleNamespace(collision=Mock()))
        for item in (3204, 23849, 23987, 28049, 33178):
            session.worn[3] = (item, 1)
            self.assertEqual(_player_attack_mode(self.equipment, session, session.combat), ("melee", 2))
            self.assertEqual(self.equipment.combat_tab_category(item), "Polearm")
        for x, clear, reaches in ((97, True, True), (97, False, False), (96, True, False)):
            npc.cur_x = x
            npc.coords = CoordGrid.from_coords(x, npc.cur_z)
            interaction = Mock()
            with patch.object(RayCastValidator, "has_line_of_sight", return_value=clear) as sight:
                self.combat_service(server).attack(session, npc, 1, interaction)
                if x == 97:
                    sight.assert_called_once_with(session.coords, npc.coords, dest_width=2, dest_length=2)
                else:
                    sight.assert_not_called()
            if reaches:
                interaction.keep_alive.assert_called_once_with(2)
            else:
                interaction.set_ap_range.assert_called_once_with(2)
                interaction.keep_alive.assert_not_called()
        session.worn[3] = (4151, 1)
        self.assertEqual(_player_attack_mode(self.equipment, session, session.combat), ("melee", 1))

    def test_bow_tab_can_exist_without_a_ranged_registration(self):
        for item in (28540, 28555, 31133, 34772):
            self.assertEqual(self.equipment.combat_tab_category(item), "Bow")
            self.assertEqual(self.equipment.weapon_fx(item).category, "Unarmed")

    def test_registered_self_ammo_flights_and_payment(self):
        path = "api.combat.combat_scripts.combat_pvn."
        for item, travel, launch, height in (
            (800, 36, 43, 163), (5635, 226, 232, 142), (5664, 215, 223, 163),
            (22810, 28, None, 163), (6522, 442, None, 163), (21207, 1319, 1320, 163),
            (27916, 1620, None, 163), (27912, 1623, 1624, 163), (11959, 1272, None, 163),
        ):
            with self.subTest(item=item):
                session = SimpleNamespace(
                    username="Thrower", worn=[None] * 14, slot_id=1, cur_x=3200,
                    cur_z=3200, varps=Mock(get_varp=lambda _: 1, get_varbit=lambda _: 0),
                )
                session.worn[WEARPOS_RIGHTHAND] = item_stack(item, 2, {"test": True})
                session.worn[WEARPOS_QUIVER] = (11212, 10)
                npc = SimpleNamespace(slot_id=3, type_id=1, cur_x=3203, cur_z=3200, level=0,
                                      size=1, name="Target", hp=10, last_combat=0, retaliate_queue=[])
                combat = Mock()
                combat._pvn_ranged_max_hit.get_max_hit.return_value = 1
                def roll(*args):
                    self.assertEqual(session.worn[WEARPOS_RIGHTHAND], (item, 2))
                    return False
                combat._pvn_ranged_accuracy.roll_ranged_accuracy.side_effect = roll
                state = CombatState()
                ground = GroundObjRegistry()
                with (
                    patch(path + "_play_player_anim"), patch(path + "_play_npc_anim"),
                    patch(path + "_synth_sound"), patch(path + "add_ranged_xp"),
                    patch(path + "_send_player_spotanim") as graphic,
                    patch(path + "_broadcast_proj_anim") as broadcast,
                    patch("api.player_output.output._send_inv"),
                    patch("api.combat.combat_manager.ranged_ammo.get_ground_objs", return_value=ground),
                    patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=20),
                ):
                    self.assertEqual(_player_attack_mode(self.equipment, session, state)[0], "ranged")
                    self.assertTrue(swing_ranged(self.equipment, combat, session, state, npc, 100))
                shot = broadcast.call_args.args[1]
                self.assertEqual((shot.spotanim, shot.start_height, shot.end_height, shot.start_time,
                                  shot.end_time, shot.angle, shot.progress), (travel, height, 146, 32, 47, 16, 64))
                self.assertEqual(state.pending_hits[0].delay, 2)
                self.assertEqual(state.action_delay, 99 + self.equipment.weapon_fx(item).speed)
                if launch is None:
                    graphic.assert_not_called()
                else:
                    graphic.assert_called_once_with(session, launch, height=100, delay=0)
                self.assertEqual(session.worn[WEARPOS_RIGHTHAND], (item, 1))
                self.assertEqual(item_meta(session.worn[WEARPOS_RIGHTHAND]), {"test": True})
                self.assertEqual(session.worn[WEARPOS_QUIVER], (11212, 10))
                if item == 11959:
                    self.assertFalse(ground._scheduled_drops)
                else:
                    drop, = ground._scheduled_drops
                    self.assertEqual(drop.spawn_tick, 102)

    def test_registered_launcher_limits_and_rejected_items(self):
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            for weapon, accepted, rejected in (
                (841, 884, 886), (861, 21326, 11212), (9705, 9706, 882),
                (2883, 4793, 4798), (4827, 4803, 11212), (4734, 4740, 9144),
                (4937, 4740, 8882), (8880, 8882, 9144), (10156, 10159, 877),
                (9174, 877, 9144), (23601, 9144, 21905), (31583, 806, 812),
            ):
                with self.subTest(weapon=weapon):
                    self.assertTrue(check_ammo(self.equipment, None, weapon, (accepted, 1)))
                    self.assertFalse(check_ammo(self.equipment, None, weapon, (rejected, 1)))
                    self.assertFalse(check_ammo(self.equipment, None, weapon, (accepted, 0)))
            self.assertFalse(check_ammo(self.equipment, None, 7170, (7170, 1)))
            self.assertFalse(check_ammo(self.equipment, None, 5635, (806, 1)))
            self.assertEqual(self.equipment.ammo_fx(4740), (27, None))
            self.assertEqual(self.equipment.ammo_fx(22810), (697, None))

    def test_dart_interface_weapons_fire_from_weapon_slot(self):
        for item, distance, sequence, spot, height, hit_delay in (
            (25857, 5, 806, 1936, 142, 2),   # Poisoned amethyst dart
            (28773, 7, 806, 41, 142, 3),     # Sage's axe
            (33716, 8, 7617, 3987, 163, 3),  # Blisterwood stake
        ):
            worn = [None] * 14
            worn[WEARPOS_RIGHTHAND] = (item, 1)
            worn[WEARPOS_QUIVER] = (11212, 10)
            session = SimpleNamespace(username="thrower", slot_id=0, cur_x=3200, cur_z=3200,
                                      varps=Mock(get_varp=lambda _: 3, get_varbit=lambda _: 0), worn=worn)
            npc = SimpleNamespace(slot_id=1, type_id=1, size=1, level=0, cur_x=3200 + distance,
                                  cur_z=3200, hp=10, name="Target", last_combat=0, retaliate_queue=[])
            npc_combat = Mock()
            npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 1
            npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = False
            state = CombatState()
            ctx = Mock()
            path = "api.combat.combat_scripts.combat_pvn."
            with (
                self.subTest(item=item),
                patch(path + "_play_player_anim") as animate,
                patch(path + "_play_npc_anim"),
                patch(path + "_synth_sound"),
                patch(path + "_send_player_spotanim"),
                patch(path + "_broadcast_proj_anim") as broadcast,
                patch(path + "add_ranged_xp"),
                patch("api.inv_plugin.combat_equipment_ops.after_equipment_change") as refresh,
                patch("api.combat.combat_manager.ranged_ammo._msg"),
                patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=1),
            ):
                self.assertEqual(self.equipment.combat_tab_category(item), "Thrown")
                self.assertEqual(_player_attack_mode(self.equipment, session, state), ("ranged", distance))
                self.assertEqual(get_attack_type(session, self.equipment), AttackType.Light)
                strength = sum(self.equipment.param(item, param) for param in (PARAM_RANGED_STRENGTH, 189))
                self.assertEqual(worn_bonuses(self.equipment, session)[PARAM_RANGED_STRENGTH], strength)
                self.assertTrue(swing_ranged(self.equipment, npc_combat, session, state, npc, 100, equip_ctx=ctx))
                animate.assert_called_once()
                self.assertEqual(animate.call_args.args[2], sequence)
                projectile = broadcast.call_args.args[1]
                self.assertEqual((projectile.spotanim, projectile.start_height, projectile.end_time),
                                 (spot, height, 32 + 5 * distance))
                self.assertEqual(state.pending_hits[0].delay, hit_delay)
                self.assertEqual(state.action_delay, 103)
                self.assertEqual(session.worn[WEARPOS_QUIVER], (11212, 10))
                if item == 28773:
                    self.assertEqual(session.worn[WEARPOS_RIGHTHAND], (item, 1))
                    refresh.assert_not_called()
                else:
                    self.assertIsNone(session.worn[WEARPOS_RIGHTHAND])
                    refresh.assert_called_once_with(ctx, session)

    def test_blowpipe_does_not_use_equipped_pipe_or_quiver_as_ammunition(self):
        for item in (12926, 28688, 30374):
            with self.subTest(item=item), patch("api.combat.combat_manager.ranged_ammo._msg"):
                session = SimpleNamespace(varps=Mock(get_varp=lambda _: 1), worn=[None] * 14)
                session.worn[WEARPOS_RIGHTHAND] = (item, 1)
                session.worn[WEARPOS_QUIVER] = (882, 10)
                self.assertEqual(self.equipment.combat_tab_category(item), "Thrown")
                self.assertFalse(swing_ranged(self.equipment, None, session, CombatState(), None, 100))
                self.assertIs(_ranged_setup(self.equipment, session, item), False)
                self.assertEqual(session.worn[WEARPOS_RIGHTHAND], (item, 1))
                self.assertEqual(session.worn[WEARPOS_QUIVER], (882, 10))
        session.worn[WEARPOS_RIGHTHAND] = (12926, 1)
        session.varps.get_varp = lambda key: 1000 if key == 300 else 1
        state = CombatState()
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            self.assertFalse(try_spec_attack(None, self.equipment, None, session, state,
                                             None, "ranged", 100))
        session.varps.set_varp.assert_not_called()
        self.assertEqual(state.action_delay, 0)

    def test_rosewood_uses_quiver_ammo_and_one_dart_for_rapid_burst(self):
        session = SimpleNamespace(
            username="archer", slot_id=0, cur_x=3200, cur_z=3200,
            varps=Mock(get_varp=lambda varp: 1000 if varp == 300 else 1),
            worn=[None] * 14,
        )
        session.worn[WEARPOS_RIGHTHAND] = (31583, 1)
        state = CombatState()
        npc = SimpleNamespace(slot_id=1, type_id=1, size=1, level=1, cur_x=3202,
                              cur_z=3200, hp=30, name="Target", last_combat=0, retaliate_queue=[])
        npc_combat = Mock()
        npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 8
        accuracy = npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy
        accuracy.side_effect = [False, True]
        ground = GroundObjRegistry()
        path = "api.combat.combat_scripts.combat_pvn."
        with (
            patch(path + "_play_player_anim") as animate,
            patch(path + "_play_npc_anim"),
            patch(path + "_synth_sound"),
            patch(path + "_send_player_spotanim") as spot,
            patch(path + "_broadcast_proj_anim") as broadcast,
            patch(path + "add_ranged_xp"),
            patch(path + "random.randint", return_value=6),
            patch("api.combat.combat_manager.ranged_ammo._msg") as message,
            patch("api.combat.combat_manager.ranged_ammo.get_ground_objs", return_value=ground),
            patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=25),
            patch("api.player_output.output._send_inv"),
        ):
            for wrong in (None, (882, 1), (25851, 1)):
                session.worn[WEARPOS_QUIVER] = wrong
                self.assertFalse(try_spec_attack(None, self.equipment, npc_combat, session,
                                                 state, npc, "ranged", 100))
            session.varps.set_varp.assert_not_called()
            self.assertFalse(broadcast.called)
            session.worn[WEARPOS_QUIVER] = item_stack(25849, 1, {"preset": True})
            self.assertEqual(worn_bonuses(self.equipment, session)[PARAM_RANGED_STRENGTH], 34)
            self.assertFalse(try_spec_attack(None, self.equipment, npc_combat, session,
                                             state, npc, "ranged", 100))
            session.varps.set_varp.assert_any_call(300, 750)
            self.assertEqual(state.action_delay, 102)
            self.assertEqual([call.args[2] for call in animate.call_args_list], [5061, 13145])
            spot.assert_called_once_with(session, 3486)
            broadcast.assert_called_once()
            projectile = broadcast.call_args.args[1]
            self.assertEqual((projectile.spotanim, projectile.start_height, projectile.end_height,
                              projectile.start_time, projectile.end_time), (1936, 142, 146, 32, 42))
            self.assertEqual([call.kwargs["special_multiplier"] for call in accuracy.call_args_list],
                             [0.8, 0.8])
            max_hit = npc_combat._pvn_ranged_max_hit.get_max_hit
            self.assertEqual([call.kwargs["special_multiplier"] for call in max_hit.call_args_list],
                             [1.1, 1.1])
            self.assertEqual([(hit.delay, hit.damage) for hit in state.pending_hits], [(2, 0), (3, 6)])
            self.assertEqual(session.worn[WEARPOS_RIGHTHAND], (31583, 1))
            self.assertIsNone(session.worn[WEARPOS_QUIVER])
            message.assert_called_with(session, "There is no ammo left in your quiver.")
            ground.tick(101)
            self.assertEqual(ground.find_at(3202, 3200, 1), [])
            ground.tick(102)
            dropped = ground.find(25849, 3202, 3200, 1, receiver="archer")
            self.assertEqual(dropped.meta, {"preset": True})

    def test_migrated_shortbow_swing_uses_the_registered_profile(self):
        for weapon, ammo, distance, mode, animation, cooldown, shot, delay in (
            (20403, 20388, 2, 1, 426, 3, (13, 41, 56, 16, 64), 2),
            (28794, 21326, 9, 3, 426, 4, (1384, 41, 91, 16, 64), 4),
            (30436, 11212, 8, 3, 426, 5, (2291, 31, 62, 255, 11), 3),
        ):
            session = SimpleNamespace(
                username="archer", slot_id=0, cur_x=3200, cur_z=3200,
                varps=Mock(get_varp=lambda _: mode, get_varbit=lambda _: 0), worn=[None] * 14,
            )
            session.worn[WEARPOS_RIGHTHAND] = (weapon, 1)
            session.worn[WEARPOS_QUIVER] = (ammo, 1)
            state = CombatState()
            npc = SimpleNamespace(slot_id=1, type_id=1, size=1, level=0, cur_x=3200 + distance,
                                  cur_z=3200, hp=10, name="Target", last_combat=0, retaliate_queue=[])
            npc_combat = Mock()
            npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 1
            npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = False
            path = "api.combat.combat_scripts.combat_pvn."
            with (
                self.subTest(weapon=weapon),
                patch(path + "_play_player_anim") as animate,
                patch(path + "_play_npc_anim"),
                patch(path + "_synth_sound"),
                patch(path + "_send_player_spotanim"),
                patch(path + "_broadcast_proj_anim") as broadcast,
                patch(path + "add_ranged_xp"),
                patch("api.player_output.output._send_inv"),
                patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
            ):
                expected_range = self.equipment.weapon_fx(weapon).attack_range + (2 if mode == 3 else 0)
                self.assertEqual(_player_attack_mode(self.equipment, session, state), ("ranged", expected_range))
                self.assertTrue(swing_ranged(self.equipment, npc_combat, session, state, npc, 100))
                self.assertEqual(animate.call_args.args[2], animation)
                projectile = broadcast.call_args.args[1]
                self.assertEqual((projectile.spotanim, projectile.start_time, projectile.end_time,
                                  projectile.angle, projectile.progress), shot)
                self.assertEqual(state.pending_hits[0].delay, delay)
                self.assertEqual(state.action_delay, 100 + cooldown)
                self.assertIsNone(session.worn[WEARPOS_QUIVER])

    def test_sunlight_crossbow_attack_click(self):
        # TSPS CombatFactory -> RangedData -> RangedCombatMethod, using
        # cache 2777 crossbow 28869 and bolts 28872 and 28878.
        for child, distance, ammo, cooldown, hit_delay in (
            (1, 8, (28872, 1), 3, 3),
            (3, 10, (28878, 2), 4, 4),
            (1, 8, (9144, 1), None, None),   # Runite bolts
            (1, 8, (22947, 1), None, None),  # Blessing without a projectile
            (1, 8, (28872, 0), None, None),
            (1, 8, None, None, None),
        ):
            with self.subTest(child=child, ammo=ammo):
                npc = SimpleNamespace(slot_id=3, type_id=1, name="Target", size=1, hp=50, level=0,
                                      cur_x=3200 + distance, cur_z=3200, retaliate_queue=[], last_combat=0)
                session = session_player(
                    username="hunter", slot_id=0, cur_x=3200, cur_z=3200, cur_level=0,
                    worn=[None] * 14, combat=CombatState(target_index=npc.slot_id),
                    varps=SimpleNamespace(get_varp=lambda varp: child if varp == 43 else 0,
                                          get_varbit=lambda _: 0, set_varbit=Mock()),
                    player_info_state=Mock(),
                )
                session.worn[WEARPOS_RIGHTHAND] = (28869, 1)
                session.worn[WEARPOS_QUIVER] = ammo
                context = SimpleNamespace(equipment=self.equipment, varbit_weapon_category=357,
                                          comp_combat_title=None, comp_combat_category=None)
                _update_combat_tab(context, session)
                session.varps.set_varbit.assert_called_once_with(357, 5)
                self.assertEqual(_player_attack_mode(self.equipment, session, session.combat),
                                 ("ranged", distance))

                server = SimpleNamespace(npc_world=SimpleNamespace(collision=None),
                                         weapon_registry=SimpleNamespace(get_ranged=lambda _: None))

                def max_hit(*_):
                    self.assertEqual(session.worn[WEARPOS_QUIVER], ammo)
                    return 1

                npc_combat = SimpleNamespace(
                    get=lambda _: SimpleNamespace(block_anim=424),
                    _pvn_ranged_accuracy=SimpleNamespace(roll_ranged_accuracy=lambda *_: True),
                    _pvn_ranged_max_hit=SimpleNamespace(get_max_hit=Mock(side_effect=max_hit)),
                )
                path = "api.combat.combat_scripts.combat_pvn."
                with (
                    patch(path + "_broadcast_proj_anim") as broadcast,
                    patch(path + "_send_player_spotanim") as launch,
                    patch(path + "_play_player_anim") as animate,
                    patch(path + "_play_npc_anim"),
                    patch(path + "_synth_sound") as sound,
                    patch(path + "add_ranged_xp") as xp,
                    patch("api.combat.combat_manager.ranged_ammo._msg") as message,
                    patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=1),
                    patch("api.player_output.output._send_inv") as send_inv,
                ):
                    self.combat_service(server, npc_combat).attack(session, npc, 100, Mock())

                launch.assert_not_called()
                if cooldown is None:
                    animate.assert_not_called()
                    sound.assert_not_called()
                    send_inv.assert_not_called()
                    broadcast.assert_not_called()
                    self.assertEqual(session.worn[WEARPOS_QUIVER], ammo)
                    self.assertEqual(session.combat.pending_hits, [])
                    self.assertEqual(session.combat.action_delay, 0)
                    self.assertIsNone(session.combat.target_index)
                    expected = ("There is no ammo left in your quiver." if ammo is None or not ammo[1]
                                else "You can't use that ammo with your crossbow.")
                    message.assert_called_once_with(session, expected)
                    continue

                message.assert_not_called()
                animate.assert_called_once()
                self.assertEqual(animate.call_args.args[2], 7552)
                sound.assert_called_once_with(session, 2695)
                send_inv.assert_called_once()
                broadcast.assert_called_once()
                projectile = broadcast.call_args.args[1]
                self.assertEqual(projectile.spotanim, 27)
                self.assertEqual((projectile.start_height, projectile.end_height), (155, 146))
                self.assertEqual((projectile.start_time, projectile.end_time), (41, 46 + 5 * distance))
                self.assertEqual(session.combat.action_delay, 100 + cooldown)
                self.assertEqual(len(session.combat.pending_hits), 1)
                self.assertEqual(session.combat.pending_hits[0].delay, hit_delay)
                self.assertEqual(session.worn[WEARPOS_QUIVER], (ammo[0], 1) if ammo[1] == 2 else None)
                xp.assert_called_once()
                self.assertEqual(xp.call_args.args[1], "rapid" if child == 1 else "longrange")

    def test_pvn_range_uses_item_cache_and_interface_in_order(self):
        for item, base, longrange in (
            (29000, 6, 8),  # Eclipse atlatl item profile
            (4214, 10, 10),  # Crystal bow item profile with absent cache range
            (27610, 6, 8),  # Venator cache range overrides shortbow profile
            (9185, 7, 9),  # Rune crossbow
            (11235, 10, 10),  # Dark bow at the cap
        ):
            for child, distance in ((0, base), (1, base), (2, base), (3, longrange)):
                with self.subTest(item=item, child=child):
                    session = SimpleNamespace(
                        worn=[None] * 14,
                        varps=SimpleNamespace(get_varp=lambda varp: child if varp == 43 else 0,
                                              get_varbit=lambda _: 0),
                    )
                    session.worn[3] = (item, 1)
                    self.assertEqual(
                        _player_attack_mode(self.equipment, session, CombatState()),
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
        session.worn[3] = (4151, 1)
        session.worn[5] = (12954, 1)
        self.assertEqual(_player_block_anim(self.equipment, session), 4177)
        session.worn[5] = (1187, 1)
        self.assertEqual(_player_block_anim(self.equipment, session), 424)

    def test_dark_bow_and_ballista_use_profile_flights_and_pay_after_hits(self):
        path = "api.combat.combat_scripts.combat_pvn."
        for weapon, ammo, count, launch_id, synth_id, expected in (
            (11235, 882, 2, 1104, 3731,
             [(10, 163, 146, 41, 81, 16, 64, 3), (10, 192, 124, 41, 125, 16, 64, 5)]),
            (11235, 11229, 2, 1111, 3731,
             [(1120, 163, 146, 41, 81, 16, 64, 3), (1120, 192, 124, 41, 125, 16, 64, 5)]),
            (12765, 11212, 1, 1116, 3734, [(1120, 163, 146, 41, 81, 16, 64, 3)]),
            (12765, 882, 1, 19, 3734, [(10, 163, 146, 41, 81, 16, 64, 3)]),
            (19481, 19486, 1, None, 2695, [(1301, 155, 177, 42, 65, 14, 120, 4)]),
        ):
            with self.subTest(weapon=weapon, count=count):
                state = CombatState()
                session = SimpleNamespace(
                    worn=[None] * 14, username="Archer", slot_id=5,
                    cur_x=3210, cur_z=3200, cur_level=0,
                    varps=SimpleNamespace(get_varp=lambda _: 0),
                )
                session.worn[WEARPOS_RIGHTHAND] = (weapon, 1)
                session.worn[WEARPOS_QUIVER] = (ammo, count)
                npc = SimpleNamespace(
                    cur_x=3201, cur_z=3200, level=0, size=3, slot_id=7, type_id=1,
                    name="Target", hp=100, retaliate_queue=[], last_combat=0, spawn_generation=1,
                )
                npc_combat = Mock()
                npc_combat.get.return_value.block_anim = 0
                npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 10

                def check_roll(*args, **kwargs):
                    self.assertEqual(session.worn[WEARPOS_QUIVER], (ammo, count))
                    return True

                npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.side_effect = check_roll
                ground = GroundObjRegistry()
                with (
                    patch(path + "_broadcast_proj_anim") as broadcast,
                    patch(path + "_send_player_spotanim") as graphic,
                    patch(path + "_synth_sound") as sound,
                    patch(path + "_play_player_anim"),
                    patch(path + "_play_npc_anim"),
                    patch(path + "add_ranged_xp"),
                    patch("api.player_output.output._send_inv"),
                    patch("api.combat.combat_manager.ranged_ammo.get_ground_objs", return_value=ground),
                    patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=20),
                ):
                    self.assertTrue(swing_ranged(self.equipment, npc_combat, session, state, npc, 100))
                self.assertEqual(npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.call_count, len(expected))
                self.assertIsNone(session.worn[WEARPOS_QUIVER])
                sound.assert_called_once_with(session, synth_id)
                if launch_id is None:
                    graphic.assert_not_called()
                else:
                    graphic.assert_called_once_with(session, launch_id, height=100, delay=0)
                self.assertEqual(len(broadcast.call_args_list), len(expected))
                self.assertEqual(len(state.pending_hits), len(expected))
                for call, hit, fields in zip(broadcast.call_args_list, state.pending_hits, expected):
                    shot = call.args[1]
                    self.assertEqual((shot.spotanim, shot.start_height, shot.end_height, shot.start_time,
                                      shot.end_time, shot.angle, shot.progress, hit.delay), fields)
                    self.assertEqual((shot.source_index, shot.target_index), (0, 8))
                    self.assertEqual((shot.start_coord, shot.end_coord), ((0, 3210, 3200), (0, 3202, 3201)))
                drop, = ground._scheduled_drops
                self.assertEqual((drop.count, drop.spawn_tick), (count, 100 + expected[-1][-1]))

    def test_dark_bow_special_sends_each_arrow_inside_its_effect(self):
        path = "content.combat.specials.dark_bow."
        for ammo, effect, travel, launch, impact in (
            (882, 1101, 10, 1104, 1103),
            (33595, 1099, 1120, 1111, 1100),
            (21326, 1101, 1384, 1385, 1103),
            (11228, 1099, 1120, 1111, 1100),
            (11229, 1099, 1120, 1111, 1100),
        ):
            with self.subTest(ammo=ammo):
                state = CombatState()
                varps = {43: 0, 300: 1000, 301: 1}
                session = SimpleNamespace(
                    worn=[None] * 14, username="Archer", slot_id=5,
                    cur_x=3210, cur_z=3200, cur_level=0,
                    varps=SimpleNamespace(get_varp=varps.get, set_varp=varps.__setitem__),
                )
                session.worn[WEARPOS_RIGHTHAND] = (11235, 1)
                session.worn[WEARPOS_QUIVER] = (ammo, 2)
                npc = SimpleNamespace(cur_x=3203, cur_z=3200, level=0, size=3,
                                      slot_id=7, type_id=1, name="Target", hp=100,
                                      retaliate_queue=[], last_combat=0)
                npc_combat = Mock()
                npc_combat.get.return_value.block_anim = 0
                npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = False
                npc_combat._pvn_ranged_max_hit.get_max_hit.return_value = 15
                with (
                    patch(path + "_broadcast_proj_anim") as broadcast,
                    patch(path + "_send_player_spotanim") as graphic,
                    patch(path + "_send_npc_spotanim") as finish,
                    patch(path + "_synth_sound") as sounds,
                    patch(path + "_area_sound_at") as area,
                    patch(path + "_play_player_anim"),
                    patch(path + "_play_npc_anim"),
                    patch(path + "add_ranged_xp"),
                    patch("api.player_output.output._send_inv"),
                    patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
                ):
                    self.assertTrue(try_spec_attack(None, self.equipment, npc_combat, session, state, npc, "ranged", 100))
                shots = [call.args[1] for call in broadcast.call_args_list]
                self.assertEqual([(shot.spotanim, shot.angle, shot.end_time) for shot in shots],
                                 [(effect, 5, 81), (travel, 5, 81), (effect, 25, 125), (travel, 25, 125)])
                for shot in shots:
                    self.assertEqual((shot.start_time, shot.progress, shot.start_height, shot.end_height),
                                     (41, 11, 160, 144))
                    self.assertEqual((shot.source_index, shot.target_index, shot.end_coord), (0, 8, (0, 3204, 3201)))
                graphic.assert_called_once_with(session, launch, height=96, delay=0, slot=1)
                finish.assert_called_once_with(session, 7, impact, height=96, delay=125)
                self.assertEqual([hit.delay for hit in state.pending_hits], [3, 5])
                self.assertIsNone(session.worn[WEARPOS_QUIVER])
                self.assertEqual((varps[300], varps[301]), (450, 0))
                self.assertEqual(state.action_delay, 110)
                self.assertEqual([h.damage for h in state.pending_hits], [5, 5] if effect == 1101 else [8, 8])
                self.assertEqual(sounds.call_args_list, [call(session, 3731), call(session, 3736 if effect == 1101 else 3733)])
                self.assertEqual(area.call_args_list, [
                    call(session, 3731, 10, target=npc, exclude_actor=True),
                    call(session, 3737, 10, delay=81, target=npc),
                    call(session, 3737, 10, delay=125, target=npc),
                ])
