"""Revision-243 bank_side_locks (906) through both real bank host registrations."""

from unittest.mock import call

from api.bank import bank_transactions
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank, bank_controls, deposit_box, slot_locks
from tests.bank_fixture import BankEventTestCase, clicked_item

SHARK, NOTE, COINS = 385, 386, 995
LOCKS = bank_transactions.VARP_BANK_LOCKED_SLOTS
IGNORE = bank_transactions.VARBIT_LOCKS_IGNORE


class BankSlotLocksTests(BankEventTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)
        self.player.ui.set_events(*bank_item_ops.COMP_SIDE_ITEMS, 0, 27, bank_item_ops._MASK_SIDE_ITEMS)
        self.player.ui.set_events(*deposit_box.COMP_BOX_INVENTORY, 0, 27, deposit_box.BOX_EVENTS)

    def click(self, comp, op=1, **kwargs):
        ifid, child = comp[:2]
        if ifid != 906:
            mounted = [192] if ifid == 192 else [12, 15]
            if getattr(self.player, "open_modal_ifaces", None) != mounted:
                self.player.open_modal_ifaces = mounted
        if comp in (bank_item_ops.COMP_SIDE_ITEMS, deposit_box.COMP_BOX_INVENTORY):
            self.assertTrue(self.bus.publish_claimable("if_buttonx", (ifid << 16) | child,
                            session=self.player, op=op, obj=clicked_item(self.backpack, kwargs["sub"]), **kwargs))
            return
        self.assertTrue(self.bus.publish("if_button", (ifid << 16) | child,
                                        session=self.player, op=op, **kwargs))

    def mask(self):
        return self.player.varps.get_varp(LOCKS) & 0xffffffff

    def open_editor(self, box=False):
        self.click((192, deposit_box.COMP_BOX_LOCK_MENU) if box else (12, slot_locks.COMP_LOCKS))
        self.assertTrue(self.player.ui.contains_overlay(906))

    def test_toggle_guard_preserves_slot_bits_reserved_bits_and_signed_varp(self):
        self.open_editor()
        base = (1 << 27) | (1 << 28) | (1 << 29) | 1
        self.player.varps.set_varp(LOCKS, base)
        self.click(slot_locks.COMP_LOCKS_EXTRAOPTIONS, op=2)
        self.assertEqual(self.mask(), base)
        self.click(slot_locks.COMP_LOCKS_EXTRAOPTIONS)
        self.assertEqual(self.mask(), base | (1 << 31))
        self.assertLess(self.player.varps.get_varp(LOCKS), 0)
        self.click(slot_locks.COMP_LOCKS_IGNORE)
        self.assertEqual(self.mask(), base | (1 << 31) | (1 << 30))
        self.click(slot_locks.COMP_LOCKS_EXTRAOPTIONS)
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=0)
        self.assertEqual(self.mask(), base | (1 << 31) | (1 << 30))
        self.click(slot_locks.COMP_LOCKS_IGNORE, op=2)
        self.assertTrue(self.player.varps.get_varbit(IGNORE))
        self.click(slot_locks.COMP_LOCKS_IGNORE)
        self.click(slot_locks.COMP_LOCKS_EXTRAOPTIONS)
        self.assertEqual(self.mask(), base)
        self.assertEqual(self.effects.mock_calls, [])

    def test_editor_slot_edges_and_invalid_slots_do_not_change_control_bits(self):
        self.open_editor(box=True)
        flags = 1 << 31
        self.player.varps.set_varp(LOCKS, flags)
        self.click(slot_locks.COMP_LOCKS_SLOTS, op=2, sub=0)
        self.assertEqual(self.mask(), flags)
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=0)
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=27)
        expected = flags | 1 | (1 << 27)
        self.assertEqual(self.mask(), expected)
        for slot in (-1, 28, 29, 30, 31, 65535):
            self.click(slot_locks.COMP_LOCKS_SLOTS, sub=slot)
        self.assertEqual(self.mask(), expected)
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=27)
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=0)
        self.assertEqual(self.mask(), flags)
        self.assertEqual(self.effects.mock_calls, [])

    def test_both_inventory_grids_share_examine_lock_and_ignore_behavior(self):
        self.backpack[4] = (SHARK, 1)
        grids = (bank_item_ops.COMP_SIDE_ITEMS, deposit_box.COMP_BOX_INVENTORY)
        desc = self.server.entity_defs.objs[SHARK].raw.get("desc") or "It's an item."
        for grid in grids:
            self.click(grid, op=10, sub=4)
        self.assertEqual(self.effects.mock_calls, [call.message(self.player, desc)] * 2)
        self.effects.reset_mock()
        self.backpack[7] = (SHARK, 1)
        self.open_editor()
        self.click(slot_locks.COMP_LOCKS_EXTRAOPTIONS)
        self.click(grids[0], op=10, sub=7)
        self.assertEqual(self.mask(), (1 << 31) | (1 << 7))
        self.backpack[7] = None
        self.click(grids[1], op=10, sub=7)
        self.assertEqual(self.mask(), 1 << 31)
        self.assertEqual(self.effects.mock_calls, [])
        self.click(grids[1], op=10, sub=4)
        self.open_editor(box=True)
        self.click(slot_locks.COMP_LOCKS_IGNORE)
        for grid in grids:
            self.click(grid, op=10, sub=4)
        self.assertEqual(self.mask(), (1 << 31) | (1 << 30) | (1 << 4))
        self.assertEqual(self.effects.mock_calls, [call.message(self.player, desc)] * 2)

    def test_bulk_personal_and_box_skip_locked_slots_but_explicit_deposit_does_not(self):
        self.open_editor()
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=4)
        self.backpack[4], self.backpack[5] = (NOTE, 5), (NOTE, 2)
        self.click((bank.IFACE_BANKMAIN, bank_item_ops.COMP_DEPOSIT_INV))
        self.assertEqual(self.bank[0], (SHARK, 2))
        self.assertEqual(self.backpack[4], (NOTE, 5))
        self.backpack[5] = (NOTE, 3)
        self.click((deposit_box.IFACE_DEPOSITBOX, deposit_box.COMP_BOX_DEPOSIT_INV))
        self.assertEqual(self.bank[0], (SHARK, 5))
        self.assertEqual(self.backpack[4], (NOTE, 5))
        self.click(deposit_box.COMP_BOX_INVENTORY, op=6, sub=4)
        self.assertIsNone(self.backpack[4])
        self.assertEqual(self.bank[0], (SHARK, 10))
        self.assertEqual(self.mask(), 1 << 4)  # locks belong to slots, not items
        self.backpack[4] = (NOTE, 1)
        self.open_editor(box=True)
        self.click(slot_locks.COMP_LOCKS_IGNORE)
        self.click((deposit_box.IFACE_DEPOSITBOX, deposit_box.COMP_BOX_DEPOSIT_INV))
        self.assertEqual(self.bank[0], (SHARK, 11))
        self.assertTrue(self.backpack.is_empty())
        self.assertEqual(self.mask(), (1 << 30) | (1 << 4))

    def test_shared_transaction_lock_rule_only_applies_to_backpack(self):
        self.open_editor()
        self.click(slot_locks.COMP_LOCKS_SLOTS, sub=3)
        self.assertTrue(bank_transactions.slot_locked(self.player, self.backpack, 3))
        self.assertFalse(bank_transactions.slot_locked(self.player, self.bank, 3))
        self.assertFalse(bank_transactions.slot_locked(self.player, self.worn, 3))
        self.assertFalse(bank_transactions.slot_locked(self.player, self.backpack, -1))
        self.assertFalse(bank_transactions.slot_locked(self.player, self.backpack, 31))
        self.click(slot_locks.COMP_LOCKS_IGNORE)
        self.assertFalse(bank_transactions.slot_locked(self.player, self.backpack, 3))
        self.assertEqual(self.mask(), (1 << 30) | (1 << 3))
