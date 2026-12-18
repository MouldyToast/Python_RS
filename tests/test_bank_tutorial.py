"""Bank tutorial (664): exercise the registered input paths and real rev-243 output."""
import unittest

from api.player_output.dialogs import handle_resume_pausebutton
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank, bank_controls, bank_tutorial as tutorial
from engine.game.inv import INV_BANK, _get_inv, get_inv
from net import interface_output, script_codecs
from net.protocol import encode_if_open_sub, encode_if_set_events, encode_varp
from tests.bank_fixture import BankTestCase

# data/osrs-dumps: 2691 packs selected_hint 0..7, step 8..13, max_step 14..19.
HINT_VARP = 2691
HOST = (12, 108)
SIDE_HOST = (15, 58)
NEXT = (664, 31)
PREVIOUS = (664, 32)
PAUSE = (664, 9)
PAGE_COUNT = 13
SELECTED_HINT = 3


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
        handle_resume_pausebutton(self.player, (*PAUSE, -1), {})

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
        self.assertEqual(self.player.bank_tutorial_page, 0)
        self.assertEqual(self.player.open_modal_ifaces, [12, 15])
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_MAX_STEP), PAGE_COUNT)
        self.assertEqual(self.output, [
            interface_output.close_sub(161, 16),
            interface_output.close_sub(161, 74),
            script_codecs.run_client_script(917, -1, -2),
            encode_if_open_sub(12, 161, 16, 0),
            encode_if_open_sub(15, 161, 74, 0),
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
        handle_resume_pausebutton(self.player, (*PAUSE, 0), {})
        handle_resume_pausebutton(self.player, (*NEXT, -1), {})
        self.assertEqual(self.output, [])
        self.assertEqual(self.player.bank_tutorial_page, 0)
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
            self.assertEqual(self.player.bank_tutorial_page, index)
            self.assertEqual(self.output, self.page_packets(index))
        self.output.clear()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, self.page_packets(PAGE_COUNT - 1, dirty=False))
        for index in range(PAGE_COUNT - 2, -1, -1):
            self.output.clear()
            self.click(PREVIOUS, sub=9)
            self.assertEqual(self.player.bank_tutorial_page, index)
            self.assertEqual(self.output, self.page_packets(index))

    def assert_exit(self, page):
        self.assertIsNone(self.player.bank_tutorial_page)
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), page)
        self.assertEqual(self.output[:5], [
            script_codecs.run_client_script(3412, (12 << 16) | 108),
            script_codecs.run_client_script(3407, (15 << 16) | 58),
            interface_output.close_sub(*HOST),
            interface_output.close_sub(161, 16),
            interface_output.close_sub(161, 74),
        ])
        self.assertIn(encode_if_open_sub(12, 161, 16, 0), self.output[5:])
        self.assertIn(encode_if_open_sub(15, 161, 74, 0), self.output[5:])
        self.assertIn(encode_if_set_events(*bank_item_ops.COMP_BANK_ITEMS, 0,
                      get_inv(self.player, INV_BANK).size - 1, bank_item_ops._MASK_BANK_ITEMS), self.output[5:])
        self.assertIn(encode_if_set_events(*bank_item_ops.COMP_SIDE_ITEMS, 0,
                      _get_inv(self.player).size - 1, bank_item_ops._MASK_SIDE_ITEMS), self.output[5:])
        self.assertEqual(get_inv(self.player, INV_BANK)[0], (995, 19))
        self.assertEqual(_get_inv(self.player)[0], (385, 1))
        self.assertEqual(_get_inv(self.player)[1], (385, 1))
        self.assertFalse(self.player.varps.dirty)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_INSERT_MODE), 1)
        self.output.clear()
        self.resume()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, [])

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
        self.assertEqual(self.player.bank_tutorial_page, 0)

    def test_escape_clears_tutorial_and_does_not_reopen_bank(self):
        self.start()
        self.click(NEXT, sub=9)
        self.output.clear()
        if_close(self.player, self.bus)
        self.assertIsNone(self.player.bank_tutorial_page)
        self.assertEqual(self.player.open_modal_ifaces, [])
        self.assertNotIn(encode_if_open_sub(12, 161, 16, 0), self.output)
        self.assertIn(script_codecs.run_client_script(
            bank_controls.CS2_MESLAYER_CLOSE, bank_controls.MESLAYER_MODE_OBJSEARCH), self.output)
        self.output.clear()
        self.resume()
        self.click(NEXT, sub=9)
        self.assertEqual(self.output, [])
        bank.open_bank(self.player, self.server)
        self.start()
        self.assertEqual(self.player.bank_tutorial_page, 0)

    def test_sessions_do_not_share_tutorial_page_or_packet_outputs(self):
        other, other_output = self.new_player("OtherTutorialTester")
        self.prepare_tutorial(other, other_output)
        self.start()
        self.start(other)
        self.click(NEXT, sub=9, player=other)
        self.assertEqual(self.player.bank_tutorial_page, 0)
        self.assertEqual(other.bank_tutorial_page, 1)
        other_output.clear()
        self.resume()
        self.assertEqual(other.bank_tutorial_page, 1)
        self.assertEqual(other_output, [])


if __name__ == "__main__":
    unittest.main()
