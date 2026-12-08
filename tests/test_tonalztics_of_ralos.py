from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.combat.combat_scripts.combat_pvn import swing_ranged
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.parsers.entity_defs import _parse_config_dump
from content.combat.spec_attacks import try_spec_attack
from content.items import tonalztics_of_ralos as ralos
from engine.game.inv import INV_INVENTORY, Inv
from engine.game.item import item_stack


class TonalzticsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.player = SimpleNamespace(
            username="archer", player_index=0, cur_x=3200, cur_z=3200,
            varps=Mock(get_varp=lambda varp: 1000 if varp == 300 else 1),
            worn=[None] * 14,
        )
        self.player.worn[3] = ralos.with_charges(item_stack(28919, 1, {"custom": 7}), 1)
        self.player.worn[13] = (882, 9)
        self.npc = SimpleNamespace(index=1, type_id=1, size=1, level=0,
                                   cur_x=3206, cur_z=3200, hp=50, max_hp=50,
                                   name="Target", levels=None, dead=False, spawn_generation=1,
                                   last_combat=0, retaliate_queue=[])
        self.defs = SimpleNamespace(magic=80, defence=60, strength=1, ranged=1,
                                    attack=1, block_anim=1, defend_sound=1)
        self.accuracy = Mock(return_value=True)
        self.npc_combat = SimpleNamespace(
            get=lambda _: self.defs,
            _pvn_ranged_accuracy=SimpleNamespace(roll_ranged_accuracy=self.accuracy),
            _pvn_ranged_max_hit=SimpleNamespace(get_max_hit=lambda *_args, **_kwargs: 21),
        )
        self.state = CombatState()
        self.server = SimpleNamespace(npc_world=Mock(get=lambda _: self.npc))

    def test_last_division_spends_one_charge_and_lands_two_splats(self):
        pvn = "api.combat.combat_scripts.combat_pvn."
        division = "content.combat.specials.tonalztics_of_ralos."
        with (
            patch(pvn + "_play_player_anim"),
            patch(pvn + "_play_npc_anim"),
            patch(pvn + "_synth_sound"),
            patch(pvn + "_broadcast_proj_anim") as projectile,
            patch(pvn + "add_ranged_xp"),
            patch(pvn + "random.randint", side_effect=[15, 7]) as rolls,
            patch(division + "_play_player_anim") as special_anim,
            patch(division + "_send_player_spotanim") as special_gfx,
            patch(division + "_send_npc_spotanim") as impact,
            patch("content.items.tonalztics_of_ralos._msg"),
            patch("api.combat.hit.npc_hit_processor._synth_sound"),
        ):
            self.assertTrue(try_spec_attack(self.server, self.equipment, self.npc_combat,
                                            self.player, self.state, self.npc, "ranged", 100))
            self.assertEqual([call.kwargs for call in self.accuracy.call_args_list],
                             [{"special_multiplier": 1.5},
                              {"special_multiplier": 1.5, "defence_level": 50}])
            self.assertIsNone(self.npc.levels)
            self.assertEqual([call.args for call in rolls.call_args_list], [(0, 15), (0, 15)])
            projectile.assert_called_once()
            shot = projectile.call_args.args[1]
            self.assertEqual((shot.spotanim, shot.start_height, shot.start_time,
                              shot.end_time, shot.angle, shot.progress), (2729, 163, 32, 62, 16, 64))
            self.assertEqual(special_anim.call_args.args[2], 10914)
            special_gfx.assert_called_once_with(self.player, 2725)
            self.player.varps.set_varp.assert_any_call(300, 500)
            self.assertEqual(self.player.worn[3][0], 28919)
            self.assertEqual(self.player.worn[3].meta, {"custom": 7})
            self.assertEqual(self.player.worn[13], (882, 9))
            self.assertEqual(self.state.action_delay, 106)
            hit = self.state.pending_hits[0]
            self.assertEqual((hit.delay, hit.damage, hit.extra_splats), (3, 15, (7,)))
            self.npc.hitsplats = []
            for tick in range(101, 104):
                apply_pending_hits(self.server, self.npc_combat, {},
                                   self.player, self.state, tick)
            self.assertEqual(self.npc.hitsplats, [(16, 15, 0), (16, 7, 0)])
            self.assertEqual(self.npc.levels["defence"], 40)
            impact.assert_called_once_with(self.player, 1, 2731)

    def test_empty_charged_item_uses_the_uncharged_profile(self):
        self.player.worn[3] = (28922, 1)
        self.player.cur_x, self.npc.cur_x, self.npc.size = 3206, 3200, 2
        pvn = "api.combat.combat_scripts.combat_pvn."
        with (
            patch(pvn + "_play_player_anim") as animation,
            patch(pvn + "_play_npc_anim"),
            patch(pvn + "_synth_sound"),
            patch(pvn + "_broadcast_proj_anim") as projectile,
            patch(pvn + "add_ranged_xp"),
        ):
            self.accuracy.return_value = False
            self.assertTrue(swing_ranged(self.equipment, self.npc_combat, self.player,
                                         self.state, self.npc, 100))
            self.accuracy.assert_called_once()
            self.assertEqual(animation.call_args.args[2], 10922)
            self.assertEqual(projectile.call_args.args[1].spotanim, 2729)
            self.assertEqual(projectile.call_args.args[1].end_time, 57)
            self.assertEqual(self.state.pending_hits[0].extra_splats, ())
            self.assertEqual(self.state.pending_hits[0].delay, 3)
            self.assertEqual(self.player.worn[3], (28919, 1))
            self.assertEqual(self.player.worn[13], (882, 9))

    def test_charge_and_refund_require_the_original_item(self):
        inv = Inv(INV_INVENTORY, 4, stack="always")
        inv[0] = item_stack(28919, 1, {"copy": "first"})
        inv[1] = item_stack(28919, 1, {"copy": "second"})
        inv[2] = (28924, 5)
        plugin = ralos.TonalzticsOfRalosPlugin()
        plugin.server = self.server
        root = "content.items.tonalztics_of_ralos."
        with (
            patch(root + "_get_inv", return_value=inv),
            patch(root + "count_dialog") as count,
            patch(root + "choice_dialog") as choice,
            patch(root + "inv_send"),
            patch(root + "_msg"),
        ):
            plugin._charge(self.player, 0)
            submit = count.call_args.args[2]
            self.assertEqual(inv[2], (28924, 5))
            inv[0], inv[1] = inv[1], inv[0]
            submit(3)
            self.assertEqual(inv[2], (28924, 5))
            plugin._charge(self.player, 1)
            count.call_args.args[2](3)
            self.assertEqual(ralos.charges(inv[1]), 3)
            self.assertEqual(inv[2], (28924, 2))
            plugin._uncharge(self.player, 1)
            choice.call_args.args[3](2)
            self.assertEqual(ralos.charges(inv[1]), 3)
            plugin._uncharge(self.player, 1)
            choice.call_args.args[3](1)
            self.assertEqual(inv[1][0], 28919)
            self.assertEqual(inv[1].meta, {"copy": "first"})
            self.assertEqual(inv[0].meta, {"copy": "second"})
            self.assertEqual(inv[2], (28924, 5))
