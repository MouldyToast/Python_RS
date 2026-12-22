from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState
from api.combat.combat_scripts.combat_pvn import _registry_weapon_attack, swing_ranged
from api.combat.weapon_profile import ranged_profile
from engine.packet_handler_registry import PacketHandlerRegistry
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank as banking
from content.items import venator_bow as venator
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from tests.fixtures import WeaponTestCase


class VenatorBowTests(WeaponTestCase):
    def setUp(self):
        self.registry = WeaponRegistry()
        self.npc_combat = SimpleNamespace(
            get=lambda _: SimpleNamespace(block_anim=-1),
            _pvn_ranged_accuracy=Mock(roll_ranged_accuracy=Mock(return_value=True)),
            _pvn_ranged_max_hit=Mock(get_max_hit=lambda player, npc, *_args, **_kwargs: npc.type_id),
        )
        self.player = SimpleNamespace(
            worn=[None] * 14, combat=CombatState(), cur_x=3200, cur_z=3200, cur_level=0,
            username="Archer", player_index=3, invs={},
            varps=Mock(get_varp=Mock(return_value=1)),
        )
        self.player.worn[13] = (892, 10)
        self.primary = self.npc(7, 22, 3200, 3205)
        self.secondary = self.npc(8, 30, 3202, 3205)
        self.other = self.npc(9, 40, 3201, 3205)
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(self.registry), combat_system=SimpleNamespace(
                equipment=self.equipment, npc_combat=self.npc_combat, equip_ctx=Mock()),
            npc_world=Mock(npcs_in_range=Mock(return_value=[self.primary, self.secondary, self.other])),
        )
        self.bus = EventBus()
        dialogs.register_dialog_packets(self.bus, PacketHandlerRegistry())
        self.server.bus = self.bus
        venator.VenatorBowPlugin().startup(self.bus, self.server)

    @staticmethod
    def npc(index, max_hit, x, z, *, size=1, level=0):
        return SimpleNamespace(
            index=index, name="Target", type_id=max_hit, size=size, cur_x=x, cur_z=z, level=level,
            hp=100, max_hp=100, dead=False, spawn_generation=2, retaliate_queue=[],
            last_combat=0, defn=SimpleNamespace(ops={2: "Attack"}),
        )

    def swing(self):
        bow = self.player.worn[3]
        method = self.registry.get_ranged(bow)
        if method is None:
            return swing_ranged(self.equipment, self.npc_combat, self.player, self.player.combat, self.primary, 100)
        return _registry_weapon_attack(self.equipment, self.player, self.player.combat,
                                       self.primary, bow, method, 100, ranged=True)

    def test_all_variants_use_the_venator_profile(self):
        for bow in venator.VENATOR_BOWS:
            self.assertEqual(self.equipment.weapon_fx(bow).attack_range, 6)
            # ItemAliases shares the profile, not the definition's attackAnim.
            expected = 426 if bow in (30434, 30436) else 9858
            self.assertEqual(self.equipment.weapon_attack_animation(bow, 1, "range", against_npc=True), expected)
            shot = ranged_profile(bow, "SHORTBOW").shots[0]
            self.assertEqual((shot.travel_graphic, shot.launch_graphic, shot.hit_delay(6), shot.hit_delay(7)),
                             (2291, 2289, 1, 2))

    def test_echo_ricochets_from_live_npcs_and_spends_one_charge(self):
        self.player.worn[3] = item_stack(venator.ECHO_VENATOR_BOW, 1, {venator.CHARGES_KEY: 1, "copy": 7})
        pvn = "api.combat.combat_scripts.combat_pvn."
        module = "content.items.venator_bow."
        shared = "api.combat.method.impl.ranged_combat_method."
        with (patch(pvn + "_play_player_anim"), patch(pvn + "_play_npc_anim"),
              patch(pvn + "_send_player_spotanim"), patch(pvn + "_synth_sound"),
              patch(pvn + "_broadcast_proj_anim") as arrow, patch(pvn + "add_ranged_xp"),
              patch(pvn + "spend_quiver_shot") as spend,
              patch(module + "npc_in_multiway", side_effect=lambda npc, _: npc is not self.other),
              patch(module + "_broadcast_proj_anim") as ricochet, patch(module + "_synth_sound") as sound,
              patch(module + "after_equipment_change") as refresh, patch(module + "mes"),
              patch(shared + "add_ranged_xp"), patch(shared + "random.randint", side_effect=lambda lo, hi: hi)):
            self.assertTrue(self.swing())
        first = arrow.call_args.args[1]
        self.assertEqual(
            (first.spotanim, first.start_time, first.end_time, first.start_height, first.end_height,
             first.angle, first.progress, first.source_index, first.target_index),
            (2291, 31, 56, 156, 146, 255, 11, 0, 8),
        )
        self.assertEqual(
            [(f.spotanim, f.start_time, f.end_time, f.start_height, f.end_height, f.angle, f.progress,
              f.source_index, f.target_index) for f in (c.args[1] for c in ricochet.call_args_list)],
            [(2007, 56, 71, 124, 124, 127, 0, 8, 9), (2007, 71, 86, 124, 124, 127, 0, 9, 8)],
        )
        hits = self.player.combat.pending_hits
        self.assertEqual([(h.target_index, h.delay, h.damage) for h in hits],
                         [(7, 2, 22), (8, 2, 20), (7, 3, 14)])
        self.assertEqual(hits[1].target_life, (self.secondary, 2))
        self.assertEqual([c.args[1] for c in sound.call_args_list], [6672, 6735])
        spend.assert_called_once_with(self.player, self.primary, 13, 102)
        refresh.assert_called_once()
        self.assertEqual(self.player.worn[3][0], venator.ECHO_VENATOR_BOW_UNCHARGED)
        self.assertEqual(item_meta(self.player.worn[3]), {"copy": 7})

    def test_single_way_still_spends_one_charge(self):
        self.player.worn[3] = item_stack(venator.VENATOR_BOW, 1, {venator.CHARGES_KEY: 3})
        method = self.registry.get_ranged(self.player.worn[3])
        style = self.equipment.ranged_fight_style(venator.VENATOR_BOW, 1)
        module = "content.items.venator_bow."
        with (patch(module + "npc_in_multiway", return_value=False),
              patch(module + "_broadcast_proj_anim") as launch):
            method.hits(self.player, self.player.combat, self.primary, style, 100, 56, 2)
        launch.assert_not_called()
        self.assertEqual(venator.charges(self.player.worn[3]), 2)
        self.assertEqual(self.player.combat.pending_hits, [])

    def test_large_target_bounces_from_the_centre_and_respects_the_plane(self):
        large = self.npc(1, 1, 3200, 3200, size=4)
        candidate = self.npc(2, 1, 3199, 3200)
        self.assertEqual(venator.bounce_distance(large, candidate), 3)
        large.size = 2
        self.assertEqual(venator.bounce_distance(large, candidate), 1)
        candidate.level = 1
        self.assertEqual(venator.bounce_distance(large, candidate), float("inf"))

    def test_inventory_charge_then_uncharge_preserves_echo_id(self):
        inv = _get_inv(self.player)
        inv[:2] = [(venator.ECHO_VENATOR_BOW_UNCHARGED, 1), (venator.ESSENCE, 6)]
        key = EventBus.compose_key(venator.ECHO_VENATOR_BOW_UNCHARGED, venator.ESSENCE)
        module = "content.items.venator_bow."
        with (patch("api.player_output.ui_api.count_dialog") as prompt, patch(module + "mes"), patch(module + "inv_send"),
              patch(module + "item_statement") as dialog,
              patch("engine.game.inv._stackable_ids", return_value={venator.ESSENCE})):
            self.assertTrue(self.bus.publish("held_u", key, session=self.player, first_slot=0))
            prompt.call_args.args[2](4)
            self.assertEqual(inv[0][0], venator.ECHO_VENATOR_BOW)
            self.assertEqual(venator.charges(inv[0]), 4)
            self.assertEqual(inv[1], (venator.ESSENCE, 2))
            self.assertTrue(self.bus.publish("held_op5", venator.ECHO_VENATOR_BOW, session=self.player, slot=0))
        self.assertEqual(inv[0], (venator.ECHO_VENATOR_BOW_UNCHARGED, 1))
        self.assertEqual(inv[1], (venator.ESSENCE, 6))
        self.assertEqual([call.args[1] for call in dialog.call_args_list],
                         [venator.ECHO_VENATOR_BOW, venator.ECHO_VENATOR_BOW_UNCHARGED])

    def test_bank_configuration_uses_banked_essence_and_zero_refunds(self):
        bank = get_inv(self.player, INV_BANK)
        self.player.open_modal_ifaces = list(banking.BANK_MODAL)
        self.player.varps.get_varbit = Mock(return_value=0)
        bank[:2] = [(venator.ESSENCE, 4),
                    item_stack(venator.ECHO_VENATOR_BOW, 1, {venator.CHARGES_KEY: 2, "copy": 3})]
        inv = _get_inv(self.player)
        inv[0] = (venator.ESSENCE, 20)
        module = "content.items.venator_bow."
        with (patch(module + "count_dialog") as prompt, patch(module + "mes"), patch(module + "inv_send")):
            bank_item_ops.on_main_op(self.player, self.server, bank_item_ops.OP_CONFIGURE_CHARGES, 1)
            self.assertIn("(0 - 6)", prompt.call_args.args[1])
            prompt.call_args.args[2](100)
            self.assertEqual(venator.charges(bank[0]), 6)
            self.assertEqual(item_meta(bank[0])["copy"], 3)
            self.assertIsNone(bank[1])

            bank_item_ops.on_main_op(self.player, self.server, bank_item_ops.OP_CONFIGURE_CHARGES, 0)
            prompt.call_args.args[2](0)
        self.assertEqual(bank[0][0], venator.ECHO_VENATOR_BOW_UNCHARGED)
        self.assertEqual(item_meta(bank[0]), {"copy": 3})
        self.assertEqual(bank[1], (venator.ESSENCE, 6))
        self.assertEqual(inv[0], (venator.ESSENCE, 20))

    def test_bank_prompt_refuses_stacks_and_stale_bows(self):
        bank = get_inv(self.player, INV_BANK)
        self.player.open_modal_ifaces = list(banking.BANK_MODAL)
        bank[:2] = [(venator.VENATOR_BOW_UNCHARGED, 2), (venator.ESSENCE, 5)]
        module = "content.items.venator_bow."
        with patch(module + "count_dialog") as prompt, patch(module + "mes") as message:
            bank_item_ops.on_main_op(self.player, self.server, bank_item_ops.OP_CONFIGURE_CHARGES, 0)
            prompt.assert_not_called()
            self.assertIn("one venator bow", message.call_args.args[1])
            original = item_stack(venator.VENATOR_BOW_UNCHARGED, 1, {"copy": 8})
            bank[0] = original
            bank_item_ops.on_main_op(self.player, self.server, bank_item_ops.OP_CONFIGURE_CHARGES, 0)
            resume = prompt.call_args.args[2]
            bank[0] = item_stack(venator.VENATOR_BOW_UNCHARGED, 1, {"copy": 9})
            resume(5)
            self.assertEqual(bank[1], (venator.ESSENCE, 5))
            bank[0] = original
            self.player.open_modal_ifaces = [banking.IFACE_BANKMAIN]
            resume(5)
        self.assertEqual(bank[1], (venator.ESSENCE, 5))
        self.assertEqual(venator.charges(bank[0]), 0)

    def test_shards_require_confirmation_and_a_slot_for_the_bow(self):
        inv = _get_inv(self.player)
        inv[:] = [(995, 1)] * inv.size
        inv[0] = (venator.SHARD, 6)
        module = "content.items.venator_bow."
        self.player.ui = InterfaceState(self.bus)
        self.player.packet_writer = self.player.writer = Mock()
        self.player.varps.flush_changed.return_value = ()

        def combine():
            self.assertTrue(self.bus.publish("held_op1", venator.SHARD, session=self.player))
            self.assertTrue(self.player.ui.contains_modal(229))
            dialogs.handle_resume_pausebutton(self.bus, self.player, (229, 4, -1), {})
            self.assertTrue(self.player.ui.contains_modal(219))

        def confirm(pick):
            dialogs.handle_resume_pausebutton(self.bus, self.player, (219, 1, pick), {})

        with (patch(module + "mes") as message, patch(module + "inv_send"),
              patch(module + "_synth_sound") as sound, patch(module + "item_statement") as result,
              patch("engine.game.inv._stackable_ids", return_value={venator.SHARD})):
            combine()
            confirm(2)
            confirm(1)
            self.assertEqual(inv[0], (venator.SHARD, 6))
            message.assert_not_called()
            combine()
            confirm(1)
            self.assertEqual(inv[0], (venator.SHARD, 6))
            message.assert_called_once()
            sound.assert_not_called()
            combine()
            with patch.object(self.player, "invs", {}):
                confirm(1)
            sound.assert_not_called()
            combine()
            inv[0] = (venator.SHARD, 5)
            confirm(1)
            confirm(1)
            self.assertEqual(inv[0], (venator.VENATOR_BOW_UNCHARGED, 1))
            sound.assert_called_once_with(self.player, 6647)
            self.assertEqual(result.call_args.args[1], venator.VENATOR_BOW_UNCHARGED)

    def test_full_bank_refuses_refund_without_dropping_charges(self):
        bank = get_inv(self.player, INV_BANK)
        self.player.open_modal_ifaces = list(banking.BANK_MODAL)
        self.player.bank_capacity = 1
        bow = item_stack(venator.VENATOR_BOW, 1, {venator.CHARGES_KEY: 3})
        bank[0] = bow
        module = "content.items.venator_bow."
        with patch(module + "count_dialog") as prompt, patch(module + "mes") as message:
            bank_item_ops.on_main_op(self.player, self.server, bank_item_ops.OP_CONFIGURE_CHARGES, 0)
            prompt.call_args.args[2](0)
            self.assertIn("enough space", message.call_args.args[1])
        self.assertIs(bank[0], bow)
        self.assertEqual(bank.occupied_space(), 1)
