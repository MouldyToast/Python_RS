from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, swing_ranged
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.combat.weapon_profile import bolt_effect_chance_multiplier
from api.parsers.entity_defs import _parse_config_dump
from content.combat.enchanted_bolts import BoltHit, roll_bolt_effect


class AscensionCrossbowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def test_range_and_ammunition_compatibility(self):
        session = SimpleNamespace(worn=[None] * 14, varps=Mock())
        session.worn[WEARPOS_RIGHTHAND] = (34681, 1)
        session.varps.get_varbit.return_value = 0
        session.varps.get_varp.return_value = 0
        self.assertEqual(_player_attack_mode(self.equipment, {}, session, CombatState()), ("ranged", 6))
        session.varps.get_varp.return_value = 3
        self.assertEqual(_player_attack_mode(self.equipment, {}, session, CombatState()), ("ranged", 8))
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            for ammo, projectile in ((34684, 4437), (34690, 4439), (34696, 4439),
                                     (34702, 4438), (34708, 4438)):
                self.assertEqual(self.equipment.ammo_fx(ammo), (projectile, None))
                self.assertTrue(check_ammo(self.equipment, session, 34681, (ammo, 1)))
                self.assertFalse(check_ammo(self.equipment, session, 9185, (ammo, 1)))
            self.assertFalse(check_ammo(self.equipment, session, 34681, (9144, 1)))

    def test_alternates_successful_shots_across_targets_and_rolls_with_last_bolt(self):
        session = SimpleNamespace(worn=[None] * 14, varps=Mock(), cur_x=3200, cur_z=3200,
                                  player_index=0, username="Test")
        session.worn[WEARPOS_RIGHTHAND] = (34681, 1)
        session.worn[WEARPOS_QUIVER] = (34684, 1)
        session.varps.get_varp.return_value = 1  # Rapid
        state = CombatState()
        first = SimpleNamespace(index=1, size=1, cur_x=3204, cur_z=3200, level=0,
                                hp=100, type_id=42, last_combat=0, retaliate_queue=[], name="First")
        second = SimpleNamespace(**(vars(first) | {"index": 2, "retaliate_queue": [], "name": "Second"}))

        max_hit = Mock()
        def roll_with_ammo(_session, _npc, attack_type, style):
            self.assertEqual((attack_type, style), ("heavy", "rapid"))
            self.assertEqual(session.worn[WEARPOS_QUIVER], (34684, 1))
            return 20
        max_hit.get_max_hit.side_effect = roll_with_ammo
        combat_defs = SimpleNamespace(
            _pvn_ranged_max_hit=max_hit,
            _pvn_ranged_accuracy=Mock(roll_ranged_accuracy=lambda *_: True),
            get=lambda _: SimpleNamespace(block_anim=424),
        )
        with (
            patch("api.combat.combat_scripts.combat_pvn._play_player_anim") as anim,
            patch("api.combat.combat_scripts.combat_pvn._synth_sound") as sound,
            patch("api.combat.combat_scripts.combat_pvn._broadcast_proj_anim") as projectile,
            patch("api.combat.combat_scripts.combat_pvn._play_npc_anim"),
            patch("api.combat.combat_scripts.combat_pvn.add_ranged_xp"),
            patch("api.combat.combat_manager.ranged_ammo._msg") as message,
            patch("api.player_output.output._send_inv"),
            patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=1),
        ):
            self.assertTrue(swing_ranged(self.equipment, combat_defs, session, state, first, 100))
            self.assertEqual(state.action_delay, 102)
            self.assertIsNone(session.worn[WEARPOS_QUIVER])
            self.assertFalse(swing_ranged(self.equipment, combat_defs, session, state, second, 102))
            session.worn[WEARPOS_QUIVER] = (34684, 1)
            self.assertTrue(swing_ranged(self.equipment, combat_defs, session, state, second, 103))
        self.assertEqual([c.args[2] for c in anim.call_args_list], [15116, 15114])
        self.assertEqual([c.args[1] for c in sound.call_args_list], [2695, 2695])
        self.assertEqual([c.args[1].spotanim for c in projectile.call_args_list], [4437, 4437])
        self.assertEqual([hit.target_index for hit in state.pending_hits], [1, 2])
        message.assert_called_once_with(session, "There is no ammo left in your quiver.")

    def test_diamond_can_proc_on_a_miss_and_onyx_requires_accuracy(self):
        session, npc = Mock(), SimpleNamespace(index=1, type_id=2854)
        module = "content.combat.enchanted_bolts"
        chance = bolt_effect_chance_multiplier(34681, "CROSSBOW")

        def roll(ammo, accurate=False, damage=0):
            return roll_bolt_effect(self.equipment, None, session, npc, 34681, ammo,
                                    20, accurate, damage, chance)

        with (
            patch(f"{module}.random.random", return_value=0.04),
            patch(f"{module}.random.randint", side_effect=lambda low, high: high),
            patch(f"{module}._send_npc_spotanim") as graphic,
            patch(f"{module}._synth_sound"),
            patch(f"{module}.heal_hitpoints") as heal,
        ):
            self.assertEqual(roll(34696), BoltHit(23))
            graphic.assert_called_once_with(session, 1, 758)
            self.assertEqual(roll(34708), BoltHit(0))
            bolt = roll(34708, True, 5)
            self.assertEqual(bolt.damage, 24)
            heal.assert_not_called()
            bolt.on_land(session, None, npc, 11, 3)
            heal.assert_called_once_with(session, 2)
            npc.type_id = 2  # Aberrant spectre is undead in the TSPS monster dump.
            self.assertEqual(roll(34708, True, 5), BoltHit(5))
