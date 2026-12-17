from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.combat.combat_weapon.combat_equipment import (
    EquipmentDefs, PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
)
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_RANGED
from content.combat import enchanted_bolts
from content.combat.spec_attacks import try_spec_attack
from content.combat.specials import crossbow
from engine.game.proj_types import ProjAnim


class CrossbowSpecialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.values = {43: 1, 300: 1000, 301: 1}
        self.session = SimpleNamespace(
            hp=50, stats={STAT_RANGED: [99, 0]}, username="archer", player_index=0,
            cur_x=3200, cur_z=3200, cur_level=0, worn=[None] * 14,
            varps=SimpleNamespace(get_varp=lambda key: self.values[key],
                                  set_varp=self.values.__setitem__, get_varbit=lambda _: 0),
        )
        self.npc = SimpleNamespace(
            index=1, type_id=2854, hp=100, spawn_generation=1, dead=False,
            cur_x=3208, cur_z=3200, level=0, last_combat=0, retaliate_queue=[],
        )
        self.state = CombatState()
        self.npc_combat = Mock()
        self.npc_combat.get.return_value.block_anim = 424
        self.npc_combat._pvn_ranged_max_hit.get_max_hit.side_effect = self.max_hit
        self.accuracy = self.npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy

        patches = ExitStack()
        self.addCleanup(patches.close)
        self.animate = patches.enter_context(patch.object(crossbow, "_play_player_anim"))
        self.block = patches.enter_context(patch.object(crossbow, "_play_npc_anim"))
        self.area = patches.enter_context(patch.object(crossbow, "_area_sound_at"))
        self.sound = patches.enter_context(patch.object(crossbow, "_synth_sound"))
        self.projectile = patches.enter_context(patch("api.player_output.output._broadcast_proj_anim"))
        self.proc = patches.enter_context(patch.object(enchanted_bolts, "_send_npc_spotanim"))
        patches.enter_context(patch.object(enchanted_bolts, "_synth_sound"))
        patches.enter_context(patch.object(crossbow, "add_ranged_xp"))
        self.spend = patches.enter_context(patch("api.player_output.output._send_inv"))
        patches.enter_context(patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0))
        self.rng = patches.enter_context(patch.object(enchanted_bolts, "random"))
        self.message = patches.enter_context(patch("api.combat.combat_manager.ranged_ammo._msg"))

    def max_hit(self, player, _target, _attack_type, _style, *, bonuses):
        self.assertIsNone(player.worn[WEARPOS_QUIVER])
        self.assertGreater(bonuses[PARAM_RANGED_STRENGTH], 0)
        self.assertEqual(self.values[301], 1)
        self.spend.assert_called_once()
        return 0

    def equip(self, weapon, ammo):
        self.session.worn[WEARPOS_RIGHTHAND] = (weapon, 1)
        self.session.worn[WEARPOS_QUIVER] = (ammo, 1) if ammo is not None else None

    def fire(self):
        return try_spec_attack(None, self.equipment, self.npc_combat,
                               self.session, self.state, self.npc, "ranged", 100)

    def assert_shot(self, sequence, projectile_id, start_height, progress, energy):
        self.assertEqual(self.animate.call_args.args[2], sequence)
        projectile = self.projectile.call_args.args[1]
        self.assertIsInstance(projectile, ProjAnim)
        self.assertEqual(
            (projectile.spotanim, projectile.start_time, projectile.end_time,
             projectile.start_height, projectile.end_height, projectile.angle, projectile.progress),
            (projectile_id, 41, 75, start_height, 146, 5, progress),
        )
        self.assertEqual(self.values[300], energy)
        self.assertEqual(self.values[301], 0)
        self.assertEqual(self.state.pending_hits[0].delay, 3)
        self.assertEqual(self.state.action_delay, 105)
        self.assertEqual(self.accuracy.call_args.kwargs["special_multiplier"], 2.0)
        self.assertEqual(self.npc.retaliate_queue, [(0, 103)])

    def test_armadyl_eye_doubles_opal_chance_on_the_last_bolt(self):
        self.equip(23611, 27192)  # LMS copies of the weapon and Opal dragon bolts (e).
        self.accuracy.return_value = False
        self.rng.random.return_value = .08
        self.assertTrue(self.fire())
        self.assert_shot(4230, 301, 155, 11, 500)
        self.area.assert_called_once_with(self.session, 3892, 1, delay=15)
        self.sound.assert_not_called()
        self.proc.assert_called_once_with(self.session, 1, 749)
        hit = self.state.pending_hits[0]
        self.assertEqual(hit.damage, 9)
        self.block.assert_not_called()
        hit.on_land(self.session, self.state, self.npc, 9, 103)
        self.block.assert_called_once()

    def test_evoke_guarantees_a_proc_on_a_successful_accuracy_roll(self):
        self.equip(27186, 21944)
        self.accuracy.return_value = True
        self.rng.random.return_value = .99
        self.assertTrue(self.fire())
        self.assert_shot(9166, 1995, 176, 72, 250)
        self.sound.assert_called_once_with(self.session, 2695)
        self.area.assert_not_called()
        self.rng.random.assert_not_called()
        self.proc.assert_called_once_with(self.session, 1, 754)
        hit = self.state.pending_hits[0]
        self.assertEqual(hit.damage, 22)
        with patch.object(enchanted_bolts, "apply_typeless_hit") as cost:
            cost.assert_not_called()
            hit.on_land(self.session, self.state, self.npc, 22, 103)
            cost.assert_called_once_with(self.session, 5)

    def test_evoke_miss_does_not_force_an_accuracy_dependent_proc(self):
        self.equip(26374, 21942)
        self.accuracy.return_value = False
        self.rng.random.return_value = 0
        self.assertTrue(self.fire())
        self.assertEqual(self.state.pending_hits[0].damage, 0)
        self.assertEqual(self.state.pending_hits[0].poison_severity, 0)
        self.proc.assert_not_called()

    def test_ammo_check_precedes_payment_and_manual_cast_owns_the_action(self):
        self.equip(11785, 882)
        self.assertFalse(self.fire())
        self.assertEqual(self.values[300], 1000)
        self.assertEqual(self.values[301], 1)
        self.message.assert_called_once_with(self.session, "You can't use that ammo with your crossbow.")
        self.animate.assert_not_called()
        self.spend.assert_not_called()
        self.state.cast_spell = 5
        self.assertIsNone(self.fire())
        self.message.assert_called_once()

    def test_insufficient_energy_does_not_fire_or_spend_the_bolt(self):
        self.equip(26374, 21944)
        self.values[300] = 740
        with patch("content.combat.spec_attacks._msg") as message:
            self.assertFalse(self.fire())
        message.assert_called_once_with(self.session, "You don't have enough power left.")
        self.assertEqual(self.values[300], 740)
        self.assertEqual(self.values[301], 0)
        self.assertEqual(self.session.worn[WEARPOS_QUIVER], (21944, 1))
        self.projectile.assert_not_called()
