"""Regression coverage for bank storage, item forms and transactions."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch, call

from api.bank import bank_item_forms, bank_storage, bank_transactions
from api.mechanics.service_payment import pay_service_fee
from api.player.player import Player
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank_looting_bag, bank_side_ops, bank_worn, deposit_box
from engine.game.inv import INV_BANK, INV_LOOTING_BAG, INV_WORN, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore
from tests.fixtures import item_definitions, loaded_dumps


SHARK, NOTE, PLACEHOLDER = 385, 386, 15469
COINS = 995


class BankStorageTests(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace(entity_defs=item_definitions())
        store = VarbitStore()
        store.defs.update(loaded_dumps().varbit_defs)
        self.player = Player(username="Banker", varps=PlayerVarps(store))
        self.bank = get_inv(self.player, INV_BANK)
        self.player.inv_transmitted = {INV_BANK}

    def track_transfers(self):
        effects = Mock()
        self.enterContext(patch("engine.game.inv.inv_send", effects.send))
        self.enterContext(patch.multiple(bank_item_ops, inv_send=effects.send, mes=effects.message))
        return effects

    def fill(self, entries, sizes):
        self.bank[:len(entries)] = entries
        for tab, size in enumerate(sizes, 1):
            bank_storage.set_tab_size(self.player, tab, size)
        self.player.varps.dirty.clear()
        self.bank.modified.clear()

    def tabs(self):
        return [bank_storage.tab_size(self.player, tab) for tab in range(1, 10)]

    def assert_packed(self, entries, sizes):
        self.assertEqual(list(self.bank)[:len(entries)], entries)
        self.assertTrue(all(entry is None for entry in list(self.bank)[len(entries):]))
        self.assertEqual(self.tabs(), list(sizes) + [0] * (9 - len(sizes)))

    def test_note_placeholder_and_missing_definition_relations(self):
        self.assertEqual(bank_item_forms.uncert(self.server, NOTE), SHARK)
        self.assertEqual(bank_item_forms.uncert(self.server, SHARK), SHARK)
        self.assertEqual(bank_item_forms.cert(self.server, SHARK), NOTE)
        self.assertIsNone(bank_item_forms.cert(self.server, NOTE))
        self.assertIsNone(bank_item_forms.cert(self.server, COINS))
        self.assertEqual(bank_item_forms.placeholder_for(self.server, SHARK), PLACEHOLDER)
        self.assertTrue(bank_item_forms.is_placeholder(self.server, PLACEHOLDER))
        self.assertFalse(bank_item_forms.is_placeholder(self.server, SHARK))
        self.assertIsNone(bank_item_forms.placeholder_for(self.server, PLACEHOLDER))
        empty = SimpleNamespace()
        self.assertEqual(bank_item_forms.uncert(empty, NOTE), NOTE)
        self.assertIsNone(bank_item_forms.cert(empty, SHARK))
        self.assertIsNone(bank_item_forms.placeholder_for(empty, SHARK))
        self.assertFalse(bank_item_forms.is_placeholder(empty, PLACEHOLDER))

    def test_placement_honors_existing_placeholder_even_at_capacity_and_preserves_metadata(self):
        charged = item_stack(1323, 1, {"charges": 7})
        self.fill([(PLACEHOLDER, 0), charged, (COINS, 10)], [1, 1])
        self.player.bank_capacity = 3
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 2)
        self.assertTrue(bank_storage.add_banked_item(self.player, self.server, self.bank, SHARK, 4))
        self.assert_packed([(SHARK, 4), charged, (COINS, 10)], [1, 1])
        self.assertFalse(bank_storage.add_banked_item(self.player, self.server, self.bank, 379, 1))
        self.player.bank_capacity = 4
        # Deposit into numbered tab 2: create a gap before the main tab.
        self.assertTrue(bank_storage.add_banked_item(self.player, self.server, self.bank, 379, 1))
        self.assert_packed([(SHARK, 4), charged, (379, 1), (COINS, 10)], [1, 2])
        self.assertIs(self.bank[1], charged)
        self.assertFalse(bank_storage.add_banked_item(self.player, self.server, self.bank, COINS, 0x7fffffff))
        self.assertEqual(self.bank[3], (COINS, 10))

    def test_separate_metadata_stack_does_not_merge_into_plain_stack(self):
        self.fill([(1323, 2), (COINS, 10)], [1])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        target = bank_storage.bank_place(self.player, self.server, self.bank, 1323, 800,
                                     separate=True)
        self.assertEqual(target, 1)
        charged = item_stack(1323, 1, {"charges": 15})
        self.bank[target] = charged
        self.assert_packed([(1323, 2), charged, (COINS, 10)], [2])
        self.assertEqual(bank_storage.bank_place(self.player, self.server, self.bank, 1323, 800), 0)

    def test_reorder_collapse_and_compact_keep_tab_sizes_and_shared_bits(self):
        self.fill([(10, 1), (11, 1), (12, 1), (13, 1), (14, 1), (15, 1)],
                  [2, 1, 2])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 3)
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        self.player.varps.set_varbit(bank_transactions.VARBIT_LEAVE_PLACEHOLDERS, 1)
        bank_storage.reorder_tabs(self.player, self.bank, 3, 1)
        self.assert_packed([(13, 1), (14, 1), (10, 1), (11, 1), (12, 1), (15, 1)],
                           [2, 2, 1])
        bank_storage.collapse_tab(self.player, self.bank, 2)
        self.assert_packed([(13, 1), (14, 1), (12, 1), (15, 1), (10, 1), (11, 1)],
                           [2, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_LEAVE_PLACEHOLDERS), 1)

    def test_compress_repairs_gaps_and_relabels_emptied_tabs(self):
        charged = item_stack(1323, 1, {"charges": 9})
        self.fill([None, None, (SHARK, 1), None, None, charged, None, (COINS, 20)],
                  [2, 3, 1])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 3)
        bank_storage.compress_bank(self.player, self.bank)
        self.assert_packed([(SHARK, 1), charged, (COINS, 20)], [1, 1])
        self.assertIs(self.bank[1], charged)
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)

    def test_tab_trim_does_not_dirty_an_equal_copy_moving_across_the_boundary(self):
        first, second = [item_stack(4151, 1, {"charges": 3}) for _ in range(2)]
        self.fill([None, first, second], [2, 1])
        bank_storage.trim_tab(self.player, self.bank, 1)
        self.assertIs(self.bank[0], first)
        self.assertIs(self.bank[1], second)
        self.assertEqual(self.bank.modified, {0, 2})
        self.assert_packed([first, second], [1, 1])

    def test_remove_placeholders_from_one_tab_does_not_remove_other_tabs(self):
        self.fill([(PLACEHOLDER, 0), (SHARK, 4), (PLACEHOLDER, 0), (COINS, 5)], [2, 1])
        self.assertTrue(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 1))
        self.assert_packed([(SHARK, 4), (PLACEHOLDER, 0), (COINS, 5)], [1, 1])
        self.assertFalse(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 1))
        self.assertTrue(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 2))
        self.assert_packed([(SHARK, 4), (COINS, 5)], [1])

    def test_bank_debit_rejects_short_or_nonpositive_payment_without_writes(self):
        coins = item_stack(COINS, 5, {"source": "reward"})
        for amount in (7, 0, -1):
            with self.subTest(amount=amount):
                self.fill([coins, (SHARK, 1)], [1, 1])
                self.bank.modified.add(1)
                paid = bank_storage.remove_banked_item(self.player, self.bank, COINS, amount)
                self.assertIs(self.bank[0], coins)
                self.assert_packed([coins, (SHARK, 1)], [1, 1])
                self.assertEqual(self.bank.modified, {1})
                self.assertFalse(self.player.varps.dirty)
                self.assertIs(paid, False)

    def test_bank_debit_packs_emptied_tabs_and_preserves_remaining_metadata(self):
        tagged = item_stack(COINS, 6, {"source": "reward"})
        bow = item_stack(1323, 1, {"charges": 3})
        self.fill([(COINS, 1), (COINS, 2), (COINS, 3), tagged, bow, (SHARK, 2)], [2, 1, 2])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 3)
        self.assertIs(bank_storage.remove_banked_item(self.player, self.bank, COINS, 8), True)
        self.assert_packed([(COINS, 4), bow, (SHARK, 2)], [2])
        self.assertEqual(item_meta(self.bank[0]), item_meta(tagged))
        self.assertIs(self.bank[1], bow)
        self.assertEqual(bank_storage.current_tab(self.player), 0)
        self.assertIs(bank_storage.remove_banked_item(self.player, self.bank, COINS, 4), True)
        self.assert_packed([bow, (SHARK, 2)], [1])

    def test_invalid_bank_refund_cannot_open_a_gap_in_a_numbered_tab(self):
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        entries = [(SHARK, 1), (COINS, 5)]
        for amount in (bank_storage.MAX_STACK_SIZE + 1, 0, -1):
            with self.subTest(amount=amount):
                self.fill(entries, [1])
                self.assertFalse(bank_storage.add_banked_item(self.player, self.server, self.bank, 379, amount))
                self.assert_packed(entries, [1])
                self.assertFalse(self.bank.modified)
                self.assertFalse(self.player.varps.dirty)

    def test_service_fee_debits_one_container_and_compacts_multiple_stacks(self):
        charged = item_stack(1323, 1, {"charges": 5})
        self.fill([(COINS, 5), (SHARK, 1), (COINS, 4), (COINS, 6), charged], [2, 1])
        backpack = _get_inv(self.player)
        backpack[0] = (COINS, 3)
        self.assertIsNone(pay_service_fee(self.player, 17, bank_first=True))
        self.assertEqual(backpack[0], (COINS, 3))
        self.assertIs(pay_service_fee(self.player, 7, bank_first=True), self.bank)
        self.assert_packed([(SHARK, 1), (COINS, 2), (COINS, 6), charged], [1, 1])
        self.assertIs(self.bank[3], charged)
        self.assertEqual(backpack[0], (COINS, 3))

    def test_bank_first_fee_falls_back_to_inventory_without_a_partial_debit(self):
        self.fill([(COINS, 5), (SHARK, 1)], [1])
        backpack = _get_inv(self.player)
        backpack[:2] = [(COINS, 3), (COINS, 4)]
        for fee in (0, -1):
            with self.subTest(fee=fee), self.assertRaises(ValueError):
                pay_service_fee(self.player, fee, bank_first=True)
        self.assertIs(pay_service_fee(self.player, 7, bank_first=True), backpack)
        self.assertTrue(backpack.is_empty())
        self.assert_packed([(COINS, 5), (SHARK, 1)], [1])
        self.assertFalse(self.bank.modified)
        self.assertFalse(self.player.varps.dirty)

    def test_normal_interface_deposit_withdraw_placeholder_and_refill(self):
        self.fill([(COINS, 20)], [1])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        backpack = _get_inv(self.player)
        backpack[0] = (NOTE, 4)
        with (patch.object(bank_item_ops, "inv_send") as send,
              patch("engine.game.inv.inv_send", send),
              patch.object(bank_side_ops, "refresh_side_ops") as refresh,
              patch("engine.game.inv._STACKABLE", {COINS, NOTE})):
            bank_item_ops.deposit(self.player, self.server, 0, 4)
            self.assert_packed([(COINS, 20), (SHARK, 4)], [2])
            self.assertIsNone(backpack[0])
            self.assertEqual(send.call_args_list, [call(self.player, backpack), call(self.player, self.bank)])
            send.reset_mock()
            self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
            bank_item_ops.withdraw(self.player, self.server, 1, 4, placehold=True)
            self.assert_packed([(COINS, 20), (PLACEHOLDER, 0)], [2])
            self.assertEqual(backpack[0], (NOTE, 4))
            self.assertEqual(send.call_args_list, [call(self.player, backpack), call(self.player, self.bank)])
            bank_item_ops.deposit(self.player, self.server, 0, 4)
            self.assert_packed([(COINS, 20), (SHARK, 4)], [2])
            self.assertEqual(refresh.call_count, 3)

    def test_clicked_slot_first_and_deposit_box_routes_to_same_transaction(self):
        backpack = _get_inv(self.player)
        for slot in (0, 2, 5):
            backpack[slot] = (SHARK, 1)
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        # Bulk locks do not block an explicit clicked-slot deposit.
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 5)
        effects = self.track_transfers()
        with patch.object(bank_side_ops, "refresh_side_ops", effects.refresh):
            # Bank-side op3 means Deposit-1; the clicked slot must drain first.
            bank_item_ops.on_side_op(self.player, self.server, None, 3, 5)
            self.assertIsNone(backpack[5])
            self.assertEqual(backpack[0], (SHARK, 1))
            self.assert_packed([(SHARK, 1)], [1])
            # Deposit-box op3 means Deposit-5, capped by the backpack total.
            deposit_box._on_box_grid_op(self.player, self.server, None, 3, 2)
            self.assertTrue(backpack.is_empty())
            self.assert_packed([(SHARK, 3)], [1])
        self.assertEqual(effects.mock_calls, [
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
        ])

    def test_metadata_deposit_preserves_instances_and_refreshes_after_partial_failure(self):
        self.player.bank_capacity = 2
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        backpack = _get_inv(self.player)
        first = item_stack(1323, 1, {"charges": 2})
        clicked = item_stack(1323, 1, {"charges": 5})
        later = item_stack(1323, 1, {"charges": 7})
        backpack[0], backpack[4], backpack[7] = first, clicked, later
        effects = self.track_transfers()
        with patch.object(bank_side_ops, "refresh_side_ops", effects.refresh):
            bank_item_ops.deposit(self.player, self.server, 4, 3)
            self.assert_packed([clicked, first], [2])
            self.assertIs(self.bank[0], clicked)
            self.assertIs(self.bank[1], first)
            self.assertIs(backpack[7], later)
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "You don't have enough space in your bank account."),
                call.send(self.player, backpack), call.send(self.player, self.bank),
                call.refresh(self.player, self.server),
            ])
            effects.reset_mock()
            # Even if no metadata item moved, this branch refreshes both containers.
            bank_item_ops.deposit(self.player, self.server, 7, 1)
        self.assertEqual(effects.mock_calls, [
            call.message(self.player, "You don't have enough space in your bank account."),
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
        ])
        self.assertIs(backpack[7], later)

    def test_deposit_overflow_and_stale_slot_feedback_distinct(self):
        self.fill([(SHARK, 0x7fffffff)], [1])
        backpack = _get_inv(self.player)
        backpack[0] = (NOTE, 1)
        effects = self.track_transfers()
        with patch.object(bank_side_ops, "refresh_side_ops", effects.refresh):
            bank_item_ops.deposit(self.player, self.server, 0, 1)
            bank_item_ops.deposit(self.player, self.server, -1, 1)
            bank_item_ops.deposit(self.player, self.server, 0, 0)
            bank_item_ops.deposit(self.player, self.server, 1, 1)
            bank_item_ops.withdraw(self.player, self.server, self.bank.size, 1)
            bank_item_ops.withdraw(self.player, self.server, 1, 1)
        self.assertEqual(effects.mock_calls, [
            call.message(self.player, "You already have a full stack of that item in the bank."),
            call.send(self.player, backpack),
            call.send(self.player, self.bank),
        ])
        self.assertEqual(backpack[0], (NOTE, 1))
        self.assert_packed([(SHARK, 0x7fffffff)], [1])

    def test_bulk_deposit_locks_ignore_toggle_and_first_failure_stop(self):
        backpack = _get_inv(self.player)
        self.fill([(COINS, 2)], [1])
        self.player.bank_capacity = 2
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        backpack[0] = (SHARK, 1)
        backpack[1] = (NOTE, 4)
        backpack[2] = (379, 1)
        backpack[3] = (COINS, 5)
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1)
        effects = self.track_transfers()
        with patch.object(bank_side_ops, "refresh_side_ops", effects.refresh):
            bank_item_ops.on_deposit_inventory(self.player, self.server)
            self.assert_packed([(COINS, 2), (SHARK, 4)], [2])
            self.assertEqual(list(backpack)[:4], [(SHARK, 1), None, (379, 1), (COINS, 5)])
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "You don't have enough space in your bank account."),
                call.send(self.player, backpack), call.send(self.player, self.bank),
                call.refresh(self.player, self.server),
            ])
            effects.reset_mock()
            # Only locked item remains. Bulk reports nothing to deposit,
            # then ignore-locks allows the same item into its existing stack.
            backpack[2] = backpack[3] = None
            bank_item_ops.on_deposit_inventory(self.player, self.server)
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "You have nothing to deposit."),
            ])
            effects.reset_mock()
            self.player.varps.set_varbit(bank_transactions.VARBIT_LOCKS_IGNORE, 1)
            bank_item_ops.on_deposit_inventory(self.player, self.server)
        self.assertEqual(effects.mock_calls, [
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
        ])
        self.assert_packed([(COINS, 2), (SHARK, 5)], [2])
        self.assertTrue(backpack.is_empty())

    def test_worn_single_and_looting_bag_bulk_do_not_inherit_backpack_locks(self):
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1)
        worn = get_inv(self.player, INV_WORN)
        bag = get_inv(self.player, INV_LOOTING_BAG)
        charged = item_stack(1323, 1, {"charges": 17})
        worn[0] = charged
        bag[0] = (NOTE, 3)
        effects = self.track_transfers()
        with (patch.multiple(bank_worn, inv_send=effects.send, mes=effects.message,
                             send_bonuses=effects.bonuses),
              patch.object(bank_looting_bag, "inv_send", effects.send)):
            bank_worn.on_worn_slot_op(self.player, self.server, None, 0, 2,
                                      refresh_side_ops=effects.refresh)
            bank_looting_bag.on_deposit(self.player, self.server, 1,
                                      deposit_all=bank_item_ops.deposit_all)
        self.assert_packed([charged, (SHARK, 3)], [])
        self.assertIs(self.bank[0], charged)
        self.assertIsNone(worn[0])
        self.assertIsNone(bag[0])
        self.assertEqual(effects.mock_calls, [
            call.send(self.player, self.bank), call.send(self.player, worn),
            call.bonuses(self.player, None), call.refresh(self.player, self.server),
            call.send(self.player, bag), call.send(self.player, self.bank),
        ])

    def test_partial_withdraw_then_full_inventory_refusal_keeps_tab_and_placeholder_state(self):
        self.fill([(SHARK, 4), (COINS, 10)], [1])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        self.player.varps.set_varbit(bank_transactions.VARBIT_LEAVE_PLACEHOLDERS, 1)
        backpack = _get_inv(self.player)
        for i in range(backpack.size - 2):
            backpack[i] = (379, 1)
        effects = self.track_transfers()
        with (patch.object(bank_side_ops, "refresh_side_ops", effects.refresh),
              patch("engine.game.inv._STACKABLE", {COINS, NOTE})):
            bank_item_ops.on_main_op(self.player, self.server, 7, 0)
            self.assert_packed([(SHARK, 2), (COINS, 10)], [1])
            self.assertEqual(list(backpack)[-2:], [(SHARK, 1), (SHARK, 1)])
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "You don't have enough inventory space to withdraw that many."),
                call.send(self.player, backpack), call.send(self.player, self.bank),
                call.refresh(self.player, self.server),
            ])
            effects.reset_mock()
            bank_item_ops.withdraw(self.player, self.server, 0, 2)
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "You don't have enough inventory space."),
            ])
            effects.reset_mock()
            backpack[0] = None
            self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
            bank_item_ops.withdraw(self.player, self.server, 0, 2)
        self.assert_packed([(PLACEHOLDER, 0), (COINS, 10)], [1])
        self.assertEqual(backpack[0], (NOTE, 2))
        self.assertEqual(effects.mock_calls, [
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
        ])

    def test_withdraw_metadata_caps_by_clicked_stack_and_falls_back_from_note(self):
        first = item_stack(1323, 1, {"charges": 3})
        second = item_stack(1323, 1, {"charges": 9})
        self.fill([first, second, (COINS, 5)], [1, 1])
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 2)
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        backpack = _get_inv(self.player)
        effects = self.track_transfers()
        with (patch.object(bank_side_ops, "refresh_side_ops", effects.refresh),
              patch("engine.game.inv._STACKABLE", {COINS, NOTE})):
            bank_item_ops.withdraw(self.player, self.server, 0, 20)
        self.assertEqual(backpack[0], first)
        self.assertEqual(item_meta(backpack[0]), {"charges": 3})
        self.assert_packed([second, (COINS, 5)], [1])
        self.assertIs(self.bank[0], second)
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(effects.mock_calls, [
            call.message(self.player, "This item cannot be withdrawn as a note."),
            call.send(self.player, backpack), call.send(self.player, self.bank),
            call.refresh(self.player, self.server),
        ])

    def test_bulk_worn_deposit_refreshes_equipment_only_after_bank_send(self):
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1)
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        worn = get_inv(self.player, INV_WORN)
        charged = item_stack(1323, 1, {"charges": 31})
        worn[0] = charged
        worn[1] = (SHARK, 1)
        effects = self.track_transfers()
        equip_ctx = object()
        with (patch.multiple(bank_worn, inv_send=effects.send, mes=effects.message),
              patch("api.inv_plugin.combat_equipment_ops.after_equipment_change", effects.equipment)):
            bank_worn.on_deposit_worn(self.player, self.server, equip_ctx,
                                      deposit_all=bank_item_ops.deposit_all)
        self.assert_packed([charged, (SHARK, 1)], [2])
        self.assertIs(self.bank[0], charged)
        self.assertTrue(worn.is_empty())
        self.assertEqual(effects.mock_calls, [
            call.send(self.player, self.bank), call.equipment(equip_ctx, self.player),
        ])

    def test_withdraw_note_fallback_and_partial_warning_order_and_coin_overflow(self):
        # Fire cape (6570) has no noted form. Preserve both warnings, then updates.
        self.fill([(6570, 3), (COINS, 10)], [1])
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        backpack = _get_inv(self.player)
        for i in range(backpack.size - 1):
            backpack[i] = (379, 1)
        effects = self.track_transfers()
        with (patch.object(bank_side_ops, "refresh_side_ops", effects.refresh),
              patch("engine.game.inv._STACKABLE", {COINS, NOTE})):
            bank_item_ops.withdraw(self.player, self.server, 0, 3)
            self.assertEqual(backpack[backpack.size - 1], (6570, 1))
            self.assert_packed([(6570, 2), (COINS, 10)], [1])
            self.assertEqual(effects.mock_calls, [
                call.message(self.player, "This item cannot be withdrawn as a note."),
                call.message(self.player, "You don't have enough inventory space to withdraw that many."),
                call.send(self.player, backpack), call.send(self.player, self.bank),
                call.refresh(self.player, self.server),
            ])
            effects.reset_mock()
            backpack[0] = (COINS, 0x7fffffff)
            bank_item_ops.withdraw(self.player, self.server, 1, 1)
        self.assertEqual(effects.mock_calls, [
            call.message(self.player, "You don't have enough inventory space."),
        ])
        self.assertEqual(backpack[0], (COINS, 0x7fffffff))
        self.assert_packed([(6570, 2), (COINS, 10)], [1])
