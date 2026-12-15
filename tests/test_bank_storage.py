"""Regression coverage for the bank's packed tabs and item-form helpers."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch, call

from api.bank import bank_item_forms, bank_storage
from api.mechanics.service_payment import pay_service_fee
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from content.interfaces.bank import bank as banking
from engine.game.inv import INV_BANK, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore


SHARK, NOTE, PLACEHOLDER = 385, 386, 15469
COINS = 995


class BankStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        objs = _parse_config_dump(dump)
        cls.server = SimpleNamespace(entity_defs=SimpleNamespace(
            objs=objs, objs_by_sym={obj.sym_name: obj for obj in objs.values() if obj.sym_name},
        ))

    def setUp(self):
        # Revision 243 dump.varbit and varp.sym: two tab sizes per parent
        # varp, with the selected tab sharing bankcert with withdraw-notes.
        store = VarbitStore()
        parents = (867, 1052, 1053, 1793, 3750)
        for tab, bit in bank_storage.VARBIT_TAB_SIZE.items():
            start = 13 if tab % 2 == 0 else 0
            store.defs[bit] = (parents[(tab - 1) // 2], start, start + 12)
        store.defs[banking.VARBIT_CURRENT_TAB] = (115, 4, 7)
        store.defs[banking.VARBIT_WITHDRAW_NOTES] = (115, 0, 0)
        store.defs[banking.VARBIT_LEAVE_PLACEHOLDERS] = (1053, 29, 29)
        self.player = Player(username="Banker", varps=PlayerVarps(store))
        self.bank = get_inv(self.player, INV_BANK)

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
        self.player.varps.set_varbit(banking.VARBIT_CURRENT_TAB, 2)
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
        self.player.varps.set_varbit(banking.VARBIT_CURRENT_TAB, 1)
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
        self.player.varps.set_varbit(banking.VARBIT_CURRENT_TAB, 3)
        self.player.varps.set_varbit(banking.VARBIT_WITHDRAW_NOTES, 1)
        self.player.varps.set_varbit(banking.VARBIT_LEAVE_PLACEHOLDERS, 1)
        bank_storage.reorder_tabs(self.player, self.bank, 3, 1)
        self.assert_packed([(13, 1), (14, 1), (10, 1), (11, 1), (12, 1), (15, 1)],
                           [2, 2, 1])
        bank_storage.collapse_tab(self.player, self.bank, 2)
        self.assert_packed([(13, 1), (14, 1), (12, 1), (15, 1), (10, 1), (11, 1)],
                           [2, 1])
        self.assertEqual(self.player.varps.get_varbit(banking.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.player.varps.get_varbit(banking.VARBIT_WITHDRAW_NOTES), 1)
        self.assertEqual(self.player.varps.get_varbit(banking.VARBIT_LEAVE_PLACEHOLDERS), 1)

    def test_compress_repairs_gaps_and_relabels_emptied_tabs(self):
        charged = item_stack(1323, 1, {"charges": 9})
        self.fill([None, None, (SHARK, 1), None, None, charged, None, (COINS, 20)],
                  [2, 3, 1])
        self.player.varps.set_varbit(banking.VARBIT_CURRENT_TAB, 3)
        bank_storage.compress_bank(self.player, self.bank)
        self.assert_packed([(SHARK, 1), charged, (COINS, 20)], [1, 1])
        self.assertIs(self.bank[1], charged)
        self.assertEqual(self.player.varps.get_varbit(banking.VARBIT_CURRENT_TAB), 0)

    def test_remove_placeholders_from_one_tab_does_not_remove_other_tabs(self):
        self.fill([(PLACEHOLDER, 0), (SHARK, 4), (PLACEHOLDER, 0), (COINS, 5)], [2, 1])
        self.assertTrue(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 1))
        self.assert_packed([(SHARK, 4), (PLACEHOLDER, 0), (COINS, 5)], [1, 1])
        self.assertFalse(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 1))
        self.assertTrue(bank_storage.remove_tab_placeholders(self.player, self.server, self.bank, 2))
        self.assert_packed([(SHARK, 4), (COINS, 5)], [1])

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

    def test_normal_interface_deposit_withdraw_placeholder_and_refill(self):
        self.fill([(COINS, 20)], [1])
        self.player.varps.set_varbit(banking.VARBIT_CURRENT_TAB, 1)
        backpack = _get_inv(self.player)
        backpack[0] = (NOTE, 4)
        with (patch.object(banking, "inv_send") as send,
              patch.object(banking, "_refresh_side_ops") as refresh,
              patch("engine.game.inv._STACKABLE", {COINS, NOTE})):
            banking.deposit(self.player, self.server, 0, 4)
            self.assert_packed([(COINS, 20), (SHARK, 4)], [2])
            self.assertIsNone(backpack[0])
            self.assertEqual(send.call_args_list, [call(self.player, backpack), call(self.player, self.bank)])
            send.reset_mock()
            self.player.varps.set_varbit(banking.VARBIT_WITHDRAW_NOTES, 1)
            banking.withdraw(self.player, self.server, 1, 4, placehold=True)
            self.assert_packed([(COINS, 20), (PLACEHOLDER, 0)], [2])
            self.assertEqual(backpack[0], (NOTE, 4))
            self.assertEqual(send.call_args_list, [call(self.player, backpack), call(self.player, self.bank)])
            banking.deposit(self.player, self.server, 0, 4)
            self.assert_packed([(COINS, 20), (SHARK, 4)], [2])
            self.assertEqual(refresh.call_count, 3)
