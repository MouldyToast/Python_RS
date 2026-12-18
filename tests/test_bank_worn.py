"""Revision-243 bank worn panel and shared deposit-box equipment entry points."""
import unittest

from api.bank import bank_transactions
from api.config import refs
from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts
from content.interfaces.bank import bank, deposit_box
from engine.game.item import item_stack
from engine.game.player_queue import delay
from engine.process.player_input_process import PlayerInputProcess
from content.interfaces.equipment_tab import EquipmentTabPlugin
from net import client_encoders, interface_codecs
from net.interface_output import set_text
from net.social_codecs import game_message
from tests.bank_fixture import BankEquipmentFixture

SWORD = (1323, 1)
OTHER_SWORD = (1277, 1)
COINS = (995, 1)
SHARK = (385, 1)
SIDE = (15, 4)
WEAPON = (12, 71)
QUIVER = (12, 119)
BULK = (12, 49)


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

    def test_equipment_side_redrawn_drag_keeps_the_stats_modal(self):
        self.server.combat_system.equipment_bonus_texts = lambda player: equipment_bonus_texts(self.ctx, player)
        EquipmentTabPlugin().startup(self.bus, self.server)
        self.backpack[4] = SWORD
        self.click(refs.components.wornitems_equipment)
        _, payload = client_encoders.if_buttond(85 << 16, 4, 2, 6512, 1323)
        PlayerInputProcess._handle_component_pair(
            self.input, self.player, interface_codecs.decode_if_buttond(payload), "if_drag")
        self.assertEqual((self.backpack[4], self.backpack[2]), (None, SWORD))
        self.assertEqual(self.player.open_modal_ifaces, [84, 85])

    def test_equipment_side_drag_and_equip_keep_the_stats_modal(self):
        combat = self.server.combat_system
        combat.equipment_bonus_texts = lambda session: equipment_bonus_texts(self.ctx, session)
        EquipmentTabPlugin().startup(self.bus, self.server)
        self.backpack[4] = SWORD
        self.click(refs.components.wornitems_equipment)
        drag = client_encoders.if_buttond(85 << 16, 4, 2, 1323, -1)
        for ticks in (1, 0):
            with self.subTest(ticks=ticks):
                delay(self.player, ticks)
                PlayerInputProcess._handle_component_pair(
                    self.input, self.player, interface_codecs.decode_if_buttond(drag[1]), "if_drag")
                self.assertEqual(self.backpack[4 if ticks else 2], SWORD)
                self.click((85, 0), 1, 4 if ticks else 2)
                self.assertEqual(self.worn[3], None if ticks else SWORD)
                self.assertEqual(self.player.open_modal_ifaces, [84, 85])
        self.assertEqual(self.changes, ["changed"])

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
