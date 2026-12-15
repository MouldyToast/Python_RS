from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, PARAM_RANGED_STRENGTH
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_RANGED
from content.combat.spec_attacks import try_spec_attack


class RangedSpecialTimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.varps = {43: 1, 300: 1000, 301: 1}
        self.player = SimpleNamespace(
            worn=[None] * 14, combat=CombatState(), cur_x=3200, cur_z=3205, cur_level=0,
            varps=Mock(get_varp=self.varps.get, set_varp=self.varps.__setitem__),
            stats={STAT_RANGED: (99, 0)}, player_index=3,
        )
        self.npc = SimpleNamespace(
            index=7, type_id=1, size=3, cur_x=3200, cur_z=3198, level=0, hp=70,
            dead=False, spawn_generation=4, last_combat=0, retaliate_queue=[],
        )
        self.accuracy = Mock(roll_ranged_accuracy=Mock(return_value=True))
        self.damage = Mock(get_max_hit=Mock(return_value=10))
        self.npc_combat = SimpleNamespace(
            get=lambda _: SimpleNamespace(block_anim=-1), _pvn_ranged_accuracy=self.accuracy,
            _pvn_ranged_max_hit=self.damage,
        )

    def swing(self):
        return try_spec_attack(None, self.equipment, self.npc_combat, self.player, self.player.combat,
                               self.npc, "ranged", 100)

    def test_powershot_rejects_wrong_ammo_before_energy_and_uses_composite_delay(self):
        self.player.worn[3], self.player.worn[13] = (10284, 1), (9144, 1)
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            self.assertFalse(self.swing())
        self.assertEqual(self.varps[300], 1000)
        self.assertFalse(self.player.combat.pending_hits)
        self.player.worn[13] = (892, 1)
        module = "content.combat.specials.magic_longbow."
        with (patch(module + "_play_player_anim"), patch(module + "_send_player_spotanim"),
              patch(module + "_synth_sound"), patch(module + "_broadcast_proj_anim") as launch,
              patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
              patch("api.player_output.output._send_inv"),
              patch("api.combat.method.impl.ranged_combat_method.add_ranged_xp"),
              patch("api.combat.method.impl.ranged_combat_method.random.randint") as roll):
            roll.return_value = 0
            self.assertTrue(self.swing())
        self.assertEqual(launch.call_args.args[1].end_time, 71)
        self.assertEqual(self.player.combat.action_delay, 100 + self.equipment.weapon_fx(10284).speed)
        self.assertIsNone(self.player.worn[13])
        roll.assert_called_once_with(0, 11)

    def test_snapshot_queues_separate_hits_using_actor_tile_distance(self):
        self.player.worn[3], self.player.worn[13] = (12788, 1), (892, 3)
        module = "content.combat.specials.magic_shortbow."
        common = "api.combat.method.impl.ranged_combat_method."
        with (patch(module + "_play_player_anim"),
              patch(module + "_send_player_spotanim") as graphic,
              patch(module + "_synth_sound") as sound,
              patch(module + "_broadcast_proj_anim") as launch,
              patch(module + "spend_quiver_shot") as spend,
              patch(common + "add_ranged_xp"),
              patch(common + "random.randint", side_effect=lambda lo, hi: hi)):
            self.assertTrue(self.swing())
        shots = [call.args[1] for call in launch.call_args_list]
        self.assertEqual(
            [(s.spotanim, s.start_time, s.end_time, s.start_height, s.end_height, s.angle, s.progress,
              s.source_index, s.target_index, s.end_coord) for s in shots],
            [(249, 20, 51, 163, 146, 15, 11, 0, 8, (0, 3201, 3199)),
             (249, 50, 71, 163, 146, 15, 11, 0, 8, (0, 3201, 3199))],
        )
        graphic.assert_called_once_with(self.player, 256, height=92, delay=30, slot=1)
        sound.assert_called_once_with(self.player, 2545)
        spend.assert_called_once_with(self.player, self.npc, 13, amount=2)
        self.assertEqual(self.varps[300], 500)
        self.assertEqual(self.varps[301], 0)
        self.assertEqual(self.player.combat.action_delay, 104)
        self.assertEqual([hit.delay for hit in self.player.combat.pending_hits], [2, 3])
        self.assertEqual(self.npc.retaliate_queue, [(3, 102)])
        maximum = (320 + 109 * (self.equipment.param(892, PARAM_RANGED_STRENGTH) + 64)) // 640
        self.assertEqual([hit.damage for hit in self.player.combat.pending_hits], [maximum] * 2)
        self.assertEqual([call.kwargs["special_multiplier"] for call in
                          self.accuracy.roll_ranged_accuracy.call_args_list], [10 / 7] * 2)

    def test_snapshot_requires_two_arrows_before_spending_energy(self):
        self.player.worn[3], self.player.worn[13] = (861, 1), (892, 1)
        with patch("content.combat.specials.magic_shortbow._msg"):
            self.assertFalse(self.swing())
        self.assertEqual(self.varps[300], 1000)
        self.assertEqual(self.player.combat.pending_hits, [])

    def test_ballista_uses_ammo_flight_and_unconditional_delayed_impact(self):
        self.player.worn[3], self.player.worn[13] = (19481, 1), (825, 1)
        self.accuracy.roll_ranged_accuracy.return_value = False
        module = "content.combat.specials.ballista."
        with (patch(module + "_play_player_anim") as animation,
              patch(module + "_synth_sound") as sound,
              patch(module + "_send_npc_spotanim") as impact,
              patch(module + "_broadcast_proj_anim") as launch,
              patch(module + "spend_quiver_shot"),
              patch("api.combat.method.impl.ranged_combat_method.add_ranged_xp")):
            self.assertTrue(self.swing())
        shot = launch.call_args.args[1]
        self.assertEqual(
            (shot.spotanim, shot.start_time, shot.end_time, shot.start_height, shot.end_height,
             shot.angle, shot.progress, shot.source_index, shot.target_index),
            (self.equipment.ammo_fx(825)[0], 42, 65, 155, 177, 14, 120, 0, 8),
        )
        self.assertNotEqual(shot.spotanim, 1301)
        animation.assert_called_once()
        self.assertEqual(animation.call_args.args[2], 7222)
        sound.assert_called_once_with(self.player, 2536)
        impact.assert_called_once_with(self.player, 7, 344, height=177, delay=65)
        self.assertEqual(self.varps[300], 350)
        self.assertEqual(self.player.combat.action_delay, 106)
        self.assertEqual([(hit.damage, hit.delay) for hit in self.player.combat.pending_hits], [(0, 4)])
        self.assertEqual(self.npc.retaliate_queue, [(3, 104)])
