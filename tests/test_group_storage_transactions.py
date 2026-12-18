"""Regression coverage through the group-storage interface's original entry points."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.bank import bank_transactions
from api.player.player import Player
from api.player_output.interfaces import InterfaceState
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.script import script_dsl
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank, bank_controls, bank_storage_popup
from content.interfaces.bank import group_storage as banking
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_GROUP_STORAGE, INV_PLAYER_TEMP, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore
from tests.bank_fixture import clicked_item
from tests.fixtures import item_definitions, loaded_dumps

SHARK, NOTE, COINS = 385, 386, 995
FULL = 0x7fffffff


class GroupStorageTests(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace(entity_defs=item_definitions())
        self.server.combat_system = SimpleNamespace(equip_ctx=object())
        self.dumps_loader = loaded_dumps()
        store = VarbitStore()
        store.defs[bank_transactions.VARBIT_WITHDRAW_NOTES] = (115, 0, 0)
        store.defs[bank_transactions.VARBIT_LEAVE_PLACEHOLDERS] = (1053, 29, 29)
        store.defs[bank_controls.VARBIT_INSERT_MODE] = (304, 0, 0)
        store.defs[bank_controls.VARBIT_REQUESTED_QUANTITY] = (304, 1, 31)
        store.defs[bank_controls.VARBIT_QUANTITY_TYPE] = (1666, 2, 4)
        store.defs[banking.VARBIT_IRONMAN] = (499, 3, 5)
        store.defs[banking.VARBIT_GROUP_HASEDITED] = (1293, 31, 31)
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
        return [call.send(self.player, self.storage, force_full=False),
                call.send(self.player, self.staged, force_full=False)]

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
        banking._group_item_op(self.player, self.server, 2, 5, withdraw=False)
        self.assertIsNone(self.backpack[5])
        self.assertEqual(self.backpack[0], (SHARK, 1))
        self.assertEqual(self.storage[0], (SHARK, 1))
        self.effects.reset_mock()
        banking._group_item_op(self.player, self.server, 3, 2, withdraw=False)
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
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        self.player.varps.set_varbit(bank_transactions.VARBIT_LEAVE_PLACEHOLDERS, 1)
        banking._group_item_op(self.player, self.server, banking.GROUP_OP_ALL, 3, withdraw=True)
        self.assertIsNone(self.storage[3])
        self.assertEqual(self.storage[6], (SHARK, 6))
        self.assertEqual(self.backpack[0], (NOTE, 4))
        self.assert_refreshed()

    def test_partial_withdrawal_warns_after_note_fallback_then_refresh(self):
        self.storage[7] = (6570, 3)  # fire cape has no note
        self.backpack[:27] = [(379, 1)] * 27
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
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
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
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
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 2)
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

    def drag(self, bus, component, source, target, source_obj, target_obj):
        packed = component[0] << 16 | component[1]
        self.assertTrue(bus.publish("if_drag", EventBus.compose_key(packed, packed), session=self.player,
                                    sel_sub=source, tgt_sub=target, sel_obj=source_obj, tgt_obj=target_obj))

    def test_move_and_compress_keep_slots_metadata_and_dirty_tracking(self):
        bus = self.start_bus()
        self.player.open_modal_ifaces = [724, 725]
        charged = item_stack(1323, 1, {"charges": 5})
        self.storage[:5] = [(SHARK, 1), None, charged, (COINS, 3), (379, 2)]
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        self.drag(bus, banking.COMP_GROUP_ITEMS, 0, 3, SHARK, COINS)
        self.assertEqual(list(self.storage)[:5], [None, charged, (COINS, 3), (SHARK, 1), (379, 2)])
        self.assertIs(self.storage[1], charged)
        self.effects.reset_mock()
        # In insert mode an empty target is still a swap.
        self.drag(bus, banking.COMP_GROUP_ITEMS, 4, 0, 379, 6512)
        self.assertEqual(list(self.storage)[:5], [(379, 2), charged, (COINS, 3), (SHARK, 1), None])
        self.assert_refreshed()
        self.effects.reset_mock()
        # The side panel always swaps, even in insert mode.
        self.backpack[0], self.backpack[3] = (SHARK, 1), (COINS, 3)
        self.drag(bus, banking.COMP_GROUP_SIDE_ITEMS, 0, 3, SHARK, COINS)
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

    def start_bus(self):
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        script_dsl.init_resolver(self.dumps_loader, None)
        self.player.ui = InterfaceState()
        self.player.ui.set_events(*bank_item_ops.COMP_BANK_ITEMS, 0, self.bank.size - 1, bank_item_ops._MASK_BANK_ITEMS)
        self.player.ui.set_events(*banking.COMP_GROUP_ITEMS, 0, self.storage.size - 1, banking._MASK_GROUP_ITEMS)
        self.player.ui.set_events(*banking.COMP_GROUP_SIDE_ITEMS, 0, self.backpack.size - 1, banking._MASK_GROUP_SIDE_ITEMS)
        bus = EventBus()
        bank.BankOpenScript().startup(bus, self.server)
        return bus

    def click(self, bus, iface, child, **kwargs):
        self.player.open_modal_ifaces = [12, 15] if iface == 12 else [724, 725]
        packed = (iface << 16) | child
        if bus.contains("if_buttonx", packed):
            source = {12: self.bank, 724: self.storage, 725: self.backpack}[iface]
            self.assertTrue(bus.publish_claimable("if_buttonx", packed, session=self.player,
                            obj=clicked_item(source, kwargs["sub"]), **kwargs))
            return
        self.assertTrue(bus.publish("if_button", (iface << 16) | child,
                                    session=self.player, **kwargs))

    def test_registered_open_initializes_scratch_varps_before_opening(self):
        bus = self.start_bus()
        self.storage[5] = (SHARK, 4)
        self.backpack[2] = (COINS, 1)
        self.player.varps.set_varbit(banking.VARBIT_GROUP_HASEDITED, 1)

        def flush(session):
            self.assertEqual(session.varps.get_varp(banking.VARP_GROUP_COUNT), 1)
            self.assertEqual(session.varps.get_varp(banking.VARP_GROUP_ACCESS), 2)
            self.assertEqual(session.varps.get_varp(banking.VARP_GROUP_SLOTS), 200)
            self.assertEqual(session.varps.get_varp(banking.VARP_GROUP_SHOW_BACK), 1)
            self.assertEqual(session.varps.get_varbit(banking.VARBIT_GROUP_HASEDITED), 0)

        self.effects.flush.side_effect = flush
        with patch.multiple(banking, close_modals=self.effects.close,
                            _flush_varps=self.effects.flush,
                            if_open_main_side_pair=self.effects.open,
                            if_set_events=self.effects.grant):
            # Non-group accounts, and non-Op1, do not open storage.
            self.click(bus, banking.IFACE_BANKMAIN, banking.COMP_GIM_STORAGE, op=1)
            self.player.varps.set_varbit(banking.VARBIT_IRONMAN, 4)
            self.click(bus, banking.IFACE_BANKMAIN, banking.COMP_GIM_STORAGE, op=2)
            self.assertEqual(self.effects.mock_calls, [])
            self.click(bus, banking.IFACE_BANKMAIN, banking.COMP_GIM_STORAGE, op=1)
        self.assertEqual(self.effects.mock_calls, [
            call.close(self.player),
            call.flush(self.player),
            call.open(self.player, banking.IFACE_SHARED_BANK, banking.IFACE_SHARED_BANK_SIDE,
                      colour=-1, transparency=-2),
            call.grant(self.player, banking.COMP_GROUP_ITEMS, 0, 199, banking._MASK_GROUP_ITEMS),
            call.grant(self.player, banking.COMP_GROUP_SIDE_ITEMS, 0, 27, banking._MASK_GROUP_SIDE_ITEMS),
            *self.refresh_calls(),
        ])
        self.assertEqual(list(self.staged), list(self.backpack))

    def test_registered_transfer_save_and_close(self):
        bus = self.start_bus()
        self.backpack[2] = (NOTE, 4)
        self.click(bus, banking.IFACE_SHARED_BANK_SIDE, banking.COMP_GROUP_SIDE_ITEMS[1], op=3, sub=2)
        self.assertEqual(self.storage[0], (SHARK, 4))
        self.assertTrue(self.backpack.is_empty())
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_ITEMS[1], op=8, sub=0)
        self.assertEqual(self.storage[0], (SHARK, 1))
        self.assertEqual(sum(s[1] for s in self.backpack if s and s[0] == SHARK), 3)
        self.assertEqual(self.effects.mock_calls, self.refresh_calls() * 2)
        self.effects.reset_mock()
        self.player.varps.set_varbit(banking.VARBIT_GROUP_HASEDITED, 1)
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_SAVE, op=2)
        self.assertEqual(self.effects.mock_calls, [])
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_SAVE, op=1)
        self.assertEqual(self.player.varps.get_varbit(banking.VARBIT_GROUP_HASEDITED), 0)
        self.assert_refreshed()
        self.effects.reset_mock()
        with patch.object(banking, "run_client_script", self.effects.script):
            self.assertTrue(bus.publish("if_close", banking.IFACE_SHARED_BANK, session=self.player))
        self.assertEqual(self.effects.mock_calls, [
            call.script(self.player, bank_controls.CS2_MESLAYER_CLOSE, bank_controls.MESLAYER_MODE_OBJSEARCH),
        ])

    def test_registered_back_to_bank_closes_then_opens_then_flushes(self):
        with (patch.multiple(banking, close_modals=self.effects.close,
                             _flush_varps=self.effects.flush),
              patch.object(bank, "open_bank", self.effects.open_bank)):
            bus = self.start_bus()
            self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_MAIN_BANK, op=2)
            self.assertEqual(self.effects.mock_calls, [])
            self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_MAIN_BANK, op=1)
        self.assertEqual(self.effects.mock_calls, [
            call.close(self.player), call.open_bank(self.player, self.server), call.flush(self.player),
        ])

    def test_registered_settings_count_dialogs_and_drag(self):
        bus = self.start_bus()
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_NOTE, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_SWAP_INSERT, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 1)
        self.click(bus, banking.IFACE_SHARED_BANK, 33, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_QUANTITY_TYPE), 1)
        with (patch.object(banking, "count_dialog", self.effects.dialog),
              patch.object(bank_controls, "count_dialog", self.effects.dialog)):
            self.click(bus, banking.IFACE_SHARED_BANK, 37, op=2)
            session, title, callback = self.effects.dialog.call_args.args
            self.assertIs(session, self.player)
            self.assertEqual(title, "Enter amount:")
            callback(12)
            self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 12)
            self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_QUANTITY_TYPE), 3)
            self.backpack[0] = (NOTE, 5)
            self.click(bus, banking.IFACE_SHARED_BANK_SIDE, banking.COMP_GROUP_SIDE_ITEMS[1], op=6, sub=0)
            callback = self.effects.dialog.call_args.args[2]
            callback(4)
        self.assertEqual(self.storage[0], (SHARK, 4))
        self.assertEqual(self.backpack[0], (NOTE, 1))
        self.effects.reset_mock()
        self.drag(bus, banking.COMP_GROUP_SIDE_ITEMS, 0, 3, NOTE, 6512)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(self.backpack[3], (NOTE, 1))
        self.assert_refreshed()

    def test_registered_popup_shortcut_passes_server_to_group_opener(self):
        bus = self.start_bus()
        self.player.varps.set_varbit(banking.VARBIT_IRONMAN, 4)
        with (patch.object(banking, "close_modals", self.effects.close),
              patch.object(banking, "open_group_storage", self.effects.open)):
            self.click(bus, bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POPUP_OUT,
                       op=bank_storage_popup.OP_POPUP_GIM)
        self.assertEqual(self.effects.mock_calls, [
            call.close(self.player), call.open(self.player, self.server),
        ])


    def test_personal_and_group_bank_handlers_share_setting_state(self):
        bus = self.start_bus()
        self.click(bus, bank.IFACE_BANKMAIN, bank_controls.COMP_NOTE, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_NOTE, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 0)
        self.click(bus, bank.IFACE_BANKMAIN, bank_controls.COMP_SWAP_INSERT, op=1)
        self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_SWAP_INSERT, op=1)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 0)
        self.click(bus, bank.IFACE_BANKMAIN, 35, op=1)
        self.click(bus, banking.IFACE_SHARED_BANK, 35, op=1)
        self.backpack[:12] = [(SHARK, 1)] * 12
        self.click(bus, banking.IFACE_SHARED_BANK_SIDE, banking.COMP_GROUP_SIDE_ITEMS[1], op=1, sub=0)
        self.assertEqual(self.storage[0], (SHARK, 10))
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_QUANTITY_TYPE), 2)

    def test_registered_group_and_personal_examine_use_same_helper(self):
        bus = self.start_bus()
        self.storage[0] = (SHARK, 1)
        self.bank[0] = (SHARK, 1)
        with patch.object(bank_controls, "mes", self.effects.message):
            self.click(bus, banking.IFACE_SHARED_BANK, banking.COMP_GROUP_ITEMS[1],
                       op=banking.GROUP_OP_EXAMINE, sub=0)
            self.click(bus, bank.IFACE_BANKMAIN, bank_item_ops.COMP_BANK_ITEMS[1],
                       op=bank_item_ops.OP_EXAMINE_BANK, sub=0)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, self.server.entity_defs.objs[SHARK].raw.get("desc") or "It's an item."),
        ] * 2)
