"""Revision-243 item-grid routing and quantity dialogs through normal input."""
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_storage, bank_transactions
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank_controls, deposit_box
from content.items import venator_bow
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_INVENTORY
from engine.game.item import item_meta, item_stack
from engine.process.player_input_process import PlayerInputProcess
from net import script_codecs
from net.state_codecs import encode_inv_full, encode_inv_partial
from net.social_codecs import game_message
from tests.bank_fixture import BankEquipmentFixture

GRID = (12, 12)
SIDE = (15, 3)
DEPOSIT_INV = (12, 47)
QTY_X = (12, 35)
BOX_GRID = (192, 24)
COINS = (995, 20)
SHARK = (385, 1)
NOTE = (386, 1)
PLACEHOLDER = (15469, 0)
QTY = bank_controls.VARBIT_QUANTITY_TYPE
REQUESTED = bank_controls.VARBIT_REQUESTED_QUANTITY


class BankItemOpsTests(BankEquipmentFixture):
    def setUp(self):
        super().setUp()
        self.server.dumps_loader = self.loader
        self.enterContext(patch("engine.game.inv._STACKABLE", None))

    def resume(self, amount):
        PlayerInputProcess._handle_resume_countdialog(self.input, self.player, amount)

    def test_deposit_fixed_default_and_remembered_quantities(self):
        self.open()
        for op, mode, remembered, amount in (
            (2, 0, 0, 1), (2, 1, 0, 5), (2, 2, 0, 10),
            (2, 3, 4, 4), (2, 3, 0, 1), (2, 4, 0, 20),
            (3, 4, 0, 1), (4, 0, 0, 5), (5, 0, 0, 10),
            (6, 0, 7, 7), (6, 0, 0, 1), (8, 0, 0, 20),
        ):
            with self.subTest(op=op, mode=mode, remembered=remembered):
                self.bank[0] = None
                self.backpack[0] = COINS
                self.player.varps.set_varbit(QTY, mode)
                self.player.varps.set_varbit(REQUESTED, remembered)
                _flush_varps(self.player)
                self.output.clear()
                self.click(SIDE, op, 0)
                self.assertEqual(self.bank[0], (995, amount))
                self.assertEqual(self.backpack[0], (995, 20 - amount) if amount < 20 else None)
                self.assertIsNone(self.player.pending_input)

    def test_withdraw_fixed_default_remembered_and_all_but_one(self):
        self.open()
        for op, mode, remembered, amount in (
            (1, 0, 0, 1), (1, 1, 0, 5), (1, 2, 0, 10),
            (1, 3, 4, 4), (1, 3, 0, 1), (1, 4, 0, 20),
            (2, 4, 0, 1), (3, 0, 0, 5), (4, 0, 0, 10),
            (5, 0, 7, 7), (5, 0, 0, 1), (7, 0, 0, 20), (8, 0, 0, 19),
        ):
            with self.subTest(op=op, mode=mode, remembered=remembered):
                self.bank[0] = COINS
                self.backpack[0] = None
                self.player.varps.set_varbit(QTY, mode)
                self.player.varps.set_varbit(REQUESTED, remembered)
                _flush_varps(self.player)
                self.output.clear()
                self.click(GRID, op, 0)
                self.assertEqual(self.backpack[0], (995, amount))
                self.assertEqual(self.bank[0], (995, 20 - amount) if amount < 20 else None)
                self.assertIsNone(self.player.pending_input)
        self.bank[0] = (995, 1)
        self.output.clear()
        self.click(GRID, 8, 0)
        self.assertEqual(self.bank[0], (995, 1))
        self.assertEqual(self.output, [])

    def test_deposit_x_and_withdraw_x_remember_amount_without_changing_default(self):
        self.backpack[0] = COINS
        self.open()
        self.click((12, 33), 1)  # 10 mode
        self.output.clear()
        self.click(SIDE, 7, 0)
        self.assertEqual(self.output, [script_codecs.run_client_script(108, "Enter amount:")])
        self.assertTrue(self.bank.is_empty())
        self.resume(-7)
        self.assertEqual(self.bank[0], (995, 7))
        self.assertEqual(self.backpack[0], (995, 13))
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 7)
        self.assertEqual(self.player.varps.get_varbit(QTY), 2)
        self.output.clear()
        self.click(GRID, 6, 0)
        self.assertEqual(self.output, [script_codecs.run_client_script(108, "Enter amount:")])
        self.resume(3)
        self.assertEqual(self.bank[0], (995, 4))
        self.assertEqual(self.backpack[0], (995, 16))
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 3)
        self.assertEqual(self.player.varps.get_varbit(QTY), 2)
        self.assertIsNone(self.player.pending_input)
        self.click(GRID, 6, 0)
        self.resume(0)
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 0)
        self.assertEqual(self.bank[0], (995, 4))

    def test_custom_quantity_button_and_swap_note_controls(self):
        self.open()
        self.click((12, 37))
        self.assertEqual(self.player.varps.get_varbit(QTY), 4)
        self.click(QTY_X, 2)
        self.assertEqual(self.player.varps.get_varbit(QTY), 4)
        self.resume(8)
        self.assertEqual(self.player.varps.get_varbit(QTY), 3)
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 8)
        self.click((12, 29))
        self.click(QTY_X, 1)
        self.assertEqual(self.player.varps.get_varbit(QTY), 3)
        self.assertIsNone(self.player.pending_input)
        self.click(QTY_X, 2)
        self.resume(0)
        self.assertEqual(self.player.varps.get_varbit(QTY), 0)
        self.click((12, 25))
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
        self.click((12, 23), 2)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 0)
        self.click((12, 23))
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 1)

    def test_deposit_x_rejects_a_different_copy_with_the_same_id(self):
        self.backpack[0] = item_stack(4151, 1, {"serial": 1})
        self.open()
        self.click(SIDE, 7, 0)
        self.assertIsNotNone(self.player.pending_input)
        self.backpack[0] = replacement = item_stack(4151, 1, {"serial": 2})
        self.output.clear()
        self.resume(1)
        self.assertIsNone(self.player.pending_input)
        self.assertIs(self.backpack[0], replacement)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 0)
        self.assertEqual(self.output, [])

    def test_pending_prompt_rejects_slot_changes_and_close(self):
        self.backpack[0] = COINS
        self.open()
        self.click(SIDE, 7, 0)
        self.backpack[0] = SHARK
        self.resume(1)
        self.assertIsNone(self.bank[0])
        self.assertEqual(self.backpack[0], SHARK)
        self.bank[0] = SHARK
        self.click(GRID, 6, 0)
        self.bank[0] = COINS
        self.resume(2)
        self.assertEqual(self.backpack[0], SHARK)
        self.assertEqual(self.bank[0], COINS)
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 0)
        self.click(GRID, 6, 0)
        if_close(self.player, self.bus)
        self.assertIsNone(self.player.pending_input)
        self.resume(3)
        self.assertEqual(self.bank[0], COINS)

    def test_box_custom_amount_remains_independent_and_uses_shared_deposit(self):
        self.backpack[0] = COINS
        self.open()
        self.player.varps.set_varbit(REQUESTED, 9)
        deposit_box.open_deposit_box(self.player, self.server)
        self.click(BOX_GRID, 5, 0)
        self.resume(6)
        self.assertEqual(self.bank[0], (995, 6))
        self.assertNotIn(INV_BANK, self.player.inv_transmitted)
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 6)
        self.assertEqual(self.player.varps.get_varbit(REQUESTED), 9)

    def test_placeholder_and_examine_precede_item_plugin_dispatch(self):
        self.bank[:2] = [PLACEHOLDER, SHARK]
        self.open()
        handler = Mock()
        for obj, op in ((PLACEHOLDER[0], 9), (SHARK[0], 11), (SHARK[0], 2)):
            self.bus.subscribe(bank_item_ops.BANK_ITEM_OP_EVENT, EventBus.compose_key(obj, op), handler)
        self.click(GRID, 9, 0)
        self.assertEqual(self.bank[0], PLACEHOLDER)
        self.click(GRID, 8, 0)
        self.assertEqual(self.bank[0], SHARK)
        self.assertIsNone(self.bank[1])
        handler.assert_not_called()
        self.output.clear()
        self.click(GRID, 11, 0)
        self.assertEqual(self.output, [game_message("I'd better be careful eating this.")])
        handler.assert_not_called()
        self.output.clear()
        self.click(GRID, 2, 0)
        handler.assert_called_once_with(session=self.player, bank=self.bank, slot=0, item=SHARK)
        self.assertEqual(self.bank[0], SHARK)
        self.assertEqual(self.output, [])
        self.assertTrue(self.backpack.is_empty())

    def start_venator(self):
        self.server.weapon_repo = Mock()
        venator_bow.VenatorBowPlugin().startup(self.bus, self.server)

    def test_venator_configure_charges_through_registered_item_op(self):
        self.start_venator()
        bow = item_stack(venator_bow.ECHO_VENATOR_BOW, 1, {venator_bow.CHARGES_KEY: 2, "copy": 3})
        self.bank[:3] = [(venator_bow.ESSENCE, 4), (venator_bow.ESSENCE, 6), bow]
        bank_storage.set_tab_size(self.player, 1, 2)
        self.open()
        self.click(GRID, 9, 2)
        self.assertIsNotNone(self.player.pending_input)
        self.bank[1] = (venator_bow.ESSENCE, 1)
        self.resume(12)
        charged = self.bank[0]
        self.assertEqual(bank_storage.tab_size(self.player, 1), 0)
        self.assertEqual(venator_bow.charges(charged), 7)
        self.assertEqual(item_meta(charged)["copy"], 3)
        self.assertTrue(self.backpack.is_empty())
        self.assertEqual(self.bank.occupied_space(), 1)

    def test_venator_requires_successful_debit_before_changing_the_bow(self):
        self.start_venator()
        bow = (venator_bow.VENATOR_BOW_UNCHARGED, 1)
        self.bank[:2] = [bow, (venator_bow.ESSENCE, 4)]
        self.open()
        self.click(GRID, 9, 0)
        self.output.clear()
        with patch.object(bank_storage, "remove_banked_item", return_value=False) as debit:
            self.resume(4)
        debit.assert_called_once_with(self.player, self.bank, venator_bow.ESSENCE, 4)
        self.assertIs(self.bank[0], bow)
        self.assertFalse(self.output)

    def test_venator_refund_rejects_overflow_then_reuses_placeholder_at_capacity(self):
        self.start_venator()
        bow = item_stack(venator_bow.VENATOR_BOW, 1, {venator_bow.CHARGES_KEY: 7, "copy": 3})
        stack = (venator_bow.ESSENCE, bank_storage.MAX_STACK_SIZE - 1)
        self.bank[:2] = [stack, bow]
        self.player.bank_capacity = 2
        bank_storage.set_tab_size(self.player, 1, 1)
        self.open()
        self.click(GRID, 9, 1)
        self.output.clear()
        self.resume(0)
        self.assertEqual(self.output, [game_message("You don't have enough space in your bank account.")])
        self.assertIs(self.bank[0], stack)
        self.assertIs(self.bank[1], bow)
        self.assertFalse(self.bank.modified)
        self.bank[0] = (27617, 0)
        self.click(GRID, 9, 1)
        self.resume(0)
        self.assertEqual(self.bank[:2], [(venator_bow.ESSENCE, 7), (venator_bow.VENATOR_BOW_UNCHARGED, 1)])
        self.assertEqual(item_meta(self.bank[1]), {"copy": 3})
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)

    def test_venator_refund_follows_bow_shifted_by_selected_tab_insertion(self):
        self.start_venator()
        bow = item_stack(venator_bow.ECHO_VENATOR_BOW, 1, {venator_bow.CHARGES_KEY: 8, "copy": 2})
        self.bank[:2] = [SHARK, bow]
        bank_storage.set_tab_size(self.player, 1, 1)
        self.open()
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        self.click(GRID, 9, 1)
        self.resume(3)
        self.assertEqual(self.bank[:2], [SHARK, (venator_bow.ESSENCE, 5)])
        self.assertEqual(item_meta(self.bank[2]), {venator_bow.CHARGES_KEY: 3, "copy": 2})
        self.assertEqual(bank_storage.tab_size(self.player, 1), 2)

    def test_venator_configuration_rejects_changed_charges_and_new_stacks(self):
        self.start_venator()
        self.open()
        for change in ("metadata", "stack"):
            with self.subTest(change=change):
                bow = (venator_bow.VENATOR_BOW_UNCHARGED, 1) if change == "stack" else item_stack(
                    venator_bow.VENATOR_BOW, 1, {venator_bow.CHARGES_KEY: 2})
                self.bank[:2] = [bow, (venator_bow.ESSENCE, 4)]
                self.click(GRID, 9, 0)
                self.assertIsNotNone(self.player.pending_input)
                if change == "stack":
                    self.bank[0] = (bow[0], 2)
                else:
                    item_meta(bow)[venator_bow.CHARGES_KEY] = 1
                selected = self.bank[0]
                self.resume(4)
                self.assertIsNone(self.player.pending_input)
                self.assertIs(self.bank[0], selected)
                self.assertEqual(self.bank[1], (venator_bow.ESSENCE, 4))

    def test_bulk_deposit_respects_locks_and_preserves_feedback(self):
        self.backpack[:3] = [SHARK, NOTE, COINS]
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1)
        self.open()
        self.output.clear()
        self.click(DEPOSIT_INV)
        self.assertEqual(self.backpack[0], SHARK)
        self.assertEqual(list(self.bank)[:2], [SHARK, COINS])
        self.assertEqual(self.output[:2], [
            encode_inv_full(INV_INVENTORY, self.backpack)[:2],
            encode_inv_partial(INV_BANK, self.bank, [0, 1])[:2],
        ])

    def test_empty_grid_slots_resync_and_invalid_slot_paths(self):
        self.open()
        self.output.clear()
        self.click(SIDE, 2, 1)
        self.assertEqual(self.output, [encode_inv_full(INV_INVENTORY, self.backpack)[:2]])
        self.output.clear()
        self.click(GRID, 2, 1)
        self.assertEqual(self.output, [encode_inv_full(INV_BANK, self.bank)[:2]])
        self.output.clear()
        self.click(SIDE, 2, -1)
        self.assertEqual(self.output, [])
        self.click(GRID, 2, -1)
        self.assertEqual(self.output, [])

    def test_empty_grid_slots_cannot_open_quantity_prompt(self):
        self.open()
        self.output.clear()
        for component, op in ((SIDE, 7), (GRID, 6)):
            for slot in (-1, 1):
                with self.subTest(component=component, slot=slot):
                    self.click(component, op, slot)
                    self.assertIsNone(self.player.pending_input)


if __name__ == "__main__":
    unittest.main()
