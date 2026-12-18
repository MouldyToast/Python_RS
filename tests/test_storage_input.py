from collections import deque
from unittest.mock import Mock

from api.bank import bank_storage
from api.player_output import ui_api
from api.player_output.interfaces import IfEvent

from content.interfaces.bank import bank, bank_controls, bank_item_ops, deposit_box, group_storage
from content.skills.farming import leprechaun as tools
from engine.game.inv import INV_GROUP_STORAGE, INV_PLAYER_TEMP, get_inv
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from tests.bank_fixture import BankPacketTestCase


class StorageInputTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)
        self.backpack[0] = (385, 1)

    def box(self):
        deposit_box.open_deposit_box(self.player, self.server)

    def test_closed_box_cannot_request_deposit(self):
        self.button(deposit_box.COMP_BOX_INVENTORY, 5, 0, 385)
        self.backpack[0] = (1323, 1)
        self.reply(1)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.backpack[0], (1323, 1))

    def test_box_reply_cannot_deposit_replacement_or_change_quantity(self):
        self.box()
        self.button(deposit_box.COMP_BOX_INVENTORY, 5, 0, 385)
        self.assertIsNotNone(self.player.pending_count_input)
        self.backpack[0] = (1323, 1)
        self.reply(1)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)

    def test_invalid_clicks_keep_the_live_bank_prompt(self):
        self.open()
        self.button(bank_item_ops.COMP_SIDE_ITEMS, 7, 0, 385)
        prompt = self.player.pending_count_input
        self.assertIsNotNone(prompt)
        for component, op, slot, item in (
            ((15, 3), 7, 0, -1), ((15, 3), 7, 0, 1323), ((15, 3), 2, 0, 995),
            ((15, 3), 7, 28, 385), ((15, 3), 7, -1, 385), ((15, 3), 11, 0, 385),
            ((15, 4), 9, 0, 1323), ((12, 12), 6, 0, 385), ((192, 24), 5, 0, 385),
            ((725, 0), 6, 0, 385), ((724, 37), 2, -1, -1), ((12, 35), 2, 0, -1),
        ):
            with self.subTest(component=component, op=op, slot=slot, item=item):
                self.button(component, op, slot, item)
                self.assertIs(self.player.pending_count_input, prompt)
                self.assertTrue(self.bank.is_empty())
        self.reply(1)
        self.assertEqual(self.bank[0], (385, 1))
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 1)

    def test_valid_action_supersedes_quantity_and_duplicate_reply_is_inert(self):
        self.backpack[0] = (995, 20)
        self.box()
        self.button((192, 24), 5, 0, 995)
        self.button((192, 24), 2, 0, 995)
        self.reply(9)
        self.assertEqual(self.bank[0], (995, 1))
        self.button((192, 24), 5, 0, 995)
        self.reply(4)
        self.reply(6)
        self.assertEqual(self.bank[0], (995, 5))
        self.assertEqual(self.backpack[0], (995, 15))
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 4)

    def test_replacement_close_reopen_and_logout_cancel_quantity(self):
        for action in ("replace", "close", "reopen", "logout"):
            with self.subTest(action=action):
                self.box()
                self.button((192, 24), 5, 0, 385)
                self.assertIsNotNone(self.player.pending_count_input)
                if action == "replace":
                    self.open()
                elif action == "close":
                    self.packet(client_encoders.close_modal())
                elif action == "reopen":
                    self.box()
                else:
                    PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
                    self.button((192, 24), 5, 0, 385)
                self.assertIsNone(self.player.pending_count_input)
                self.reply(1)
                self.assertTrue(self.bank.is_empty())
                self.assertEqual(self.backpack[0], (385, 1))

    def assert_box_drag_rejected(self, source, target):
        self.backpack[1] = (1323, 1)
        self.packet(client_encoders.if_buttond(192 << 16 | 24, 0, 1, source, target))
        self.assertEqual(self.backpack[:2], [(385, 1), (1323, 1)])

    def test_closed_box_rejects_matching_drag(self):
        self.assert_box_drag_rejected(385, 1323)

    def test_box_rejects_stale_drag_source(self):
        self.box()
        self.assert_box_drag_rejected(995, 1323)

    def test_box_rejects_stale_drag_target(self):
        self.box()
        self.assert_box_drag_rejected(385, 995)

    def test_drag_checks_both_grants_and_preserves_pending_input_on_rejection(self):
        self.backpack[1] = (1323, 1)
        self.box()
        self.button((192, 24), 5, 0, 385)
        prompt = self.player.pending_count_input
        self.assertIsNotNone(prompt)
        for slot in (0, 1):
            with self.subTest(slot=slot):
                ui_api.if_set_events(self.player, (192, 24), slot, slot, IfEvent.Op1)
                self.assert_box_drag_rejected(385, 1323)
                ui_api.if_set_events(self.player, (192, 24), slot, slot, deposit_box.BOX_EVENTS)
        self.assert_box_drag_rejected(385, 995)
        self.assertIs(self.player.pending_count_input, prompt)
        self.reply(1)
        self.assertEqual(self.bank[0], (385, 1))

    def test_tick_checks_panel_at_execution_and_clears_grants_on_close(self):
        self.box()
        self.backpack[1] = (1323, 1)
        drag = client_encoders.if_buttond(192 << 16 | 24, 0, 1, 385, 1323)
        self.player.logged_in = True
        self.player.incoming_packets = deque((opcode, payload) for (opcode, _), payload in
                                             (client_encoders.close_modal(), drag))
        self.inputs.process(self.player)
        self.assertFalse(self.player.incoming_packets)
        self.assertNotIn(192, self.player.ui.events)
        self.assert_box_drag_rejected(385, 1323)
        ui_api.if_open_main(self.player, 192)
        self.assert_box_drag_rejected(385, 1323)
        self.open()
        self.assert_box_drag_rejected(385, 1323)
        self.box()
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
        self.assertNotIn(192, self.player.ui.events)
        self.assert_box_drag_rejected(385, 1323)

    def test_both_bank_grids_require_the_pair_and_the_current_items(self):
        self.backpack[1] = (1323, 1)
        self.bank[:2] = [(15469, 0), (995, 5)]
        self.open()
        for component, items in (((12, 12), self.bank), ((15, 3), self.backpack), ((15, 4), self.backpack)):
            with self.subTest(component=component):
                packed = component[0] << 16 | component[1]
                first, second = items[:2]
                for source, target in ((-1, second[0]), (first[0], 6512), (first[0], -1)):
                    self.packet(client_encoders.if_buttond(packed, 0, 1, source, target))
                    self.assertEqual(items[:2], [first, second])
                self.packet(client_encoders.if_buttond(packed, 0, 1, first[0], second[0]))
                self.assertEqual(items[:2], [second, first])
        ui_api.if_close_sub(self.player, ui_api.SIDEMODAL)
        self.packet(client_encoders.if_buttond(12 << 16 | 12, 0, 1, 995, 15469))
        self.assertEqual(self.bank[:2], [(995, 5), (15469, 0)])

    def test_group_grid_and_side_recheck_both_slots_and_restore_the_mirror(self):
        self.backpack[1] = (1323, 1)
        storage = get_inv(self.player, INV_GROUP_STORAGE)
        staged = get_inv(self.player, INV_PLAYER_TEMP)
        storage[:2] = [(995, 5), (379, 2)]
        self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
        self.open()
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        for packed, items in ((724 << 16 | 10, storage), (725 << 16, self.backpack)):
            with self.subTest(packed=packed):
                first, second = items[:2]
                for source, target in ((6512, second[0]), (first[0], 6512)):
                    staged[0] = None
                    self.packet(client_encoders.if_buttond(packed, 0, 1, source, target))
                    self.assertEqual(items[:2], [first, second])
                    self.assertEqual(list(staged), list(self.backpack))
                self.packet(client_encoders.if_buttond(packed, 0, 1, first[0], second[0]))
                self.assertEqual(items[:2], [second, first])
                self.assertEqual(list(staged), list(self.backpack))
        self.open()
        self.packet(client_encoders.if_buttond(724 << 16 | 10, 0, 1, 379, 995))
        self.packet(client_encoders.if_buttond(725 << 16, 0, 1, 1323, 385))
        self.assertEqual(storage[:2], [(379, 2), (995, 5)])
        self.assertEqual(self.backpack[:2], [(1323, 1), (385, 1)])

    def test_tab_collapse_requires_the_mounted_bank_and_granted_operation(self):
        self.bank[:2] = [(995, 5), (385, 1)]
        bank_storage.set_tab_size(self.player, 1, 1)
        self.button((12, 10), 6, 11)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.open()
        ui_api.if_set_events(self.player, (12, 10), 11, 11, IfEvent.Op1)
        self.button((12, 10), 6, 11)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
        self.open()
        self.button((12, 10), 6, 11)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 0)

    def test_real_backpack_swap_while_waiting_cannot_change_the_deposit(self):
        self.backpack[1] = (1323, 1)
        self.box()
        self.button((192, 24), 5, 0, 385)
        self.packet(client_encoders.if_buttond(192 << 16 | 24, 0, 1, 385, 1323))
        self.assertIsNone(self.player.pending_count_input)
        self.reply(1)
        self.assertEqual(self.backpack[:2], [(1323, 1), (385, 1)])
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)

    def test_bank_side_close_invalidates_both_grids_and_pending_reply(self):
        from api.player_output.ui_api import SIDEMODAL, if_close_sub

        self.bank[0] = (995, 7)
        self.open()
        self.button((12, 12), 6, 0, 995)
        self.assertIsNotNone(self.player.pending_count_input)
        if_close_sub(self.player, SIDEMODAL)
        self.assertIsNone(self.player.pending_count_input)
        self.button((12, 12), 7, 0, 995)
        self.button((15, 3), 2, 0, 385)
        self.reply(1)
        self.assertEqual(self.bank[0], (995, 7))
        self.assertEqual(self.backpack[0], (385, 1))

    def test_group_storage_uses_live_backpack_and_storage_slots(self):
        self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
        self.open()
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        self.assertEqual(self.player.open_modal_ifaces, [724, 725])
        storage = get_inv(self.player, INV_GROUP_STORAGE)
        self.button((725, 0), 6, 0, 385)
        self.assertIsNotNone(self.player.pending_count_input)
        self.backpack[0] = (995, 9)
        self.reply(3)
        self.assertTrue(storage.is_empty())
        self.button((725, 0), 6, 0, 995)
        self.reply(4)
        self.assertEqual(storage[0], (995, 4))
        self.button((724, 10), 6, 0, 995)
        self.assertIsNotNone(self.player.pending_count_input)
        storage[0] = (385, 1)
        self.reply(1)
        self.assertEqual(storage[0], (385, 1))
        self.button((724, 10), 6, 0, 385)
        self.reply(1)
        self.assertTrue(storage.is_empty())
        self.assertEqual(self.backpack[:2], [(995, 5), (385, 1)])

    def exchange(self):
        tools.LeprechaunToolStoragePlugin().startup(self.bus, self.server)
        self.bus.publish("npc_op3", tools.STORAGE_NPCS[0], session=self.player, npc=None, info=None)
        self.assertEqual(self.player.open_modal_ifaces, [125, 126])

    def test_static_tool_buttons_use_the_component_and_require_the_pair(self):
        self.backpack[0] = (5341, 1)
        self.exchange()
        self.button((126, 1), 3)
        prompt = self.player.pending_count_input
        self.assertIsNotNone(prompt)
        for component, op, slot in (((126, 1), 3, 0), ((126, 1), 9, -1), ((126, 2), 3, -1)):
            self.button(component, op, slot)
            self.assertIs(self.player.pending_count_input, prompt)
        self.reply(1)
        self.assertEqual(tools.stored_get(self.player, "rake"), 1)
        self.button((125, 8), 3)
        self.reply(1)
        self.assertEqual(self.backpack[0], (5341, 1))
        self.button((126, 1), 3)
        self.box()
        self.reply(1)
        self.button((125, 20), 1)
        self.assertEqual(tools.stored_get(self.player, "rake"), 0)

    def test_secateurs_cannot_change_kind_during_remove_or_store(self):
        self.exchange()
        tools.stored_set(self.player, "secateurs", 1)
        self.button((125, 11), 3)
        self.assertIsNotNone(self.player.pending_count_input)
        tools.secateurs_set_fairy(self.player, True)
        self.reply(1)
        self.assertEqual(tools.stored_get(self.player, "secateurs"), 1)
        self.backpack[0] = (tools.OBJ_FAIRY_SECATEURS, 1)
        self.button((126, 4), 3)
        self.assertIsNotNone(self.player.pending_count_input)
        tools.secateurs_set_fairy(self.player, False)
        self.reply(1)
        self.assertEqual(self.backpack[0], (tools.OBJ_FAIRY_SECATEURS, 1))
        self.assertEqual(tools.stored_get(self.player, "secateurs"), 1)
