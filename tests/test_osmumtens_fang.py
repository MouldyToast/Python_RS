from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.combat.combat_commons import CombatState
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from content.combat.effects import osmumtens_fang as fang
from content.combat.spec_attacks import try_spec_attack
from engine.game.npc_world import Npc


class OsmumtensFangTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.player = SimpleNamespace(username="test", cur_x=3222, cur_z=3218, cur_level=0,
                                      worn=[None] * 14, combat=CombatState(), player_index=1)

    def test_exact_names_include_the_lms_copy_and_exclude_the_kit(self):
        for obj_id in (26219, 27246, 33174):
            self.player.worn[3] = (obj_id, 1)
            self.assertTrue(fang.fang_wielder(self.equipment, self.player))
        self.player.worn[3] = (27248, 1)
        self.assertFalse(fang.fang_wielder(self.equipment, self.player))

    def test_outside_tombs_reuses_defence_then_rerolls_damage_with_narrowed_bounds(self):
        with patch.object(fang, "roll_up_to", side_effect=[1, 35, 50, 40, 0]) as roll:
            self.assertEqual(fang.roll_damage(self.player, "stab", 100, 80, 40), 6)
        self.assertEqual(roll.call_args_list, [call(100), call(80), call(100), call(40), call(28)])

    def test_tombs_source_zone_rerolls_defence_before_attack(self):
        self.player.cur_x, self.player.cur_z = 6435, 39
        regions = Mock()
        regions.zone_copy_at.return_value = (3520 >> 3, 5120 >> 3, 0, 1)
        self.player.instance_manager = Mock()
        self.player.instance_manager.region_repo.registry = regions
        with patch.object(fang, "roll_up_to", side_effect=[1, 35, 10, 11, 3, 28]) as roll:
            self.assertEqual(fang.roll_damage(self.player, "stab", 100, 80, 40), 34)
        regions.zone_copy_at.assert_called_once_with(6435 >> 3, 39 >> 3, 0)
        self.assertEqual(roll.call_args_list, [call(100), call(80), call(80), call(100), call(40), call(28)])

    def test_slash_miss_gets_no_second_roll_but_a_hit_keeps_the_narrowed_bounds(self):
        with patch.object(fang, "roll_up_to", side_effect=[25, 25]) as roll:
            self.assertEqual(fang.roll_damage(self.player, "slash", 100, 80, 40), 0)
            self.assertEqual(roll.call_args_list, [call(100), call(80)])
        with patch.object(fang, "roll_up_to", side_effect=[26, 25, 0, 28]):
            self.assertEqual(fang.roll_damage(self.player, "slash", 100, 80, 40), 34)

    def test_eviscerate_uses_lms_alias_and_spends_energy_before_queueing_one_hit(self):
        player = self.player
        varps = {43: 0, 300: 1000, 301: 1}
        player.varps = Mock(get_varp=lambda id: varps[id], set_varp=varps.__setitem__)
        player.worn[3] = (33174, 1)
        npc = Npc(7, 2790, None, 3223, 3218, 0, hp=80, max_hp=80)
        npc_combat = Mock()
        module = "content.combat.specials.osmumtens_fang."
        with (patch("api.combat.combat_scripts.combat_pvn.melee_rolls", return_value=(100, 80, 40)),
              patch("api.combat.combat_scripts.combat_pvn.add_combat_xp"),
              patch(module + "_play_player_anim") as animation,
              patch(module + "_send_player_spotanim") as spot,
              patch(module + "_synth_sound"),
              patch.object(fang, "roll_up_to", side_effect=[1, 35, 50, 34]) as roll):
            self.assertTrue(try_spec_attack(None, self.equipment, npc_combat,
                                            player, player.combat, npc, "melee", 100))
        self.assertEqual(roll.call_args_list, [call(150), call(80), call(150), call(34)])
        self.assertEqual((varps[300], varps[301], player.combat.action_delay), (750, 0, 105))
        self.assertEqual([event.args[2] for event in animation.call_args_list], [9471, 11222])
        spot.assert_called_once_with(player, 2833)
        hit, = player.combat.pending_hits
        self.assertEqual((hit.damage, hit.delay, hit.target_life), (40, 1, (npc, npc.spawn_generation)))
