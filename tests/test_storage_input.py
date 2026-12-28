from collections import deque
from unittest.mock import Mock, patch

from api.bank import bank_storage
from api.player_output import ui_api
from api.player_output.interfaces import IfEvent

from content.interfaces.bank import bank, bank_controls, bank_item_ops, deposit_box, group_storage
from content.skills.farming import leprechaun as tools
from engine.game.inv import INV_BANK, INV_GROUP_STORAGE, INV_INVENTORY, INV_PLAYER_TEMP, get_inv
from engine.game.item import item_meta, item_stack
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, interface_output, script_codecs
from net.protocol import encode_if_open_sub, encode_if_set_events
from net.protocol_defs_r243 import ClientProt
from net.state_codecs import encode_inv_full, encode_inv_partial
from tests.bank_fixture import BankPacketTestCase


BANK_REMOVALS = (((20594, 1), ((12, 12), 8, 0, 20594)),
                 ((15469, 0), ((12, 140), 1)))


class StorageInputTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)
        self.backpack[0] = (385, 1)

    def box(self):
        deposit_box.open_deposit_box(self.player, self.server)

    def test_lock_controls_require_the_editor(self):
        for host in (None, self.open, self.box):
            if host:
                host()
            for child, sub in ((8, 0), (10, -1), (11, -1)):
                with self.subTest(host=host, child=child):
                    self.button((906, child), 1, sub)
                    self.assertEqual(self.player.varps.get_varp(4611), 0)

    def test_closed_hosts_cannot_open_editors_or_change_settings(self):
        for component in ((12, 141), (192, 34), (12, 130), (12, 40),
                          (192, deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE)):
            with self.subTest(component=component):
                self.button(component, 1)
                self.assertIsNone(self.player.pending_input)
                self.assertEqual(self.output, [])

    def test_lock_editor_packets_and_grants_on_both_hosts(self):
        for host, opener, popup in ((self.open, (12, 141), bank.COMP_POPUP),
                                    (self.box, (192, 34), deposit_box.COMP_BOX_POPUP)):
            with self.subTest(opener=opener):
                host()
                self.output.clear()
                self.button(opener, 2)
                self.button(opener, 1, 0)
                self.assertEqual(self.output, [])
                self.button(opener, 1)
                self.assertEqual(self.output, [
                    encode_if_open_sub(906, *popup, 1),
                    script_codecs.run_client_script(7784, popup[0] << 16 | popup[1]),
                    encode_if_set_events(906, 8, 0, 27, IfEvent.Op1),
                ])
                prompt = self.player.pending_input
                self.assertIsNotNone(prompt)
                for child, op, sub in ((8, 2, 0), (8, 1, -1), (8, 1, 28), (10, 1, 0), (11, 2, -1)):
                    self.button((906, child), op, sub)
                ui_api.if_set_events(self.player, (906, 8), 0, 0, 0)
                self.button((906, 8), 1, 0)
                self.assertEqual(self.player.varps.get_varp(4611), 0)
                self.button((906, 8), 1, 27)
                self.button((906, 10), 1)
                self.button((906, 8), 1, 27)
                self.button((906, 11), 1)
                self.assertEqual(self.player.varps.get_varp(4611), (1 << 27) | (1 << 30))
                self.button((906, 10), 1)
                self.button((906, 8), 1, 27)
                self.assertIs(self.player.pending_input, prompt)
                self.output.clear()
                self.reply(0)
                self.reply(0)
                self.button((906, 8), 1, 27)
                self.assertEqual(self.output, [interface_output.close_sub(*popup)])
                self.assertNotIn(906, self.player.ui.events)
                self.assertFalse(self.player.ui.contains_overlay(906))

    def test_bank_removal_requires_one_reply_and_unchanged_source(self):
        for entry, action in BANK_REMOVALS:
            for answer in (0, -1, -2, 2, 2147483647, "changed", "replace", 1):
                with self.subTest(entry=entry, answer=answer):
                    self.bank[0], self.bank[1] = entry, None
                    self.open()
                    self.button(*action)
                    self.assertTrue(self.player.ui.contains_overlay(289))
                    self.output.clear()
                    if answer == "changed":
                        self.bank[1] = entry
                    elif answer == "replace":
                        ui_api.if_open_main(self.player, 100)
                    self.reply(answer if isinstance(answer, int) else 1)
                    self.reply(1)
                    self.assertIsNone(self.player.pending_input)
                    self.assertFalse(self.player.ui.contains_overlay(289))
                    self.assertEqual(self.output.count(interface_output.close_sub(12, 109)), 1)
                    self.assertEqual(self.bank[0], None if answer == 1 else entry)
                    self.assertEqual(self.bank[1], entry if answer == "changed" else None)

    def test_bank_removal_checks_identity_and_metadata_only_on_matching_slots(self):
        for entry, action in BANK_REMOVALS:
            for change in ("metadata", "replacement", "unrelated"):
                with self.subTest(entry=entry, change=change):
                    marker = item_stack(*entry, {"state": {"value": 3}})
                    other = item_stack(4151, 1, {"state": {"value": 3}})
                    self.bank[:3] = [entry, marker, other]
                    self.open()
                    self.button(*action)
                    self.assertTrue(self.player.ui.contains_overlay(289))
                    if change == "replacement":
                        marker = self.bank[1] = item_stack(*entry, {"state": {"value": 3}})
                    else:
                        item_meta(other if change == "unrelated" else marker)["state"]["value"] = 1
                    self.reply(1)
                    self.assertIsNone(self.player.pending_input)
                    if change != "unrelated":
                        self.assertIs(self.bank[0], entry)
                        self.assertIs(self.bank[1], marker)
                        self.assertIs(self.bank[2], other)
                    else:
                        self.assertEqual(self.bank.occupied_space(), 1)
                        self.assertIs(self.bank[0 if entry[0] == 20594 else 2], other)

    def test_only_an_accepted_bank_action_dismisses_the_confirmation(self):
        self.bank[0] = (15469, 0)
        self.open()
        self.button((12, 140), 1)
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        self.output.clear()
        self.button((12, 40), 2)
        self.assertIs(self.player.pending_input, prompt)
        self.button((12, 40), 1)
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertEqual(self.bank[0], (15469, 0))
        self.assertEqual(self.output.count(interface_output.close_sub(12, 109)), 1)

    def test_truncated_confirmation_cannot_authorise_removal_in_the_input_tick(self):
        self.bank[0] = (15469, 0)
        self.open()
        self.player.logged_in = True
        self.inputs.logout_process = PlayerLogoutProcess({}, Mock(), bus=self.bus)
        self.button((12, 140), 1)
        self.assertTrue(self.player.ui.contains_overlay(289))
        self.output.clear()
        opcode = ClientProt.RESUME_P_COUNTDIALOG[0]
        self.player.incoming_packets = deque([(opcode, b"\x01"), (opcode, (1).to_bytes(4))])
        with self.assertLogs("rsprox.input", "ERROR"):
            self.inputs.process(self.player)
        self.assertFalse(self.player.logged_in)
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(self.bank[0], (15469, 0))
        self.assertFalse(self.output)

    def test_old_editor_reply_cannot_close_replacement_or_release_placeholders(self):
        self.bank[0] = (15469, 0)
        self.open()
        self.button((12, 141), 1)
        old = self.player.pending_input
        self.button((12, 140), 1)
        confirm = self.player.pending_input
        self.assertTrue(self.player.ui.contains_overlay(289))
        self.assertNotIn(906, self.player.ui.events)
        self.output.clear()
        old(1)
        self.button((906, 10), 1)
        self.assertIs(self.player.pending_input, confirm)
        self.assertEqual(self.output, [])
        self.button((12, 141), 1)
        current = self.player.pending_input
        confirm(1)
        old(0)
        self.assertIs(self.player.pending_input, current)
        self.assertEqual(self.bank[0], (15469, 0))
        self.assertTrue(self.player.ui.contains_overlay(906))
        self.reply(0)

    def test_editor_cleanup_on_close_side_loss_reopen_replacement_and_logout(self):
        for action in ("side", "close", "reopen", "replace", "logout"):
            with self.subTest(action=action):
                self.open()
                self.button((12, 141), 1)
                old = self.player.pending_input
                if action == "side":
                    ui_api.if_close_sub(self.player, ui_api.SIDEMODAL)
                elif action == "close":
                    self.packet(client_encoders.close_modal())
                elif action == "reopen":
                    self.open()
                elif action == "replace":
                    self.box()
                else:
                    PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
                self.assertIsNone(self.player.pending_input)
                self.assertFalse(self.player.ui.contains_overlay(906))
                self.assertNotIn(906, self.player.ui.events)
                self.output.clear()
                old(0)
                self.button((906, 8), 1, 0)
                self.assertEqual(self.output, [])
                self.assertEqual(self.player.varps.get_varp(4611), 0)

    def test_tutorial_bank_without_grid_grants_cannot_move_items(self):
        self.bank[0] = (995, 5)
        self.open()
        self.button((12, 4), 1)
        self.assertTrue(self.player.ui.contains_overlay(664))
        self.button((15, 3), 2, 0, 385)
        self.button((12, 12), 2, 0, 995)
        self.assertEqual(self.backpack[:2], [(385, 1), None])
        self.assertEqual(self.bank[:2], [(995, 5), None])

    def test_destroy_confirmation_requires_bank_grant_and_displayed_item(self):
        self.bank[0] = (995, 5)
        self.button((12, 55), 1, 1, 995)
        self.assertEqual(self.bank[0], (995, 5))
        self.open()
        self.button((12, 55), 1, 1, 385)
        self.button((12, 55), 1, 1, -1)
        self.assertEqual(self.bank[0], (995, 5))
        ui_api.if_set_events(self.player, (12, 55), 1, 1, 0)
        self.button((12, 55), 1, 1, 995)
        self.assertEqual(self.bank[0], (995, 5))
        self.open()
        self.button((12, 55), 1, 1, 995)
        self.assertIsNone(self.bank[0])

    def test_closed_box_cannot_request_deposit(self):
        self.button(deposit_box.COMP_BOX_INVENTORY, 5, 0, 385)
        self.backpack[0] = (1323, 1)
        self.reply(1)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.backpack[0], (1323, 1))

    def open_grid(self, component):
        self.player, self.output = self.new_player("GridTester")
        if component == (192, 24):
            self.box()
        else:
            self.open()
            if component[0] in (724, 725):
                self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
                self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        storage = INV_GROUP_STORAGE if component[0] in (724, 725) else INV_BANK
        backpack = get_inv(self.player, INV_INVENTORY)
        container = get_inv(self.player, storage)
        return (container, backpack) if component[0] in (12, 724) else (backpack, container)

    def test_group_compress_keeps_both_copies_through_reopen_and_withdrawal(self):
        storage, backpack = self.open_grid((724, 10))
        first = item_stack(4151, 1, {"serial": 1})
        second = item_stack(4151, 1, {"serial": 2})
        storage[:3] = [None, first, second]
        storage.clear_modified()
        staged = get_inv(self.player, INV_PLAYER_TEMP)
        self.output.clear()
        self.button((724, 14), 1)
        self.assertEqual([item_meta(item) for item in storage[:3]], [{"serial": 1}, {"serial": 2}, None])
        self.assertEqual(self.output[:2], [
            encode_inv_partial(INV_GROUP_STORAGE, storage, [0, 1, 2])[:2],
            encode_inv_full(INV_PLAYER_TEMP, staged)[:2],
        ])
        self.output.clear()
        self.button((724, 14), 1)
        self.assertFalse(self.output)
        self.packet(client_encoders.close_modal())
        self.open()
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        self.assertIs(storage[0], first)
        self.assertIs(storage[1], second)
        for slot in (0, 1):
            self.button((724, 10), 6, slot, 4151)
            self.assertIsNotNone(self.player.pending_input)
            self.reply(1)
            self.assertEqual(item_meta(backpack[slot]), {"serial": slot + 1})
            self.assertEqual(item_meta(staged[slot]), item_meta(backpack[slot]))
        self.assertTrue(storage.is_empty())

    def test_group_swap_updates_mirror_and_cancels_pending_deposit(self):
        backpack, storage = self.open_grid((725, 0))
        first = item_stack(4151, 1, {"charges": 2})
        second = item_stack(4151, 1, {"charges": 7})
        backpack[:2] = [first, second]
        self.open()
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        staged = get_inv(self.player, INV_PLAYER_TEMP)
        self.assertIs(staged[0], first)
        self.button((725, 0), 6, 0, 4151)
        self.assertIsNotNone(self.player.pending_input)
        self.output.clear()
        self.packet(client_encoders.if_buttond(725 << 16, 0, 1, 4151, 4151))
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertTrue(storage.is_empty())
        for inv in (backpack, staged):
            self.assertIs(inv[0], second)
            self.assertIs(inv[1], first)
        self.assertEqual(self.output[:2], [
            encode_inv_full(INV_GROUP_STORAGE, storage)[:2],
            encode_inv_partial(INV_PLAYER_TEMP, staged, [0, 1])[:2],
        ])

    def test_group_compress_cancels_withdrawal_before_old_slot_can_be_reused(self):
        storage, backpack = self.open_grid((724, 10))
        storage[:3] = [None, item_stack(4151, 1, {"serial": 1}), item_stack(4151, 1, {"serial": 2})]
        self.button((724, 10), 6, 1, 4151)
        self.assertIsNotNone(self.player.pending_input)
        self.button((724, 14), 1)
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertTrue(backpack.is_empty())
        self.assertEqual(item_meta(storage[1]), {"serial": 2})

    def test_quantity_replies_require_the_selected_copy_and_metadata(self):
        for component, op in (((15, 3), 7), ((12, 12), 6), ((192, 24), 5), ((725, 0), 6), ((724, 10), 6)):
            for change in ("metadata", "replace", "move", "inventory", "delay"):
                with self.subTest(component=component, change=change):
                    source, target = self.open_grid(component)
                    source[0] = item = item_stack(4151, 1, {"state": {"charges": 3}})
                    self.button(component, op, 0, 4151)
                    self.assertIsNotNone(self.player.pending_input)
                    if change == "metadata":
                        item_meta(item)["state"]["charges"] = 1
                    elif change == "replace":
                        source[0] = None
                        source[0] = item_stack(4151, 1, {"state": {"charges": 3}})
                    elif change == "move":
                        source[1], source[0] = item, None
                    elif change == "inventory":
                        self.player.invs[source.inv_id] = source.copy()
                    else:
                        self.player._delay_ticks = 1
                    selected = source[0]
                    self.reply(1)
                    self.player._delay_ticks = 0
                    self.reply(2)
                    self.assertIsNone(self.player.pending_input)
                    self.assertIs(source[0], selected)
                    self.assertIs(self.player.invs[source.inv_id][0], selected)
                    self.assertTrue(target.is_empty())
                    self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 0)
                    self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)

    def test_bank_tick_rejects_a_new_stack_with_metadata_before_remembering_x(self):
        self.backpack[0] = (995, 10)
        self.player.varps.set_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY, 8)
        self.open()
        self.player.logged_in = True
        prot, payload = client_encoders.if_buttonx(15 << 16 | 3, 7, 0, 995)
        self.player.incoming_packets = deque([(prot[0], payload)])
        self.inputs.process(self.player)
        self.assertIsNotNone(self.player.pending_input)
        self.backpack[0] = replacement = item_stack(995, 6, {"preset": True})
        self.player.incoming_packets.append((ClientProt.RESUME_P_COUNTDIALOG[0], (4).to_bytes(4)))
        self.inputs.process(self.player)
        self.assertIsNone(self.player.pending_input)
        self.assertIs(self.backpack[0], replacement)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 8)

    def test_bank_x_uses_live_plain_stack_quantities_once(self):
        self.enterContext(patch("engine.game.inv._stackable_ids", return_value={995}))
        for component, op in (((15, 3), 7), ((12, 12), 6)):
            for before, after in ((1, 12), (12, 1)):
                with self.subTest(component=component, after=after):
                    source, target = self.open_grid(component)
                    source[0] = (995, before)
                    self.button(component, op, 0, 995)
                    self.assertIsNotNone(self.player.pending_input)
                    source[0] = (995, after)
                    self.reply(5)
                    self.reply(3)
                    self.assertEqual(target[0], (995, min(after, 5)))
                    self.assertEqual(source[0], (995, 7) if after == 12 else None)
                    self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 5)

    def test_box_reply_cannot_deposit_replacement_or_change_quantity(self):
        self.box()
        self.button(deposit_box.COMP_BOX_INVENTORY, 5, 0, 385)
        self.assertIsNotNone(self.player.pending_input)
        self.backpack[0] = (1323, 1)
        self.reply(1)
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)

    def test_invalid_clicks_keep_the_live_bank_prompt(self):
        self.open()
        self.button(bank_item_ops.COMP_SIDE_ITEMS, 7, 0, 385)
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        for component, op, slot, item in (
            ((15, 3), 7, 0, -1), ((15, 3), 7, 0, 1323), ((15, 3), 2, 0, 995),
            ((15, 3), 7, 28, 385), ((15, 3), 7, -1, 385), ((15, 3), 11, 0, 385),
            ((15, 4), 9, 0, 1323), ((12, 12), 6, 0, 385), ((192, 24), 5, 0, 385),
            ((725, 0), 6, 0, 385), ((724, 37), 2, -1, -1), ((12, 35), 2, 0, -1),
        ):
            with self.subTest(component=component, op=op, slot=slot, item=item):
                self.button(component, op, slot, item)
                self.assertIs(self.player.pending_input, prompt)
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
                self.assertIsNotNone(self.player.pending_input)
                if action == "replace":
                    self.open()
                elif action == "close":
                    self.packet(client_encoders.close_modal())
                elif action == "reopen":
                    self.box()
                else:
                    PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(self.player)
                    self.button((192, 24), 5, 0, 385)
                self.assertIsNone(self.player.pending_input)
                self.reply(1)
                self.assertTrue(self.bank.is_empty())
                self.assertEqual(self.backpack[0], (385, 1))

    def assert_box_drag_rejected(self, source, target):
        self.backpack[1] = (1323, 1)
        self.packet(client_encoders.if_buttond(192 << 16 | 24, 0, 1, source, target))
        self.assertEqual(self.backpack[:2], [(385, 1), (1323, 1)])

    def test_redrawn_drag_widgets_move_the_server_stack(self):
        for group, child in ((12, 12), (15, 3), (15, 4), (192, 24)):
            with self.subTest(group=group, child=child):
                items = self.bank if group == 12 else self.backpack
                items[:3] = [(385, 1), (995, 500), None]
                if group == 192:
                    self.box()
                else:
                    self.open()
                uid = group << 16 | child
                self.packet(client_encoders.if_buttond(uid, 0, 1, 995, 385))
                self.assertEqual(items[:2], [(995, 500), (385, 1)])
                self.packet(client_encoders.if_buttond(uid, 1, 2, 6512, 385))
                self.assertEqual(items[:3], [(995, 500), None, (385, 1)])

    def test_redrawn_insert_checks_the_neighbour_in_both_directions(self):
        self.bank[:4] = [(385, 1), (379, 1), (1323, 1), (995, 500)]
        original = self.bank[:4]
        self.open()
        uid = 12 << 16 | 12
        self.packet(client_encoders.if_buttond(uid, 0, 3, 379, 385))
        self.assertEqual(self.bank[:4], original)
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        for stale in ((1323, 385), (379, 995)):
            self.packet(client_encoders.if_buttond(uid, 0, 3, *stale))
            self.assertEqual(self.bank[:4], original)
        self.packet(client_encoders.if_buttond(uid, 0, 3, 379, 385))
        self.assertEqual(self.bank[:4], original[1:] + original[:1])
        self.packet(client_encoders.if_buttond(uid, 3, 0, 995, 385))
        self.assertEqual(self.bank[:4], original)

    def test_group_storage_redraw_shifts_the_grid_but_swaps_the_backpack(self):
        storage = get_inv(self.player, INV_GROUP_STORAGE)
        staged = get_inv(self.player, INV_PLAYER_TEMP)
        original = [(385, 1), (379, 1), (1323, 1)]
        storage[:3] = self.backpack[:3] = original
        self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
        self.open()
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        self.packet(client_encoders.if_buttond(724 << 16 | 10, 0, 2, 379, 385))
        self.packet(client_encoders.if_buttond(725 << 16, 0, 2, 1323, 385))
        self.assertEqual(storage[:3], original[1:] + original[:1])
        self.assertEqual(self.backpack[:3], original[::-1])
        self.assertEqual(staged[:3], self.backpack[:3])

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
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        for slot in (0, 1):
            with self.subTest(slot=slot):
                ui_api.if_set_events(self.player, (192, 24), slot, slot, IfEvent.Op1)
                self.assert_box_drag_rejected(385, 1323)
                ui_api.if_set_events(self.player, (192, 24), slot, slot, deposit_box.BOX_EVENTS)
        self.assert_box_drag_rejected(385, 995)
        self.assertIs(self.player.pending_input, prompt)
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
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertEqual(self.backpack[:2], [(1323, 1), (385, 1)])
        self.assertTrue(self.bank.is_empty())
        self.assertEqual(self.player.varps.get_varp(deposit_box.VARP_BOX_REQUESTED), 0)

    def test_bank_side_close_invalidates_both_grids_and_pending_reply(self):
        from api.player_output.ui_api import SIDEMODAL, if_close_sub

        self.bank[0] = (995, 7)
        self.open()
        self.button((12, 12), 6, 0, 995)
        self.assertIsNotNone(self.player.pending_input)
        if_close_sub(self.player, SIDEMODAL)
        self.assertIsNone(self.player.pending_input)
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
        self.assertIsNotNone(self.player.pending_input)
        self.backpack[0] = (995, 9)
        self.reply(3)
        self.assertTrue(storage.is_empty())
        self.button((725, 0), 6, 0, 995)
        self.reply(4)
        self.assertEqual(storage[0], (995, 4))
        self.button((724, 10), 6, 0, 995)
        self.assertIsNotNone(self.player.pending_input)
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
        prompt = self.player.pending_input
        self.assertIsNotNone(prompt)
        for component, op, slot in (((126, 1), 3, 0), ((126, 1), 9, -1), ((126, 2), 3, -1)):
            self.button(component, op, slot)
            self.assertIs(self.player.pending_input, prompt)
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
        self.assertIsNotNone(self.player.pending_input)
        tools.secateurs_set_fairy(self.player, True)
        self.reply(1)
        self.assertEqual(tools.stored_get(self.player, "secateurs"), 1)
        self.backpack[0] = (tools.OBJ_FAIRY_SECATEURS, 1)
        self.button((126, 4), 3)
        self.assertIsNotNone(self.player.pending_input)
        tools.secateurs_set_fairy(self.player, False)
        self.reply(1)
        self.assertEqual(self.backpack[0], (tools.OBJ_FAIRY_SECATEURS, 1))
        self.assertEqual(tools.stored_get(self.player, "secateurs"), 1)
