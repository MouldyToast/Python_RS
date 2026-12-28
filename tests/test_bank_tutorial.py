"""Bank tutorial (664): exercise the registered input paths and real rev-243 output."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from api.player_output.dialogs import handle_resume_pausebutton
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import MAINMODAL, SIDEMODAL, if_close, if_close_sub, if_open_main_modal
from content.interfaces.bank import bank_item_ops, group_storage
from content.interfaces.bank import bank, bank_controls, bank_tutorial as tutorial
from engine.events.event_bus import EventBus
from engine.game.inv import (
    INV_BANK, INV_GROUP_STORAGE, INV_INVENTORY, INV_PLAYER_TEMP, INV_WORN, _get_inv, get_inv, inv_send,
)
from engine.process.player_logout_process import PlayerLogoutProcess
from net.messages import MoveGameClick
from net.protocol_defs_r243 import ClientProt
from net.state_codecs import encode_inv_full, encode_inv_stop
from net import interface_output, script_codecs
from net.protocol import encode_game_click, encode_if_open_sub, encode_if_set_events, encode_varp
from tests.bank_fixture import BankPacketTestCase, BankTestCase

# data/osrs-dumps: 2691 packs selected_hint 0..7, step 8..13, max_step 14..19.
HINT_VARP = 2691
HOST = (12, 108)
SIDE_HOST = (15, 58)
NEXT = (664, 31)
PREVIOUS = (664, 32)
PAUSE = (664, 9)
PAGE_COUNT = 13
SELECTED_HINT = 3
STOP = encode_inv_stop(INV_BANK)[:2]
SEARCH_CLOSE = script_codecs.run_client_script(101, 11)


class BankDisplayTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)
        self.prepare_display()

    def prepare_display(self):
        self.player.logged_in = True
        self.player.player_info_state = SimpleNamespace()
        self.bank[0] = (995, 19)
        self.backpack[0] = (385, 1)
        inv_send(self.player, self.backpack)
        self.open()
        self.output.clear()

    def test_bank_display_exits_cancel_input_and_reopen_full(self):
        for action in ("replace", "side", "main", "walk", "close", "reopen"):
            with self.subTest(action=action):
                self.player, self.output = self.new_player("BankTester")
                self.bank = get_inv(self.player, INV_BANK)
                self.backpack = _get_inv(self.player)
                self.prepare_display()
                self.button((12, 12), 6, 0, 995)
                self.assertIsNotNone(self.player.pending_input)
                self.output.clear()
                if action == "replace":
                    if_open_main_modal(self.player, 212)
                elif action == "walk":
                    self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
                elif action == "close":
                    self.packet((ClientProt.CLOSE_MODAL, b""))
                elif action == "reopen":
                    self.open()
                else:
                    if_close_sub(self.player, MAINMODAL if action == "main" else SIDEMODAL)
                self.assertIsNone(self.player.pending_input)
                self.reply(10)
                self.assertEqual(self.bank[0], (995, 19))
                if action != "reopen":
                    self.assertFalse(bank.is_bank_open(self.player))
                    self.assertEqual(self.player.inv_transmitted, {INV_WORN, INV_INVENTORY})
                    self.assertNotIn(12, self.player.ui.events)
                    self.assertNotIn(15, self.player.ui.events)
                    self.button((12, 130), 1)
                    self.button((12, 55), 1, 1, 995)
                    self.assertEqual(self.player.varps.get_varbit(5102), 0)
                    self.assertEqual(self.bank[0], (995, 19))
                    self.open()
                self.assertEqual(self.output.count(STOP), 1)
                self.assertEqual(self.output.count(SEARCH_CLOSE), 1)
                self.assertLess(self.output.index(STOP), self.output.index(SEARCH_CLOSE))
                full = encode_inv_full(INV_BANK, self.bank)[:2]
                self.assertEqual(self.output.count(full), 1)
                self.assertLess(self.output.index(encode_if_open_sub(15, 161, 74, 0)), self.output.index(full))

    def test_tutorial_blocks_static_actions_and_releases_highlight_on_side_close(self):
        self.button((12, 4), 1)
        self.button((12, 130), 1)
        self.button((12, bank_item_ops.COMP_DEPOSIT_INV), 1)
        self.assertEqual(self.backpack[0], (385, 1))
        self.assertEqual(self.player.varps.get_varbit(5102), 0)
        self.output.clear()
        if_close_sub(self.player, SIDEMODAL)
        self.assertNotIn(INV_BANK, self.player.inv_transmitted)
        self.assertNotIn(664, self.player.ui.events)
        self.assertFalse(self.player.ui.contains_overlay(664))
        self.assertIn(script_codecs.run_client_script(3407, (15 << 16) | 58), self.output)
        self.output.clear()
        handle_resume_pausebutton(self.bus, self.player, (*PAUSE, -1), {})
        self.assertFalse(self.output)

    def test_logout_cancels_bank_input_without_sending(self):
        self.button((12, 12), 6, 0, 995)
        self.assertIsNotNone(self.player.pending_input)
        self.output.clear()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.assertIsNone(self.player.pending_input)
        self.assertNotIn(INV_BANK, self.player.inv_transmitted)
        self.assertEqual(self.output, [])

    def test_tutorial_logout_drops_transmission_without_sending(self):
        self.button((12, 4), 1)
        self.assertIn(INV_BANK, self.player.inv_transmitted)
        self.output.clear()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.assertNotIn(INV_BANK, self.player.inv_transmitted)
        self.assertFalse(self.player.ui.contains_overlay(664))
        self.assertEqual(self.output, [])

    def test_group_round_trip_releases_each_display_and_search(self):
        self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
        self.button((12, group_storage.COMP_GIM_STORAGE), 1)
        self.assertEqual(self.player.open_modal_ifaces, [724, 725])
        self.assertEqual(self.player.inv_transmitted, {INV_WORN, INV_INVENTORY, INV_GROUP_STORAGE, INV_PLAYER_TEMP})
        self.assertEqual(self.output.count(STOP), 1)
        self.button((724, group_storage.COMP_GROUP_MAIN_BANK), 1)
        self.assertEqual(self.player.open_modal_ifaces, [12, 15])
        self.assertEqual(self.player.inv_transmitted, {INV_WORN, INV_INVENTORY, INV_BANK})
        for inv in (INV_GROUP_STORAGE, INV_PLAYER_TEMP):
            self.assertEqual(self.output.count(encode_inv_stop(inv)[:2]), 1)
        self.assertEqual(self.output.count(SEARCH_CLOSE), 2)


class BankTutorialTests(BankTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)
        self.prepare_tutorial(self.player, self.output)

    def prepare_tutorial(self, player, output):
        player.varps.set_varp(HINT_VARP, SELECTED_HINT)
        player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        get_inv(player, INV_BANK)[0] = (995, 19)
        _get_inv(player)[0] = (385, 1)
        _get_inv(player)[1] = (385, 1)
        bank.open_bank(player, self.server)
        _flush_varps(player)
        output.clear()

    def start(self, player=None):
        self.click((12, 4), player=player)

    def resume(self):
        # The CLOSE and Finish CS2s both use RESUME_PAUSEBUTTON 664:9.
        handle_resume_pausebutton(self.bus, self.player, (*PAUSE, -1), {})

    def page_packets(self, index, *, dirty=True):
        text, x, y, h, w, pos_h, pos_v, hide = tutorial._TUTORIAL_PAGES[index]
        packets = []
        if dirty:
            packets.append(encode_varp(
                HINT_VARP, SELECTED_HINT | (index << 8) | (PAGE_COUNT << 14), "")[:2])
        packed_host = (HOST[0] << 16) | HOST[1]
        packets += [
            script_codecs.run_client_script(3409, packed_host, x, y, h, w,
                                            pos_h, pos_v, 100, hide),
            script_codecs.run_client_script(3413, text, -1,
                                            int(index == PAGE_COUNT - 1), 1, packed_host),
        ]
        return packets

    def test_open_sequence_grants_only_tutorial_events_and_flushes_before_text(self):
        self.click((12, 4), op=2, sub=9)
        self.assertEqual(self.output, [])
        self.start()
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 0)
        self.assertEqual(self.player.open_modal_ifaces, [12, 15])
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_MAX_STEP), PAGE_COUNT)
        self.assertEqual(self.output, [
            STOP, SEARCH_CLOSE,
            interface_output.close_sub(161, 16),
            interface_output.close_sub(161, 74),
            script_codecs.run_client_script(917, -1, -2),
            encode_if_open_sub(12, 161, 16, 0),
            encode_if_open_sub(15, 161, 74, 0),
            encode_inv_full(INV_BANK, self.bank)[:2],
            script_codecs.run_client_script(3406, (15 << 16) | 58),
            encode_if_open_sub(664, *HOST, 1),
            encode_if_set_events(*NEXT, 9, 9, IfEvent.Op1),
            encode_if_set_events(*PREVIOUS, 9, 9, IfEvent.Op1),
            script_codecs.run_client_script(3408, (12 << 16) | 108),
            *self.page_packets(0),
            encode_if_set_events(*PAUSE, -1, -1, IfEvent.PauseButton),
        ])
        self.assertEqual(len(tutorial._TUTORIAL_PAGES), PAGE_COUNT)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 1)
        self.assertFalse(self.player.varps.dirty)
        self.output.clear()
        self.start()  # duplicate button while the tutorial is already active
        self.assertEqual(self.output, [])

    def test_overlay_requires_granted_page_and_pause_buttons(self):
        self.start()
        self.output.clear()
        self.click(NEXT, op=2, sub=9)
        self.click(NEXT, sub=8)
        handle_resume_pausebutton(self.bus, self.player, (*PAUSE, 0), {})
        handle_resume_pausebutton(self.bus, self.player, (*NEXT, -1), {})
        self.assertEqual(self.output, [])
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 0)
        self.open()
        self.output.clear()
        self.click(NEXT, sub=9)
        self.resume()
        self.assertEqual(self.output, [])
        self.start()
        self.assertTrue(self.player.ui.contains_overlay(664))

    def test_all_pages_backwards_and_both_bounds_redraw_current_page(self):
        self.start()
        self.output.clear()
        self.click(PREVIOUS, sub=9)
        self.assertEqual(self.output, self.page_packets(0, dirty=False))
        for index in range(1, PAGE_COUNT):
            self.output.clear()
            self.click(NEXT, sub=9)
            self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), index)
            self.assertEqual(self.output, self.page_packets(index))
        self.output.clear()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, self.page_packets(PAGE_COUNT - 1, dirty=False))
        for index in range(PAGE_COUNT - 2, -1, -1):
            self.output.clear()
            self.click(PREVIOUS, sub=9)
            self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), index)
            self.assertEqual(self.output, self.page_packets(index))

    def assert_exit(self, page):
        self.assertFalse(self.player.ui.contains_overlay(664))
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), page)
        self.assertEqual(self.output[:7], [
            STOP,
            script_codecs.run_client_script(3412, (12 << 16) | 108),
            script_codecs.run_client_script(3407, (15 << 16) | 58),
            interface_output.close_sub(*HOST),
            SEARCH_CLOSE,
            interface_output.close_sub(161, 16),
            interface_output.close_sub(161, 74),
        ])
        self.assertIn(encode_if_open_sub(12, 161, 16, 0), self.output[7:])
        self.assertIn(encode_if_open_sub(15, 161, 74, 0), self.output[7:])
        self.assertIn(encode_if_set_events(*bank_item_ops.COMP_BANK_ITEMS, 0,
                      get_inv(self.player, INV_BANK).size - 1, bank_item_ops._MASK_BANK_ITEMS), self.output[7:])
        self.assertIn(encode_if_set_events(*bank_item_ops.COMP_SIDE_ITEMS, 0,
                      _get_inv(self.player).size - 1, bank_item_ops._MASK_SIDE_ITEMS), self.output[7:])
        self.assertEqual(get_inv(self.player, INV_BANK)[0], (995, 19))
        self.assertEqual(_get_inv(self.player)[0], (385, 1))
        self.assertEqual(_get_inv(self.player)[1], (385, 1))
        self.assertFalse(self.player.varps.dirty)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 1)
        self.output.clear()
        self.resume()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, [])

    def test_second_server_cannot_redirect_finish_to_its_bank(self):
        self.start()
        other_open = Mock()
        tutorial.register_handlers(EventBus(), object(), other_open)
        self.resume()
        other_open.assert_not_called()
        self.assertFalse(self.player.ui.contains_overlay(664))
        self.assertEqual(self.player.open_modal_ifaces, [12, 15])

    def test_finish_restores_bank_and_inventory_actions_once(self):
        self.start()
        for _ in range(PAGE_COUNT - 1):
            self.click(NEXT, sub=9)
        self.output.clear()
        self.resume()
        self.assert_exit(PAGE_COUNT - 1)
        # The normal deposit and withdrawal entry points work after Finish.
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(_get_inv(self.player)[0])
        self.assertEqual(get_inv(self.player, INV_BANK)[1], (385, 1))
        self.click(bank_item_ops.COMP_BANK_ITEMS, op=2, sub=1)
        self.assertEqual(_get_inv(self.player)[0], (385, 1))
        self.assertEqual(_get_inv(self.player)[1], (385, 1))
        self.assertIsNone(get_inv(self.player, INV_BANK)[1])

    def test_early_close_persists_current_page_then_restart_from_first(self):
        self.start()
        self.click(NEXT, sub=9)
        self.output.clear()
        self.resume()
        self.assert_exit(1)
        self.start()
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 0)

    def test_escape_clears_tutorial_and_does_not_reopen_bank(self):
        self.start()
        self.click(NEXT, sub=9)
        self.output.clear()
        if_close(self.player, self.bus)
        self.assertFalse(self.player.ui.contains_overlay(664))
        self.assertEqual(self.player.open_modal_ifaces, [])
        self.assertNotIn(encode_if_open_sub(12, 161, 16, 0), self.output)
        self.assertIn(SEARCH_CLOSE, self.output)
        self.output.clear()
        self.resume()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, [])
        bank.open_bank(self.player, self.server)
        self.start()
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 0)

    def test_sessions_do_not_share_tutorial_page_or_packet_outputs(self):
        other, other_output = self.new_player("OtherTutorialTester")
        self.prepare_tutorial(other, other_output)
        self.start()
        self.start(other)
        self.click(NEXT, sub=9, player=other)
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 0)
        self.assertEqual(other.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 1)
        other_output.clear()
        self.resume()
        self.assertEqual(other.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 1)
        self.assertEqual(other_output, [])


if __name__ == "__main__":
    unittest.main()
