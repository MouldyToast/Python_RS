"""Regression coverage through the group-storage interface's original entry points."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from content.interfaces.bank import bank as banking
from engine.game.inv import INV_BANK, INV_GROUP_STORAGE, INV_PLAYER_TEMP, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore

SHARK, NOTE, COINS = 385, 386, 995
FULL = 0x7fffffff


class GroupStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        objs = _parse_config_dump(dump)
        cls.server = SimpleNamespace(entity_defs=SimpleNamespace(
            objs=objs, objs_by_sym={obj.sym_name: obj for obj in objs.values() if obj.sym_name},
        ))

    def setUp(self):
        store = VarbitStore()
        store.defs[banking.VARBIT_WITHDRAW_NOTES] = (115, 0, 0)
        store.defs[banking.VARBIT_LEAVE_PLACEHOLDERS] = (1053, 29, 29)
        store.defs[banking.VARBIT_INSERT_MODE] = (304, 0, 0)
        self.player = Player(username="GroupBanker", varps=PlayerVarps(store))
        self.storage = get_inv(self.player, INV_GROUP_STORAGE)
        self.backpack = _get_inv(self.player)
        self.staged = get_inv(self.player, INV_PLAYER_TEMP)
        self.bank = get_inv(self.player, INV_BANK)
        self.effects = Mock()
        self.enterContext(patch.multiple(banking, inv_send=self.effects.send, mes=self.effects.message))
        self.enterContext(patch("engine.game.inv._STACKABLE", {COINS, NOTE}))

    def deposit(self, slot, count):
        banking._group_deposit(self.player, self.server, slot, count)

    def withdraw(self, slot, count):
        banking._group_withdraw(self.player, self.server, slot, count)

    def refresh_calls(self):
        return [call.send(self.player, self.storage), call.send(self.player, self.staged)]

    def assert_refreshed(self, *messages):
        self.assertEqual(self.effects.mock_calls,
                         [call.message(self.player, msg) for msg in messages] + self.refresh_calls())
        self.assertEqual(list(self.staged), list(self.backpack))
        self.assertEqual(self.player.varps.get_varp(banking.VARP_GROUP_COUNT), self.storage.occupied_space())
        self.assertTrue(self.bank.is_empty())

    def test_deposit_merges_unnoted_into_existing_stack_and_replays_mirror(self):
        self.storage[8] = (SHARK, 3)
        self.backpack[4] = (NOTE, 9)
        self.staged[1] = (COINS, 2)
        self.staged.modified.clear()
        self.deposit(4, 5)
        self.assertEqual(self.storage[8], (SHARK, 8))
        self.assertIsNone(self.storage[0])
        self.assertEqual(self.backpack[4], (NOTE, 4))
        self.assert_refreshed()
        self.assertEqual(self.staged.modified, {1, 4})

    def test_clicked_slot_drains_first_and_count_spans_slots(self):
        for slot in (0, 2, 5):
            self.backpack[slot] = (SHARK, 1)
        banking._on_group_side_op(self.player, self.server, 2, 5)
        self.assertIsNone(self.backpack[5])
        self.assertEqual(self.backpack[0], (SHARK, 1))
        self.assertEqual(self.storage[0], (SHARK, 1))
        self.effects.reset_mock()
        banking._on_group_side_op(self.player, self.server, 3, 2)
        self.assertEqual(self.storage[0], (SHARK, 3))
        self.assertTrue(self.backpack.is_empty())
        self.assert_refreshed()

    def test_metadata_separation_and_partial_failure_still_refreshes(self):
        self.storage[:198] = [(COINS, 1)] * 198
        first = item_stack(1323, 1, {"charges": 3})
        clicked = item_stack(1323, 1, {"charges": 9})
        later = item_stack(1323, 1, {"charges": 15})
        self.backpack[0], self.backpack[5], self.backpack[7] = first, clicked, later
        self.deposit(5, 3)
        self.assertIs(self.storage[198], clicked)
        self.assertIs(self.storage[199], first)
        self.assertIs(self.backpack[7], later)
        self.assert_refreshed("You don't have enough space in your group storage.")
        self.effects.reset_mock()
        self.deposit(7, 1)
        self.assert_refreshed("You don't have enough space in your group storage.")

    def test_regular_full_and_overflow_failures_do_not_refresh(self):
        self.storage[:] = [(COINS, 1)] * self.storage.size
        self.storage[0] = (COINS, FULL)
        self.backpack[0], self.backpack[1] = (NOTE, 2), (COINS, 1)
        self.deposit(0, 1)
        self.deposit(1, 1)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, "You don't have enough space in your group storage."),
            call.message(self.player, "You already have a full stack of that item in your group storage."),
        ])
        self.assertEqual(list(self.backpack)[:2], [(NOTE, 2), (COINS, 1)])
        self.assertEqual(self.storage[0], (COINS, FULL))

    def test_invalid_zero_and_stale_slots_have_distinct_feedback(self):
        self.backpack[0] = (SHARK, 1)
        self.storage[0] = (COINS, 1)
        self.deposit(-1, 1)
        self.withdraw(self.storage.size, 1)
        self.deposit(0, 0)
        self.withdraw(0, 0)
        self.assertEqual(self.effects.mock_calls, [])
        self.deposit(1, 1)
        self.assert_refreshed()
        self.effects.reset_mock()
        self.withdraw(1, 1)
        self.assert_refreshed()

    def test_note_withdrawal_never_leaves_placeholder_or_compacts(self):
        self.storage[3], self.storage[6] = (SHARK, 4), (SHARK, 6)
        self.player.varps.set_varbit(banking.VARBIT_WITHDRAW_NOTES, 1)
        self.player.varps.set_varbit(banking.VARBIT_LEAVE_PLACEHOLDERS, 1)
        banking._on_group_grid_op(self.player, self.server, banking.GROUP_OP_ALL, 3)
        self.assertIsNone(self.storage[3])
        self.assertEqual(self.storage[6], (SHARK, 6))
        self.assertEqual(self.backpack[0], (NOTE, 4))
        self.assert_refreshed()

    def test_partial_withdrawal_warns_after_note_fallback_then_refresh(self):
        self.storage[7] = (6570, 3)  # fire cape has no note
        self.backpack[:27] = [(379, 1)] * 27
        self.player.varps.set_varbit(banking.VARBIT_WITHDRAW_NOTES, 1)
        self.withdraw(7, FULL)
        self.assertEqual(self.storage[7], (6570, 2))
        self.assertEqual(self.backpack[27], (6570, 1))
        self.assert_refreshed("This item cannot be withdrawn as a note.",
                              "You don't have enough inventory space to withdraw that many.")
        self.effects.reset_mock()
        self.withdraw(7, FULL)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, "You don't have enough inventory space."),
        ])
        self.assertEqual(self.storage[7], (6570, 2))

    def test_metadata_withdrawal_preserves_charges_and_note_fallback(self):
        charged = item_stack(1323, 1, {"charges": 17})
        self.storage[7] = charged
        self.player.varps.set_varbit(banking.VARBIT_WITHDRAW_NOTES, 1)
        self.withdraw(7, 1)
        self.assertIsNone(self.storage[7])
        self.assertEqual(item_meta(self.backpack[0]), {"charges": 17})
        self.assert_refreshed("This item cannot be withdrawn as a note.")

    def test_withdraw_stack_overflow_refuses_whole_request(self):
        self.storage[9] = (COINS, 2)
        self.backpack[0] = (COINS, FULL - 1)
        self.withdraw(9, 2)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, "You don't have enough inventory space."),
        ])
        self.assertEqual(self.backpack[0], (COINS, FULL - 1))
        self.assertEqual(self.storage[9], (COINS, 2))

    def test_deposit_inventory_continues_after_failure_and_sends_each_success(self):
        self.storage[:] = [(COINS, 1)] * self.storage.size
        self.storage[1] = (SHARK, 4)
        self.backpack[0], self.backpack[2], self.backpack[4] = (379, 1), (SHARK, 1), (COINS, 5)
        self.player.varps.set_varp(banking.VARP_BANK_LOCKED_SLOTS, 1 << 2)
        banking._on_group_deposit_inv(self.player, self.server)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, "You don't have enough space in your group storage."),
            *self.refresh_calls(), *self.refresh_calls(),
        ])
        self.assertEqual(self.storage[1], (SHARK, 5))
        self.assertEqual(self.storage[0], (COINS, 6))
        self.assertEqual(self.backpack[0], (379, 1))
        self.assertIsNone(self.backpack[2])
        self.assertIsNone(self.backpack[4])
        self.assertEqual(list(self.staged), list(self.backpack))

    def test_move_and_compress_keep_slots_metadata_and_dirty_tracking(self):
        charged = item_stack(1323, 1, {"charges": 5})
        self.storage[:5] = [(SHARK, 1), None, charged, (COINS, 3), (379, 2)]
        self.player.varps.set_varbit(banking.VARBIT_INSERT_MODE, 1)
        banking._on_group_drag_grid(self.player, self.server, 0, 3, 0)
        self.assertEqual(list(self.storage)[:5], [None, charged, (COINS, 3), (SHARK, 1), (379, 2)])
        self.assertIs(self.storage[1], charged)
        self.effects.reset_mock()
        # In insert mode an empty target is still a swap.
        banking._on_group_drag_grid(self.player, self.server, 4, 0, 0)
        self.assertEqual(list(self.storage)[:5], [(379, 2), charged, (COINS, 3), (SHARK, 1), None])
        self.assert_refreshed()
        self.effects.reset_mock()
        # The side panel always swaps, even in insert mode.
        self.backpack[0], self.backpack[3] = (SHARK, 1), (COINS, 3)
        banking._on_group_drag_side(self.player, self.server, 0, 3, 0)
        self.assertEqual((self.backpack[0], self.backpack[3]), ((COINS, 3), (SHARK, 1)))
        self.assert_refreshed()
        self.effects.reset_mock()
        self.storage[5], self.storage[2] = self.storage[2], None
        self.storage.modified.clear()
        banking._on_group_compress(self.player, self.server, 1)
        self.assertEqual(list(self.storage)[:6], [(379, 2), charged, (SHARK, 1), (COINS, 3), None, None])
        self.assertEqual(self.storage.modified, {2, 3, 5})
        self.assert_refreshed()
        self.effects.reset_mock()
        banking._on_group_compress(self.player, self.server, 1)
        self.assertEqual(self.effects.mock_calls, [])
