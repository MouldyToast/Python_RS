"""Revision-243 deposit-box handlers through the normal event-bus entry points."""

from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.bank import bank_storage, bank_transactions
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import IfEvent
from api.script import script_dsl
from content.interfaces.bank import bank, bank_item_ops, bank_side_ops, bank_controls, bank_reorder, bank_worn, deposit_box, slot_locks
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.item import item_stack
from engine.game.varbits import PlayerVarps, VarbitStore

SHARK, NOTE, COINS, SWORD = 385, 386, 995, 1323


class DepositBoxInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        objs = _parse_config_dump(root / "config/dump.obj")
        cls.server = SimpleNamespace(
            entity_defs=SimpleNamespace(objs=objs, objs_by_sym={
                obj.sym_name: obj for obj in objs.values() if obj.sym_name}),
            combat_system=SimpleNamespace(equip_ctx=object()),
        )
        cls.dumps_loader = DumpsLoader(root).load()

    def setUp(self):
        store = VarbitStore()
        parents = (867, 1052, 1053, 1793, 3750)
        for tab, bit in bank_storage.VARBIT_TAB_SIZE.items():
            start = 13 if tab % 2 == 0 else 0
            store.defs[bit] = (parents[(tab - 1) // 2], start, start + 12)
        store.defs[bank_storage.VARBIT_CURRENT_TAB] = (115, 4, 7)
        store.defs[deposit_box.VARBIT_BOX_MODE] = (867, 28, 31)
        store.defs[bank_controls.VARBIT_REQUESTED_QUANTITY] = (304, 1, 31)
        store.defs[bank_controls.VARBIT_INSERT_MODE] = (304, 0, 0)
        store.defs[bank_transactions.VARBIT_LOCKS_IGNORE] = (bank_transactions.VARP_BANK_LOCKED_SLOTS, 30, 30)
        store.defs[slot_locks.VARBIT_LOCKS_SHOWOP] = (bank_transactions.VARP_BANK_LOCKED_SLOTS, 31, 31)
        store.defs[deposit_box.COMP_BOX_SETTING_TOGGLES[deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE]] = (3750, 24, 24)
        self.player = Player(username="Depositor", varps=PlayerVarps(store))
        self.bank = get_inv(self.player, INV_BANK)
        self.backpack = _get_inv(self.player)
        self.worn = get_inv(self.player, INV_WORN)
        self.equip_ctx = self.server.combat_system.equip_ctx
        self.effects = Mock()
        self.enterContext(patch.multiple(
            bank_item_ops, inv_send=self.effects.send, mes=self.effects.message,
        ))
        self.enterContext(patch.multiple(
            bank_side_ops, refresh_side_ops=self.effects.refresh, inv_send=self.effects.send,
        ))
        self.enterContext(patch.multiple(
            bank_worn, inv_send=self.effects.send, mes=self.effects.message,
            send_bonuses=self.effects.bonuses,
        ))
        self.enterContext(patch.object(bank_reorder, "inv_send", self.effects.send))
        self.enterContext(patch.multiple(
            deposit_box, inv_send=self.effects.send, if_open_main_modal=self.effects.open,
            if_set_events=self.effects.grant, count_dialog=self.effects.dialog,
        ))
        self.enterContext(patch.multiple(
            slot_locks, if_open_overlay=self.effects.overlay, run_client_script=self.effects.script,
            if_set_events=self.effects.grant, if_close_sub=self.effects.close,
        ))
        self.enterContext(patch.object(bank_controls, "mes", self.effects.message))
        self.enterContext(patch("api.inv_plugin.combat_equipment_ops.after_equipment_change", self.effects.equipment))
        self.enterContext(patch("api.inv_plugin.combat_equipment_ops.handle_worn_click", self.effects.worn_click))
        self.enterContext(patch("api.inv_plugin.combat_equipment_ops.equip_from_inv", self.effects.equip))
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        script_dsl.init_resolver(self.dumps_loader, None)
        self.bus = EventBus()
        bank.BankOpenScript().startup(script_context(self.bus), self.server)

    def click(self, child, **kwargs):
        self.assertTrue(self.bus.publish("if_button", (deposit_box.IFACE_DEPOSITBOX << 16) | child,
                                         session=self.player, **kwargs))

    def grid(self, op, slot):
        self.click(deposit_box.COMP_BOX_INVENTORY[1], op=op, sub=slot)

    def transfer_calls(self):
        return [call.send(self.player, self.backpack), call.send(self.player, self.bank),
                call.refresh(self.player, self.server)]

    def test_loc_category_gate_and_open_packet_order(self):
        # Revision-243 dump.loc: 10529 bank_deposit_box, category_276.
        key = hash("deposit")
        self.assertTrue(self.bus.publish("loc_op1_text", key, session=self.player, info=None))
        self.assertTrue(self.bus.publish("loc_op1_text", key, session=self.player,
                                         info={"defn": SimpleNamespace(category="category_684")}))
        self.assertEqual(self.effects.mock_calls, [])
        self.assertTrue(self.bus.publish("loc_op1_text", key, session=self.player,
                                         info={"defn": SimpleNamespace(category="category_276")}))
        mask = bank_controls._ops(1, 2, 3, 4, 5, 6, 9, 10) | IfEvent.Depth1 | IfEvent.DragTarget
        self.assertEqual(self.effects.mock_calls, [
            call.open(self.player, deposit_box.IFACE_DEPOSITBOX),
            call.grant(self.player, deposit_box.COMP_BOX_INVENTORY, 0, 27, mask),
            call.refresh(self.player, self.server),
            call.send(self.player, self.backpack), call.send(self.player, self.worn),
        ])
        for op in range(1, 6):
            self.assertTrue(self.bus.contains(f"loc_op{op}_text", key))

    def test_box_mode_and_fixed_quantities_use_selected_tab(self):
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, 2)
        self.backpack[4] = (NOTE, 31)
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 4)
        child_for_mode = {mode: child for child, mode in deposit_box.COMP_BOX_QUANTITY.items()}
        self.click(child_for_mode[4], op=2)
        self.assertEqual(self.player.varps.get_varbit(deposit_box.VARBIT_BOX_MODE), 0)
        self.click(child_for_mode[4], op=1)
        self.assertEqual(self.player.varps.get_varbit(deposit_box.VARBIT_BOX_MODE), 4)
        self.assertEqual(self.effects.mock_calls, [])
        for op, total in ((1, 10), (3, 15), (2, 16), (4, 26), (6, 31)):
            self.grid(op, 4)
            self.assertEqual(self.bank[0], (SHARK, total))
            self.assertEqual(bank_storage.tab_size(self.player, 2), 1)
        self.assertTrue(self.backpack.is_empty())
        self.assertEqual(self.effects.mock_calls, self.transfer_calls() * 5)

    def test_custom_quantity_callback_preserves_separate_varp_and_re_reads_slot(self):
        self.player.varps.set_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY, 19)
        self.click(next(child for child, mode in deposit_box.COMP_BOX_QUANTITY.items() if mode == 3), op=1)
        self.assertEqual(self.effects.mock_calls, [])
        self.grid(deposit_box.BOX_OP_X, 4)
        session, title, reply = self.effects.dialog.call_args.args
        self.assertIs(session, self.player)
        self.assertEqual(title, "Enter amount:")
        self.backpack[4] = (NOTE, 12)
        reply(7)
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 7)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 19)
        self.assertEqual(self.backpack[4], (NOTE, 5))
        self.assertEqual(self.bank[0], (SHARK, 7))
        self.assertEqual(self.effects.mock_calls[1:], self.transfer_calls())
        self.effects.reset_mock()
        self.grid(1, 4)
        self.assertEqual(self.bank[0], (SHARK, 12))
        self.assertTrue(self.backpack.is_empty())
        self.assertEqual(self.effects.mock_calls, self.transfer_calls())
        self.effects.reset_mock()
        self.grid(deposit_box.BOX_OP_X, 4)
        self.effects.dialog.call_args.args[2](-1)
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)
        self.assertEqual(len(self.effects.mock_calls), 1)

    def test_bulk_deposit_honors_locked_slots_and_stops_on_capacity(self):
        self.player.bank_capacity = 1
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1)
        self.backpack[0], self.backpack[1], self.backpack[2], self.backpack[3] = (
            (379, 1), (NOTE, 3), (COINS, 5), (NOTE, 4))
        self.click(deposit_box.COMP_BOX_DEPOSIT_INV)
        self.assertEqual(self.bank[0], (SHARK, 3))
        self.assertEqual(list(self.backpack)[:4], [(379, 1), None, (COINS, 5), (NOTE, 4)])
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, "You don't have enough space in your bank account."),
            *self.transfer_calls(),
        ])

    def test_worn_single_quiver_and_bulk_keep_equipment_update_order(self):
        sword = item_stack(SWORD, 1, {"charges": 7})
        self.worn[3] = sword
        self.worn[13] = (COINS, 3)
        self.worn[1] = (379, 1)
        self.click(next(child for child, pos in deposit_box.COMP_BOX_WORN_SLOTS.items() if pos == 3), op=2)
        self.assertIs(self.bank[0], sword)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.effects.mock_calls, [
            call.send(self.player, self.bank), call.send(self.player, self.worn),
            call.equipment(self.equip_ctx, self.player), call.bonuses(self.player, self.equip_ctx),
            call.refresh(self.player, self.server),
        ])
        self.effects.reset_mock()
        self.click(deposit_box.COMP_BOX_QUIVER_AMMO, op=2)
        self.assertEqual(self.bank[1], (COINS, 3))
        self.assertIsNone(self.worn[13])
        self.assertEqual(self.effects.mock_calls, [
            call.send(self.player, self.bank), call.send(self.player, self.worn),
            call.equipment(self.equip_ctx, self.player), call.bonuses(self.player, self.equip_ctx),
            call.refresh(self.player, self.server),
        ])
        self.effects.reset_mock()
        self.click(next(child for child, pos in deposit_box.COMP_BOX_WORN_SLOTS.items() if pos == 1), op=10)
        self.assertEqual(self.effects.mock_calls, [call.worn_click(self.equip_ctx, self.player, 1, 10)])
        self.effects.reset_mock()
        self.click(deposit_box.COMP_BOX_DEPOSIT_WORN)
        self.assertTrue(self.worn.is_empty())
        self.assertEqual(self.effects.mock_calls, [
            call.send(self.player, self.bank), call.equipment(self.equip_ctx, self.player),
        ])

    def test_side_extra_op_and_stale_slot_refresh(self):
        self.backpack[4] = (SWORD, 1)
        self.grid(deposit_box.BOX_OP_EXTRA, 4)
        self.assertEqual(self.effects.mock_calls, [
            call.equip(self.equip_ctx, self.player, 4), call.refresh(self.player, self.server),
        ])
        self.effects.reset_mock()
        self.grid(deposit_box.BOX_OP_EXTRA, 5)
        self.assertEqual(self.effects.mock_calls, [call.send(self.player, self.backpack)])

    def test_lock_examine_toggle_and_popup(self):
        self.backpack[4] = (SHARK, 1)
        self.grid(deposit_box.BOX_OP_EXAMINE, 4)
        self.assertEqual(self.effects.mock_calls, [
            call.message(self.player, self.server.entity_defs.objs[SHARK].raw.get("desc") or "It's an item."),
        ])
        self.effects.reset_mock()
        self.player.varps.set_varbit(slot_locks.VARBIT_LOCKS_SHOWOP, 1)
        self.grid(deposit_box.BOX_OP_EXAMINE, 4)
        self.assertEqual(self.player.varps.get_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS) & 0xffffffff, (1 << 31) | (1 << 4))
        self.grid(deposit_box.BOX_OP_EXAMINE, 31)
        self.assertEqual(self.player.varps.get_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS) & 0xffffffff, (1 << 31) | (1 << 4))
        self.assertEqual(self.effects.mock_calls, [])
        self.click(deposit_box.COMP_BOX_LOCK_MENU, op=1)
        self.assertEqual(self.effects.mock_calls, [
            call.overlay(self.player, slot_locks.IFACE_BANK_SIDE_LOCKS, deposit_box.COMP_BOX_POPUP),
            call.script(self.player, slot_locks.CS2_BANK_SIDE_LOCKS_INIT,
                        (deposit_box.COMP_BOX_POPUP[0] << 16) | deposit_box.COMP_BOX_POPUP[1]),
            call.grant(self.player, slot_locks.COMP_LOCKS_SLOTS, 0, 27, bank_controls._ops(1)),
        ])
        self.player.pending_count_input(0)
        self.assertEqual(self.effects.mock_calls[-1], call.close(self.player, deposit_box.COMP_BOX_POPUP, "bank_side_locks"))

    def test_grid_drag_swaps_and_refreshes_shared_masks(self):
        comp = (deposit_box.COMP_BOX_INVENTORY[0] << 16) | deposit_box.COMP_BOX_INVENTORY[1]
        key = EventBus.compose_key(comp, comp)
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        self.backpack[1], self.backpack[4] = (SHARK, 1), (NOTE, 7)
        self.assertTrue(self.bus.publish("if_drag", key, session=self.player, sel_sub=1, tgt_sub=4))
        self.assertEqual((self.backpack[1], self.backpack[4]), ((NOTE, 7), (SHARK, 1)))
        self.assertEqual(self.effects.mock_calls, [call.send(self.player, self.backpack),
                                                   call.refresh(self.player, self.server)])
        self.effects.reset_mock()
        self.assertTrue(self.bus.publish("if_drag", key, session=self.player, sel_sub=2, tgt_sub=4))
        self.assertEqual(self.effects.mock_calls, [call.send(self.player, self.backpack)])

    def test_settings_toggle_and_unimplemented_empty_containers(self):
        bit = deposit_box.COMP_BOX_SETTING_TOGGLES[deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE]
        self.click(deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE, op=2)
        self.assertEqual(self.player.varps.get_varbit(bit), 0)
        self.click(deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE, op=1)
        self.assertEqual(self.player.varps.get_varbit(bit), 1)
        with self.assertLogs("rsprox.content.bank", level="INFO") as log:
            self.click(32)
        self.assertIn("'Empty containers' not implemented", log.output[0])
        self.assertEqual(self.effects.mock_calls, [])
