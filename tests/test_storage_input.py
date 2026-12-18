from unittest.mock import Mock

from content.interfaces.bank import bank, bank_controls, bank_item_ops, deposit_box, group_storage
from content.skills.farming import leprechaun as tools
from engine.game.inv import INV_GROUP_STORAGE, get_inv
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

    def test_real_backpack_swap_while_waiting_cannot_change_the_deposit(self):
        self.backpack[1] = (1323, 1)
        self.box()
        self.button((192, 24), 5, 0, 385)
        self.packet(client_encoders.if_buttond(192 << 16 | 24, 0, 1, 385, 1323))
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
