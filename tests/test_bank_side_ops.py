"""Revision-243 bankside masks and looting-bag panel via normal dispatch."""
import unittest

from api.bank import bank_storage, bank_transactions
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close
from content.interfaces.bank import bank_side_ops, bank_controls, deposit_box
from engine.game.inv import INV_BANK, INV_INVENTORY, INV_LOOTING_BAG, get_inv
from engine.game.item import item_stack
from net.protocol import encode_if_set_events, encode_varp
from net.protocol_defs_r243 import ServerProt
from net.state_codecs import encode_inv_full, encode_inv_partial, encode_inv_stop
from net.social_codecs import game_message
from tests.bank_fixture import BankEquipmentFixture

BAG = (11941, 1)
SWORD = (1323, 1)
SHARK = (385, 1)
COINS = (995, 4)
SIDE = (15, 3)
BAG_GRID = (15, 11)
BANK_ALL = (15, 6)
DISMISS = (15, 8)
BOX_GRID = (192, 24)


class BankSideOpsTests(BankEquipmentFixture):
    def setUp(self):
        super().setUp()
        self.bag = get_inv(self.player, INV_LOOTING_BAG)

    def masks(self):
        return tuple(self.player.varps.get_varp(i) for i in (261, 262, 263, 264))

    def view(self):
        return (self.player.varps.get_varbit(9727), self.player.varps.get_varp(4385))

    def open_bag(self, slot=0):
        self.backpack[slot] = BAG
        self.open()
        self.output.clear()
        self.click(SIDE, 9, slot)

    def test_masks_respect_wearpos_wear_index_static_ops_and_pouch_bits(self):
        # 11866 uses param_148=1; crystal bow 4213 has no iop2.
        # A clue's iop2 is not a wear op; static param_595 wins.
        self.backpack[:10] = [SWORD, SHARK, (113, 1), BAG, (2677, 1),
                              (11866, 1), (4213, 1), (5511, 1),
                              (20724, 1), (12791, 1)]
        self.backpack[27] = SWORD
        for bit, count in ((603, 1), (605, 2), (13682, 7)):
            self.player.varps.set_varbit(bit, count)
        for varp in (261, 262, 263, 264):
            self.player.varps.set_varp(varp, 255)
        _flush_varps(self.player)
        self.output.clear()
        bank_side_ops.refresh_side_ops(self.player, self.server)
        _flush_varps(self.player)
        wear = (1 << 27) | (1 << 5) | 1
        self.assertEqual(self.masks(), (21, wear, 14, 0))
        self.assertEqual(self.output, [encode_varp(i, v, "")[:2] for i, v in
                                     ((262, wear), (263, 14), (261, 21), (264, 0))])
        self.output.clear()
        bank_side_ops.refresh_side_ops(self.player, self.server)
        _flush_varps(self.player)
        self.assertEqual(self.output, [])

    def test_bank_and_box_extra_wear_update_real_equipment_and_masks(self):
        self.backpack[0] = SWORD
        self.backpack[2] = (11866, 1)
        self.open()
        self.assertEqual(self.masks(), (0, 5, 0, 0))
        self.click(SIDE, 9, 0)
        self.assertEqual(self.worn[3], SWORD)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(self.masks(), (0, 4, 0, 0))
        deposit_box.open_deposit_box(self.player, self.server)
        self.click(BOX_GRID, 9, 2)
        self.assertEqual(self.worn[12], (11866, 1))
        self.assertIsNone(self.backpack[2])
        self.assertEqual(self.masks(), (0, 0, 0, 0))
        self.assertEqual(self.changes, ["changed", "changed"])

    def test_extra_op_resyncs_only_granted_empty_slots(self):
        self.backpack[0] = SWORD
        self.open()
        for slot in (-1, 1, self.backpack.size):
            self.output.clear()
            self.click(SIDE, 9, slot)
            expected = [encode_inv_full(INV_INVENTORY, self.backpack)[:2]] if slot == 1 else []
            self.assertEqual(self.output, expected)
            self.assertEqual(self.backpack[0], SWORD)
        self.assertEqual(self.changes, [])

    def test_consumables_and_essence_pouches_remain_inert(self):
        entries = [SHARK, (113, 1), (5509, 1), (5511, 1), (26786, 1), (2677, 1)]
        self.backpack[:len(entries)] = entries
        self.player.varps.set_varbit(604, 2)
        self.open()
        self.output.clear()
        with self.assertLogs("rsprox.content.bank", level="INFO") as messages:
            for slot in range(len(entries)):
                self.click(SIDE, 9, slot)
        self.assertEqual(self.output, [])
        self.assertEqual(list(self.backpack)[:len(entries)], entries)
        self.assertEqual(self.masks(), (2, 0, 3, 0))
        self.assertEqual(self.changes, [])
        self.assertTrue(any("pouch obj 5511 (base 5510)" in line for line in messages.output))
        self.assertTrue(any("consume obj 385" in line for line in messages.output))

    def test_bag_open_grant_and_inventory_precede_view_varps(self):
        self.bag[4] = SHARK
        self.open_bag()
        self.assertEqual(self.view(), (1, BAG[0]))
        self.assertEqual(self.masks(), (0, 0, 1, 0))
        flags = bank_controls._ops(1, 2, 3, 4, 5, 6, 7, 8, 10) | IfEvent.Depth1
        self.assertEqual(self.output, [
            encode_if_set_events(*BAG_GRID, 0, self.bag.size-1, flags),
            encode_inv_full(INV_LOOTING_BAG, self.bag)[:2],
            encode_varp(115, self.player.varps.get_varp(115), "")[:2],
            encode_varp(4385, BAG[0], "")[:2],
        ])
        self.assertEqual(self.backpack[0], BAG)

    def test_bag_display_ends_once_on_dismiss_or_bank_close(self):
        self.open_bag()
        self.click(SIDE, 9, 0)
        self.click(DISMISS)
        self.assertNotIn(INV_LOOTING_BAG, self.player.inv_transmitted)
        self.assertIn(INV_BANK, self.player.inv_transmitted)
        self.assertFalse(self.player.ui.has_event(*BAG_GRID, 0, IfEvent.Op10))
        self.click(SIDE, 9, 0)
        if_close(self.player, self.bus)
        self.assertNotIn(INV_LOOTING_BAG, self.player.inv_transmitted)
        self.assertEqual(self.output.count(encode_inv_stop(INV_LOOTING_BAG)[:2]), 2)

    def test_box_extra_op_cannot_open_a_bank_side_panel(self):
        self.backpack[0] = BAG
        deposit_box.open_deposit_box(self.player, self.server)
        self.click(BOX_GRID, 9, 0)
        self.assertNotIn(INV_LOOTING_BAG, self.player.inv_transmitted)
        self.assertEqual(self.view(), (0, 0))

    def test_tab_note_flips_keep_bag_and_dismiss_mirrors_view(self):
        self.bag[1] = SHARK
        self.bank[:2] = [COINS, SHARK]
        bank_storage.set_tab_size(self.player, 1, 1)
        self.open_bag()
        self.output.clear()
        self.click((12, 10), 1, 11)
        self.assertEqual(self.view(), (1, BAG[0]))
        self.click((12, 25))
        self.assertEqual(self.view(), (1, BAG[0]))
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 1)
        self.output.clear()
        self.click(DISMISS, 2)
        self.assertEqual(self.output, [])
        self.assertEqual(self.view(), (1, BAG[0]))
        self.click(DISMISS)
        self.assertEqual(self.view(), (0, 0))
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 1)

    def test_reopen_resets_view_before_opening_interfaces(self):
        self.open_bag()
        if_close(self.player, self.bus)
        self.assertEqual(self.view(), (1, BAG[0]))
        self.output.clear()
        self.open()
        self.assertEqual(self.view(), (0, 0))
        first_open = next(i for i, p in enumerate(self.output) if p[0] == ServerProt.IF_OPENSUB)
        for varp in (115, 4385):
            packet = encode_varp(varp, self.player.varps.get_varp(varp), "")[:2]
            self.assertLess(self.output.index(packet), first_open)

    def test_bulk_loot_banks_noted_and_charged_items_ignoring_backpack_locks(self):
        charged = item_stack(SWORD[0], 1, {"charges": 17})
        self.bank[0] = COINS
        bank_storage.set_tab_size(self.player, 1, 1)
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 1)
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 4)
        self.bag[4] = (386, 3)
        self.bag[9] = charged
        self.open_bag()
        self.output.clear()
        self.click(BANK_ALL)
        self.assertEqual(list(self.bank)[:3], [COINS, (385, 3), charged])
        self.assertIs(self.bank[2], charged)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 3)
        self.assertTrue(self.bag.is_empty())
        self.assertEqual(self.view(), (1, BAG[0]))
        self.assertEqual(self.output, [encode_inv_partial(INV_LOOTING_BAG, self.bag, [4, 9])[:2],
                                       encode_inv_partial(INV_BANK, self.bank, [1, 2])[:2],
                                       encode_varp(867, self.player.varps.get_varp(867), "")[:2]])

    def test_partial_bulk_loot_full_bank_and_empty_bag_feedback(self):
        self.bag[0] = COINS
        self.bag[1] = SHARK
        self.player.bank_capacity = 1
        self.open_bag()
        self.output.clear()
        self.click(BANK_ALL, 2)
        self.assertEqual(self.output, [])
        self.click(BANK_ALL)
        self.assertEqual(self.bank[0], COINS)
        self.assertIsNone(self.bag[0])
        self.assertEqual(self.bag[1], SHARK)
        self.assertEqual(self.output, [
            game_message("You don't have enough space in your bank account."),
            encode_inv_partial(INV_LOOTING_BAG, self.bag, [0])[:2],
            encode_inv_partial(INV_BANK, self.bank, [0])[:2],
        ])
        self.output.clear()
        self.click(BANK_ALL)
        self.assertEqual(self.output, [
            game_message("You don't have enough space in your bank account."),
            encode_inv_full(INV_LOOTING_BAG, self.bag)[:2],
        ])
        self.bag[1] = None
        self.output.clear()
        self.click(BANK_ALL)
        self.assertEqual(self.output, [game_message("You have nothing to deposit."),
                                       encode_inv_partial(INV_LOOTING_BAG, self.bag, [1])[:2]])

    def test_bag_examine_and_unimplemented_individual_ops_do_not_move_items(self):
        self.bag[0] = SHARK
        self.open_bag()
        self.output.clear()
        self.click(BAG_GRID, 10, 0)
        self.assertEqual(self.output, [game_message("I'd better be careful eating this.")])
        self.output.clear()
        for op in range(1, 9):
            self.click(BAG_GRID, op, 0)
        self.click(BAG_GRID, 10, -1)
        self.click(BAG_GRID, 10, self.bag.size)
        self.assertEqual(self.output, [])
        self.assertEqual(self.bag[0], SHARK)
        self.assertTrue(self.bank.is_empty())


if __name__ == "__main__":
    unittest.main()
