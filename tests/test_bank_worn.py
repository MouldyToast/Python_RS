import unittest

from api.bank import bank_transactions
from api.config import refs
from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts
from api.inv_plugin.held_op_script import HeldOpScript
from api.player_output import ui_api
from api.player_output.interfaces import IfEvent
from content.interfaces.bank import bank, deposit_box
from content.interfaces.equipment_tab import EquipmentTabPlugin
from content.interfaces.gameframe import move_gameframe
from content.pets.pet import PetScript
from engine.game.item import item_stack
from engine.game.player_queue import delay
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, effect_codecs, player_codecs
from net.interface_output import move_sub, set_text
from net.player_info import PlayerInfoState
from net.social_codecs import game_message
from tests.bank_fixture import BankEquipmentFixture, BankPacketTestCase

SWORD = (1323, 1)
OTHER_SWORD = (1277, 1)
COINS = (995, 1)
SHARK = (385, 1)
SIDE = (15, 4)
WEAPON = (12, 71)
QUIVER = (12, 119)
BULK = (12, 49)


class EquipmentTests(BankEquipmentFixture, BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.player.logged_in = True
        self.player.player_index = 1
        self.player.player_info_state = PlayerInfoState(1)
        self.player.ui.set_top_level(161)
        self.player.ui.open_overlay(387, 161, 80)
        self.server.tick = 30
        self.server.combat_system.equipment_slot_comps = {3: (84, 13)}
        PetScript().startup(self.bus, self.server)
        EquipmentTabPlugin().startup(self.bus, self.server)
        self.backpack[4] = SWORD

    def test_equipment_speed_text_targets(self):
        self.assertEqual(refs.components.equipment_tooltip[:2], (84, 51))
        self.button((387, 1), 1)
        self.assertIn(set_text(84, 52, "Base: 2.4s"), self.output)
        self.assertIn(set_text(84, 53, "Actual: 2.4s"), self.output)
        text_packet, prefix = set_text(84, 54, "")
        self.assertFalse(any(packet == text_packet and payload.startswith(prefix[:4])
                             for packet, payload in self.output))

    def test_closed_panel_cannot_equip_or_drag(self):
        self.button((85, 0), 1, 4, 1323)
        self.packet(client_encoders.if_buttond(85 << 16, 4, 2, 1323, -1))
        self.assertEqual(self.backpack[4], SWORD)
        self.assertIsNone(self.worn[3])
        self.assertFalse(self.output)

    def test_static_controls_reject_other_ops_and_slots(self):
        for child in (1, 3, 5, 7):
            for op, slot in ((2, -1), (1, 0)):
                with self.subTest(child=child, op=op, slot=slot):
                    self.output.clear()
                    self.button((387, child), op, slot)
                    self.assertFalse(self.output)
        self.player.ui.open_overlay(320, 161, 80)
        for child in (1, 3, 5, 7):
            self.button((387, child), 1)
        self.assertFalse(self.output)

    def test_panels_replace_each_other_and_interrupt_only_on_valid_open(self):
        action = self.player.interaction = object()
        follow = self.player.follow_target = object()
        self.player.target_x = 3224
        self.player.client_route_requested = True
        self.player.combat.target_index = 5
        self.button((387, 1), 2)
        self.assertIs(self.player.interaction, action)
        self.assertIs(self.player.follow_target, follow)
        self.assertNotIn(player_codecs.reset_map_flag(), self.output)
        self.assertTrue(self.player.client_route_requested)
        self.button((387, 1), 1)
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(self.player.follow_target)
        self.assertEqual(self.output.count(player_codecs.reset_map_flag()), 1)
        self.assertFalse(self.player.client_route_requested)
        self.assertEqual(self.player.target_x, -1)
        self.assertIsNone(self.player.combat.target_index)
        self.assertEqual(self.player.player_info_state.pending_face_entity, -1)
        self.assertEqual(self.player.player_info_state.pending_seq, (-1, 0))
        self.assertIn(effect_codecs.player_spot(1, -1, 0, 0, 0), self.output)
        self.assertEqual(self.player.open_modal_ifaces, [84, 85])
        self.button((387, 3), 1)
        self.assertEqual(self.player.open_modal_ifaces, [464, 238])
        self.assertFalse(self.player.ui.has_event(85, 0, 4, IfEvent.Op1))
        self.button((387, 5), 1)
        self.assertEqual(self.player.open_modal_ifaces, [4])
        self.button((387, 7), 1)
        self.assertIn(game_message("You do not have a follower."), self.output)

    def test_delay_and_deathkeep_combat_boundary(self):
        delay(self.player, 1)
        for child in (1, 3, 5):
            self.button((387, child), 1)
            self.assertFalse(getattr(self.player, "open_modal_ifaces", None))
        delay(self.player, 0)
        self.player.combat.last_combat = 22
        self.button((387, 5), 1)
        self.assertFalse(getattr(self.player, "open_modal_ifaces", None))
        self.server.tick += 1
        self.button((387, 5), 1)
        self.assertEqual(self.player.open_modal_ifaces, [4])

    def test_stale_item_lost_grants_and_lost_side(self):
        self.button((387, 1), 1)
        self.button((85, 0), 1, 4, 1277)
        self.assertEqual(self.backpack[4], SWORD)
        self.player.ui.set_events(85, 0, 2, 2, 0)
        drag = client_encoders.if_buttond(85 << 16, 4, 2, 1323, -1)
        self.packet(drag)
        self.player.ui.set_events(85, 0, 4, 4, 0)
        self.button((85, 0), 1, 4, 1323)
        self.assertEqual(self.backpack[4], SWORD)
        self.worn[3] = OTHER_SWORD
        ui_api.if_close_sub(self.player, ui_api.SIDEMODAL)
        self.button((84, 13), 1, -1, 1277)
        self.assertEqual(self.worn[3], OTHER_SWORD)
        self.assertEqual(self.player.open_modal_ifaces, [84])

    def test_stats_clicks_refresh_once_per_change_across_frame_moves(self):
        self.button((387, 1), 1)
        for frame in (548, 164, 161):
            source = [ui_api.translate_target(self.player, *c) for c in (ui_api.MAINMODAL, ui_api.SIDEMODAL)]
            move_gameframe(self.player, frame)
            for old, comp in zip(source, (ui_api.MAINMODAL, ui_api.SIDEMODAL)):
                self.assertIn(move_sub(*old, *ui_api.translate_target(self.player, *comp)), self.output)
        self.output.clear()
        self.button((85, 0), 10, 4, 1323)
        self.assertEqual(self.output, [game_message("Examine 1323")])
        self.button((85, 0), 1, 4, 1323)
        self.assertEqual(self.worn[3], SWORD)
        self.button((84, 13), 10)
        self.button((84, 13), 1, -1, 1277)
        self.assertEqual(self.worn[3], SWORD)
        self.button((84, 13), 1)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed", "changed"])
        text_packet, prefix = set_text(84, 24, "")
        self.assertEqual(sum(packet == text_packet and payload.startswith(prefix[:4])
                             for packet, payload in self.output), 2)
        self.assertEqual(self.player.open_modal_ifaces, [84, 85])

    def test_inventory_and_equip_release_follow_without_clearing_the_walk(self):
        HeldOpScript().startup(self.bus, self.server)
        self.player.ui.open_overlay(149, 161, 79)
        self.backpack[4] = (11866, 1)
        for op in (3, 2):
            self.player.follow_target = object()
            self.player.followed_teleport_serial = 1
            self.player.player_info_state.set_face_player(2)
            self.player.target_x = 3224
            self.player.ctrl_run = True
            self.button((149, 0), op, 4, 11866)
            self.assertIsNone(self.player.follow_target)
            self.assertIsNone(self.player.followed_teleport_serial)
            self.assertIsNone(self.player.player_info_state.active_face_entity)
            self.assertEqual(self.player.target_x, 3224)
            self.assertTrue(self.player.ctrl_run)
        self.assertEqual(self.worn[12], (11866, 1))

    def test_backpack_rub_does_not_equip_a_ring_with_wear_on_op_one(self):
        HeldOpScript().startup(self.bus, self.server)
        self.player.ui.open_overlay(149, 161, 79)
        self.backpack[4] = (11866, 1)
        self.button((149, 0), 3, 4, 11866)
        self.assertEqual(self.backpack[4], (11866, 1))
        self.assertFalse(self.changes)
        self.button((149, 0), 2, 4, 11866)
        self.assertEqual(self.worn[12], (11866, 1))
        self.assertEqual(self.changes, ["changed"])

    def test_equipment_and_bank_panels_dispatch_the_configured_wear_operation(self):
        actions = []
        operations = ((11866, 1), (1323, 2), (31043, 4))
        for item, op in operations:
            self.bus.subscribe(f"held_op{op}", item, lambda obj_id, op, **_: actions.append((obj_id, op)))
        self.button((387, 1), 1)
        for component, op in (((85, 0), 1), (SIDE, 1), ((15, 3), 9)):
            if component == SIDE:
                self.open()
            for item, expected in operations:
                with self.subTest(component=component, item=item):
                    actions.clear()
                    self.backpack[4] = (item, 1)
                    self.button(component, op, 4, item)
                    self.assertEqual(actions, [(item, expected)])
                    self.assertEqual(self.backpack[4], (item, 1))
        self.assertFalse(self.changes)

    def test_drag_redraw_delay_and_browser_replay(self):
        self.button((387, 1), 1)
        drag = client_encoders.if_buttond(85 << 16, 4, 2, 6512, 1323)
        delay(self.player, 1)
        self.packet(drag)
        self.button((85, 0), 1, 4, 1323)
        self.assertEqual(self.backpack[4], SWORD)
        delay(self.player, 0)
        self.packet(drag)
        self.assertEqual(self.backpack[2], SWORD)
        self.player.browser_client = True
        self.backpack[4] = OTHER_SWORD
        swap = client_encoders.if_buttond(85 << 16, 2, 4, 1323, 1277)
        self.packet(swap)
        self.packet(swap)
        self.assertEqual((self.backpack[2], self.backpack[4]), (OTHER_SWORD, SWORD))
        self.assertEqual(self.player.open_modal_ifaces, [84, 85])

    def test_replacement_close_and_logout_reject_late_input(self):
        for reason in ("replace", "close", "logout"):
            with self.subTest(reason=reason):
                self.button((387, 1), 1)
                if reason == "replace":
                    self.button((387, 3), 1)
                elif reason == "close":
                    ui_api.close_modals(self.player)
                else:
                    PlayerLogoutProcess({}, None).queue_logout(self.player)
                self.output.clear()
                self.button((85, 0), 1, 4, 1323)
                self.packet(client_encoders.if_buttond(85 << 16, 4, 2, 1323, -1))
                self.assertEqual(self.backpack[4], SWORD)
                self.assertFalse(self.output)


class BankWornTests(BankEquipmentFixture):
    def bonus_packet(self):
        # Retain the existing source-to-destination mapping, including
        # the equipment interface's historical range/magic defence mapping.
        texts = equipment_bonus_texts(self.ctx, self.player)
        return set_text(*refs.components.bankmain_stabatt,
                        texts[refs.components.equipment_stabatt])

    def test_open_sends_bonuses_without_worn_toggle_handler(self):
        self.worn[3] = SWORD
        self.open()
        self.assertIn(self.bonus_packet(), self.output)
        self.assertFalse(self.bus.contains("if_button", (12 << 16) | 107))
        text_packets = [packet for packet in self.output if packet[0] == set_text(12, 0, "")[0]]
        self.assertEqual(len(text_packets), 19)  # capacity plus 18 bonuses

    def test_worn_side_equips_and_removes_through_real_equipment_api(self):
        self.worn[3] = OTHER_SWORD
        self.backpack[4] = SWORD
        self.open()
        self.output.clear()
        self.player.varps.set_varp(301, 1)
        self.click(SIDE, 1, 4)
        self.assertEqual((self.worn[3], self.backpack[4]), (SWORD, OTHER_SWORD))
        self.assertEqual(self.player.player_info_state.worn_objs[3], SWORD[0])
        self.assertEqual(self.player.varps.get_varp(301), 0)
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)
        self.assertTrue(bank.is_bank_open(self.player))
        self.output.clear()
        self.click(WEAPON, 1)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.backpack[0], SWORD)
        self.assertIsNone(self.player.player_info_state.worn_objs[3])
        self.assertEqual(self.changes, ["changed", "changed"])
        self.assertIn(self.bonus_packet(), self.output)

    def test_bank_worn_actions_preserve_the_bank_and_respect_player_delay(self):
        self.backpack[4] = SWORD
        self.worn[3] = OTHER_SWORD
        self.open()
        delay(self.player, 2)
        self.click(SIDE, 1, 4)
        self.click(WEAPON, 1)
        self.assertEqual((self.backpack[4], self.worn[3]), (SWORD, OTHER_SWORD))
        self.assertEqual(self.changes, [])
        self.assertTrue(bank.is_bank_open(self.player))

    def test_worn_and_backpack_examine_do_not_refresh_bonuses(self):
        self.worn[3] = SWORD
        self.backpack[0] = OTHER_SWORD
        self.open()
        self.output.clear()
        self.click(WEAPON, 10)
        self.assertEqual(self.output, [game_message("Examine 1323")])
        self.output.clear()
        self.click(SIDE, 10, 0)
        self.assertEqual(self.output, [game_message("A razor sharp shortsword.")])
        self.assertEqual(self.changes, [])

    def test_single_and_bulk_deposits_store_the_held_max_cape(self):
        self.open()
        for component, op in (((12, 69), 2), (BULK, 1)):
            with self.subTest(component=component):
                self.worn[1] = item_stack(13342, 1, {"test": 42})
                self.click(component, op)
                self.assertIsNone(self.worn[1])
                self.assertEqual(self.bank[0], (13280, 1))
                self.assertEqual(self.bank[0].meta, {"test": 42})
                self.bank.clear()

    def test_single_worn_deposit_preserves_metadata_and_ignores_backpack_lock(self):
        charged = item_stack(SWORD[0], 1, {"charges": 17})
        self.worn[3] = charged
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 3)
        self.open()
        self.output.clear()
        self.click(WEAPON, 2)
        self.assertIs(self.bank[0], charged)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)

    def test_extra_quiver_button_keeps_existing_ammo_slot_mapping(self):
        self.worn[13] = (882, 17)
        self.open()
        self.click(QUIVER, 2)
        self.assertEqual(self.bank[0], (882, 17))
        self.assertIsNone(self.worn[13])
        self.assertEqual(self.changes, ["changed"])

    def test_worn_side_deposit_and_bulk_deposit_preserve_refresh_rules(self):
        self.backpack[3] = SHARK
        self.worn[3] = SWORD
        self.open()
        self.output.clear()
        self.click(SIDE, 9, 3)
        self.assertEqual(self.bank[0], SHARK)
        self.assertIsNone(self.backpack[3])
        self.assertEqual(self.changes, [])
        self.assertIn(self.bonus_packet(), self.output)
        self.output.clear()
        self.click(BULK)
        self.assertEqual(self.bank[1], SWORD)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        # Bulk worn deposit historically updates equipment but does not
        # refresh the bank bonus texts. Do not change that in a move.
        self.assertNotIn(self.bonus_packet(), self.output)

    def test_full_bank_and_full_backpack_keep_worn_item(self):
        self.worn[3] = SWORD
        self.bank[0] = COINS
        self.player.bank_capacity = 1
        self.backpack[:] = [SHARK] * self.backpack.size
        self.open()
        self.output.clear()
        self.click(WEAPON, 2)
        self.assertEqual(self.worn[3], SWORD)
        self.assertEqual(self.output, [game_message("You don't have enough space in your bank account.")])
        self.output.clear()
        self.click(WEAPON, 1)
        self.assertEqual(self.worn[3], SWORD)
        self.assertEqual(self.changes, [])
        self.assertIn(self.bonus_packet(), self.output)

    def test_deposit_box_single_and_bulk_use_same_real_equipment_updates(self):
        self.worn[3] = SWORD
        self.worn[13] = (882, 17)
        deposit_box.open_deposit_box(self.player, self.server)
        self.output.clear()
        child = next(child for child, slot in deposit_box.COMP_BOX_WORN_SLOTS.items() if slot == 3)
        self.click((192, child), 2)
        self.assertEqual(self.bank[0], SWORD)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)
        self.click((192, deposit_box.COMP_BOX_DEPOSIT_WORN))
        self.assertEqual(self.bank[1], (882, 17))
        self.assertTrue(self.worn.is_empty())
        self.assertEqual(self.changes, ["changed", "changed"])


if __name__ == "__main__":
    unittest.main()
