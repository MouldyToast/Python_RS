from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatAttack, CombatState, MagicAttackStyle, PendingHit
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, magic_attack
from api.combat.hit.npc_hit_processor import apply_pending_hits
from content.items import zoryas_tome as tome
from engine.game.inv import INV_INVENTORY, Inv, inv_count
from engine.game.item import item_stack
from tests.fixtures import WeaponTestCase


class ZoryasTomeTest(WeaponTestCase):
    def setUp(self):
        varps = {43: 3, 300: 1000, 301: 1}
        self.player = SimpleNamespace(
            worn=[None] * 14, combat=CombatState(), cur_x=3200, cur_z=3200,
            varps=Mock(get_varp=varps.get, set_varp=varps.__setitem__),
            player_info_state=SimpleNamespace(gender=1),
        )
        self.player.worn[3] = tome.with_charges(item_stack(tome.UNCHARGED, 1, {"copy": 7}), 2)
        self.npc = SimpleNamespace(index=1, size=2, cur_x=3198, cur_z=3200, level=0, hp=50,
                                   dead=False, spawn_generation=1)
        self.manager = Mock(roll_staff_accuracy=Mock(return_value=True),
                            calculate_staff_max_hit=Mock(return_value=28))
        self.server = SimpleNamespace(weapon_attack_manager=self.manager)
        self.weapon = tome.ZoryasTome(self.server)

    def test_flow_starts_on_impact_and_finishes_the_last_charge(self):
        state = self.player.combat
        attack = CombatAttack.Staff(self.player.worn[3], MagicAttackStyle.Longrange)
        module = "content.items.zoryas_tome."
        with (
            patch(module + "_play_player_anim") as anim,
            patch(module + "_send_player_spotanim") as start,
            patch(module + "_broadcast_proj_anim") as launch,
            patch(module + "_send_npc_spotanim") as impact,
            patch(module + "_flush_varps"),
            patch(module + "_msg"),
            patch(module + "refresh_worn"),
            patch(module + "add_magic_defensive_xp") as xp,
            patch(module + "randint", return_value=0),
            patch(module + "monotonic", return_value=100) as clock,
        ):
            self.assertTrue(self.weapon.attack(self.player, self.npc, attack, 10))
            self.assertEqual(self.player.action_delay, 13)
            self.assertEqual(self.player.varps.get_varp(300), 500)
            self.assertIsNone(state.zoryas_flow)
            self.assertEqual(anim.call_args.args[2], 15147)
            start.assert_called_once_with(self.player, 4434, height=100)
            self.manager.roll_staff_accuracy.assert_called_with(self.player, self.npc, attack.style, 2.5)
            self.manager.calculate_staff_max_hit.assert_called_with(self.player, self.npc, 18, 1.6)
            xp.assert_called_with(self.player, 1)
            hit = self.manager.queue_magic_hit.call_args
            self.assertEqual(hit.args[-2:], (56, 2))
            shot = launch.call_args.args[1]
            self.assertEqual(
                (shot.spotanim, shot.start_time, shot.end_time, shot.start_height,
                 shot.end_height, shot.angle, shot.progress, shot.source_index, shot.target_index),
                (4428, 51, 56, 172, 124, 16, 64, 0, 2),
            )
            self.assertEqual(shot.end_coord, (0, 3198, 3200))
            impact.assert_not_called()
            self.assertFalse(hit.kwargs["splash"])
            hit.kwargs["on_land"](self.player, state, self.npc, 0, 12)
            impact.assert_called_with(self.player, self.npc.index, 4430)
            self.assertEqual(state.zoryas_flow, tome.Flow(3, 130))
            clock.return_value = 101
            self.assertTrue(self.weapon.attack(self.player, self.npc, attack, 13))
            self.assertEqual(self.player.action_delay, 15)
            self.assertEqual(self.player.worn[3][0], tome.UNCHARGED)
            self.assertEqual(self.player.worn[3].meta, {"copy": 7})
            self.assertEqual(anim.call_args.args[2], 15146)
            self.assertEqual(launch.call_args.args[1].spotanim, 4427)
            self.assertEqual(state.zoryas_flow.attacks, 2)
            self.assertIsNone(tome.active_flow(state, 130))
            self.assertFalse(self.weapon.attack(self.player, self.npc, attack, 15))

    def test_only_accurate_repeat_special_extends_flow(self):
        state = self.player.combat
        state.zoryas_flow = tome.Flow(2, 130)
        attack = CombatAttack.Staff(self.player.worn[3], MagicAttackStyle.Accurate)
        module = "content.items.zoryas_tome."
        with (
            patch(module + "_play_player_anim"), patch(module + "_send_player_spotanim"),
            patch(module + "_send_npc_spotanim"), patch(module + "_observers_of", return_value=[]),
            patch(module + "_broadcast_proj_anim"),
            patch(module + "_flush_varps"), patch(module + "_msg"), patch(module + "refresh_worn"),
            patch(module + "add_magic_xp"), patch(module + "monotonic", return_value=110),
        ):
            self.manager.roll_staff_accuracy.return_value = False
            self.weapon.attack(self.player, self.npc, attack, 10)
            hit = self.manager.queue_magic_hit.call_args.kwargs
            self.assertTrue(hit["splash"])
            hit["on_land"](self.player, state, self.npc, 0, 12)
            self.assertEqual(state.zoryas_flow, tome.Flow(2, 130))
            self.manager.roll_staff_accuracy.return_value = True
            self.player.varps.set_varp(301, 1)
            self.weapon.attack(self.player, self.npc, attack, 13)
            self.manager.queue_magic_hit.call_args.kwargs["on_land"](self.player, state, self.npc, 1, 15)
            self.assertEqual(state.zoryas_flow, tome.Flow(5, 140))

    def test_splash_resolves_without_applying_damage_or_a_hitsplat(self):
        self.server.npc_world = Mock(get=Mock(return_value=self.npc))
        effect = Mock()
        state = self.player.combat
        state.pending_hits.append(PendingHit(self.npc, 0, 1, on_land=effect, splash=True))
        with patch("api.combat.hit.npc_hit_processor.land_hit") as land:
            apply_pending_hits(self.server, Mock(), {}, self.player, state, 10)
        land.assert_not_called()
        effect.assert_called_once_with(self.player, state, self.npc, 0, 10)
        self.assertEqual(state.pending_hits, [])

    def test_rune_use_is_per_item_and_refunds_require_both_stacks(self):
        inv = Inv(INV_INVENTORY, 4, stack="always")
        self.player.invs = {INV_INVENTORY: inv}
        inv[0], inv[1] = (tome.UNCHARGED, 1), (tome.UNCHARGED, 1)
        inv[2], inv[3] = (9075, 6), (561, 4)
        plugin = tome.ZoryasTomePlugin()
        plugin.server = self.server
        with patch("content.items.zoryas_tome.inv_send"), patch("content.items.zoryas_tome._msg"):
            plugin._charge(self.player, 0, 2)
            self.assertEqual(tome.charges(inv[0]), 2)
            self.assertEqual(inv[1], (tome.UNCHARGED, 1))
            inv[3] = (995, 1)
            plugin._uncharge(self.player, 0)
            self.assertEqual(tome.charges(inv[0]), 2)
            self.assertEqual(inv_count(inv, 9075), 0)
            inv[3] = None
            plugin._uncharge(self.player, 0)
            self.assertEqual(inv[0], (tome.UNCHARGED, 1))
            self.assertEqual((inv_count(inv, 9075), inv_count(inv, 561)), (6, 4))

    def test_manual_spell_has_priority_over_tome_and_tome_over_autocast(self):
        registry = Mock()
        self.server.magic_spell_registry = registry
        self.server.magic_rune_manager = Mock()
        self.server.spell_attack_registry = Mock()
        self.player.varps.get_varbit.return_value = 1
        self.assertEqual(_player_attack_mode(self.equipment, {}, self.player, self.player.combat), ("magic", 9))
        with patch("api.combat.combat_scripts.combat_pvn.attack_magic_staff") as staff:
            magic_attack(self.server, self.equipment, self.player, self.player.combat, self.npc, 10)
            self.assertEqual(staff.call_args.args[-2].style, MagicAttackStyle.Longrange)
            self.player.combat.cast_spell = 1
            registry.get_by_component.return_value = None
            self.assertFalse(magic_attack(self.server, self.equipment, self.player, self.player.combat, self.npc, 11))
            registry.get_by_component.assert_called_once()
            staff.assert_called_once()

    def test_charge_counts_and_spends_only_eligible_split_stacks(self):
        inv = Inv(INV_INVENTORY, 5, stack="always")
        self.player.invs = {INV_INVENTORY: inv}
        reserved = item_stack(9075, 30, {"untradeable": True})
        inv[:] = [(tome.UNCHARGED, 1), reserved, (9075, 1), (9075, 3), (561, 4)]
        plugin = tome.ZoryasTomePlugin()
        with patch.object(tome, "inv_send") as send, patch.object(tome, "_msg") as message:
            plugin._charge(self.player, 0, 4)
            self.assertEqual(tome.charges(inv[0]), 1)
            self.assertIs(inv[1], reserved)
            self.assertEqual(inv[2:], [None, (9075, 1), (561, 2)])
            plugin._charge(self.player, 0, 4)
            self.assertEqual(message.call_args.args[1], tome.PRESET_TEXT)
            send.assert_called_once()
