"""Revision-243 bank fillers, via the actual button/count-dialog dispatchers."""
from engine.plugin.scripts.script_context import script_context
from itertools import product
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_storage
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import InterfaceState
from api.player_output.output import _flush_varps
from api.script import script_dsl
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank, bank_controls, bank_fillers as fillers
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.item import item_stack, item_meta
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net import interface_output, script_codecs
from net.protocol import encode_if_open_sub, encode_inv_partial, encode_varp
from net.protocol_defs_r243 import ServerProt
from net.social_codecs import game_message

FILLER = (20594, 1)
# enum 1907; 6281 is bits 28..31 of lotr_region (varp 967).
MODE_VARP = 967
LOW_BITS = 0x05A5A5A5
BUTTON = {1: 143, 2: 145, 3: 147, 4: 149, 0: 151}
FILL_BUTTON = (12, 153)
GRID = (12, 12)
POPUP = (12, 109)
CLEAR_ONE, CLEAR_ALL, EXAMINE = 7, 8, 11
COINS = (995, 17)
SHARK = (385, 1)
# Cache placeholder for shark, amount zero is still an occupied bank slot.
PLACEHOLDER = (15469, 0)
FULL = "Your bank is already full, so there is no reason to add any bank fillers."


class BankFillerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.loader = DumpsLoader(root).load()
        objs = _parse_config_dump(root / "config/dump.obj")
        cls.server = SimpleNamespace(
            entity_defs=SimpleNamespace(objs=objs, objs_by_sym={
                obj.sym_name: obj for obj in objs.values() if obj.sym_name}),
            combat_system=None,
        )
        cls.store = VarbitStore()
        cls.store.load_names(root)
        by_name = {name: id for id, name in cls.store.varp_names.items()}
        for id, definition in _parse_config_dump(root / "config/dump.varbit").items():
            raw = definition.raw
            if raw.get("basevar") in by_name and "startbit" in raw and "endbit" in raw:
                cls.store.defs[id] = (by_name[raw["basevar"]], int(raw["startbit"]),
                                      int(raw["endbit"]))

    def setUp(self):
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        script_dsl.init_resolver(self.loader, None)
        self.bus = EventBus()
        self.server = SimpleNamespace(**vars(self.__class__.server), bus=self.bus)
        bank.BankOpenScript().startup(script_context(self.bus), self.server)
        self.input = SimpleNamespace(bus=self.bus)
        self.player = Player(username="FillerTester", varps=PlayerVarps(self.store))
        self.player.bank_capacity = 62
        self.player.ui = InterfaceState()
        self.player.current_toplevel = 161
        self.output = []
        self.player.packet_writer = Mock()
        self.player.packet_writer.send_raw.side_effect = (
            lambda prot, payload, context: self.output.append((prot, bytes(payload))) or b""
        )
        self.player.writer = Mock()
        self.bank = get_inv(self.player, INV_BANK)
        self.backpack = _get_inv(self.player)
        self.worn = get_inv(self.player, INV_WORN)
        self.player.varps.set_varp(MODE_VARP, LOW_BITS)
        self.player.varps.set_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY, 21)
        self.seed([COINS], [])

    def seed(self, entries, sizes, selected=0, capacity=62):
        self.bank[:] = entries + [None] * (self.bank.size - len(entries))
        for tab in range(1, 10):
            bank_storage.set_tab_size(self.player, tab, sizes[tab - 1] if tab <= len(sizes) else 0)
        self.player.bank_capacity = capacity
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, selected)
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)
        self.output.clear()

    def click(self, comp, op=1, sub=-1):
        self.assertTrue(self.bus.keyed.contains("if_button", (comp[0] << 16) | comp[1]))
        PlayerInputProcess._handle_if_button(self.input, self.player, *comp, op, sub)

    def select(self, mode):
        self.click((12, BUTTON[mode]))

    def fill(self):
        self.click(FILL_BUTTON)

    def resume(self, count):
        PlayerInputProcess._handle_resume_countdialog(self.input, self.player, count)

    def tabs(self):
        return [bank_storage.tab_size(self.player, tab) for tab in range(1, 10)]

    def assert_contents(self, entries, sizes):
        self.assertEqual(list(self.bank)[:len(entries)], entries)
        self.assertTrue(all(entry is None for entry in list(self.bank)[len(entries):]))
        self.assertEqual(self.tabs(), sizes + [0] * (9 - len(sizes)))
        self.assertEqual(self.bank.occupied_space(), len(entries))

    def assert_fill_output(self, start, count):
        self.assertEqual(self.output, [
            game_message(f"You add {count} bank {'filler' if count == 1 else 'fillers'} to your bank."),
            encode_inv_partial(INV_BANK, self.bank, range(start, start + count))[:2],
        ])
        self.assertFalse(self.bank.modified)

    def assert_popup(self):
        self.assertEqual(self.output, [
            encode_if_open_sub(289, *POPUP, 1),
            script_codecs.run_client_script(4212,
                "Clear all fillers?|This option will clear <col=ffb83f>all</col> the bank "
                "fillers throughout your <col=ffb83f>whole bank</col>.<br><br>Are you sure?"
                "|<col=ff0000>Cancel</col>|<col=0dc10d>Clear them all</col>",
                (POPUP[0] << 16) | POPUP[1]),
        ])

    def test_select_modes_absolute_varbit_and_transmitop_guards(self):
        self.assertEqual(fillers.VARBIT_FILLER_MODE, 6281)
        self.player.varps.set_varp(MODE_VARP, LOW_BITS | (15 << 28))
        _flush_varps(self.player)
        self.output.clear()
        self.click((12, BUTTON[1]), op=2)
        self.click(FILL_BUTTON, op=2)
        self.assertEqual(self.output, [])
        for mode in (1, 2, 3, 4, 0):
            self.select(mode)
            self.assertEqual(self.player.varps.get_varbit(fillers.VARBIT_FILLER_MODE), mode)
            self.assertEqual(self.player.varps.get_varp(MODE_VARP) & 0xffffffff,
                             LOW_BITS | (mode << 28))
            self.assertEqual(self.output, [
                encode_varp(MODE_VARP, LOW_BITS | (mode << 28), "")[:2]])
            self.output.clear()
            self.select(mode)
            self.assertEqual(self.output, [])

    def test_fixed_fills_append_separate_slots_in_main_tab_and_clamp(self):
        charged = item_stack(1323, 1, {"charges": 7})
        entries = [PLACEHOLDER, charged, COINS]
        self.seed(entries, [1, 1], selected=2, capacity=16)
        for mode, count in ((1, 1), (2, 10), (3, 2)):
            self.select(mode)
            self.output.clear()
            start = len(entries)
            self.fill()
            entries += [FILLER] * count
            self.assert_contents(entries, [1, 1])
            self.assertIs(self.bank[1], charged)
            self.assertEqual(item_meta(self.bank[1]), {"charges": 7})
            self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 2)
            self.assert_fill_output(start, count)
        self.output.clear()
        self.fill()
        self.assertEqual(self.output, [game_message(FULL)])
        self.assert_contents(entries, [1, 1])
        self.assertTrue(self.backpack.is_empty())
        self.assertTrue(self.worn.is_empty())

    def test_all_and_unknown_mode_use_existing_capacity_fallback(self):
        for mode in (0, 15):
            self.seed([COINS], [1], capacity=8)
            self.player.varps.set_varbit(fillers.VARBIT_FILLER_MODE, mode)
            _flush_varps(self.player)
            self.output.clear()
            self.fill()
            self.assert_contents([COINS] + [FILLER] * 7, [1])
            self.assert_fill_output(1, 7)

    def test_custom_x_consumes_absolute_count_once_without_changing_withdraw_x(self):
        self.seed([COINS], [], capacity=11)
        self.select(4)
        self.output.clear()
        old_count = Mock()
        self.player.pending_count_input = old_count
        self.fill()
        self.assertEqual(self.output, [script_codecs.run_client_script(108, "Enter amount:")])
        self.assertIsNot(self.player.pending_count_input, old_count)
        self.output.clear()
        self.resume(0)
        self.assertEqual(self.output, [])
        self.assertIsNone(self.player.pending_count_input)
        self.fill()
        self.output.clear()
        self.resume(-3)
        self.assert_contents([COINS] + [FILLER] * 3, [])
        self.assert_fill_output(1, 3)
        self.assertEqual(self.player.varps.get_varbit(bank_controls.VARBIT_REQUESTED_QUANTITY), 21)
        self.assertEqual(self.player.varps.get_varbit(fillers.VARBIT_FILLER_MODE), 4)
        self.output.clear()
        self.resume(8)
        self.assertEqual(self.output, [])
        old_count.assert_not_called()

    def test_clear_one_uses_filler_branch_before_normal_item_handler(self):
        self.seed([FILLER, SHARK, COINS], [1, 1], selected=2)
        callback = Mock()
        for op in range(1, 12):
            self.bus.subscribe_keyed(bank_item_ops.BANK_ITEM_OP_EVENT, EventBus.compose_long_key(FILLER[0], op), callback)
        for op in (1, 2, 3, 4, 5, 6, 9, 10):
            self.click(GRID, op=op, sub=0)
            self.assertEqual(self.output, [])
        self.click(GRID, op=EXAMINE, sub=0)
        self.assertEqual(self.output, [game_message("Fills your bank.")])
        self.output.clear()
        self.click(GRID, op=CLEAR_ONE, sub=0)
        self.assert_contents([SHARK, COINS], [1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.output[0], encode_inv_partial(INV_BANK, self.bank, [0, 1, 2])[:2])
        self.assertFalse(self.player.varps.dirty)
        self.assertTrue(self.backpack.is_empty())
        callback.assert_not_called()
        self.assertIsNone(self.player.pending_count_input)

    def test_clear_all_confirms_or_cancels_then_trims_each_affected_tab(self):
        charged = item_stack(1323, 1, {"charges": 7})
        entries = [FILLER, PLACEHOLDER, FILLER, charged, FILLER, COINS, FILLER, FILLER]
        self.seed(entries, [2, 2, 1], selected=3)
        old_count = Mock()
        self.player.pending_count_input = old_count
        self.click(GRID, op=CLEAR_ALL, sub=0)
        self.assert_popup()
        self.output.clear()
        self.resume(0)
        self.assertEqual(self.output, [interface_output.close_sub(*POPUP)])
        self.assert_contents(entries, [2, 2, 1])
        self.assertIsNone(self.player.pending_count_input)
        old_count.assert_not_called()
        self.output.clear()
        self.click(GRID, op=CLEAR_ALL, sub=6)
        self.assert_popup()
        self.output.clear()
        # Existing confirmation treats every nonzero count as yes.
        self.resume(-2)
        self.assert_contents([PLACEHOLDER, charged, COINS], [1, 1])
        self.assertIs(self.bank[1], charged)
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.output[0], interface_output.close_sub(*POPUP))
        self.assertEqual(self.output[1][0], ServerProt.UPDATE_INV_PARTIAL)
        self.assertFalse(self.player.varps.dirty)
        self.assertIsNone(self.player.pending_count_input)
        self.output.clear()
        self.resume(1)
        self.assertEqual(self.output, [])

    def test_clear_all_when_lower_tab_disappears_packs_immediately(self):
        # Original tab 2 becomes tab 1 as the filler-only tab 1 disappears.
        # Its own filler must be trimmed before sending the bank snapshot.
        self.seed([FILLER, FILLER, SHARK, COINS], [1, 2], selected=2, capacity=4)
        self.click(GRID, op=CLEAR_ALL, sub=0)
        self.output.clear()
        self.resume(1)
        self.assert_contents([SHARK, COINS], [1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        tab_varp = self.store.get(bank_storage.VARBIT_TAB_SIZE[1])[0]
        current_varp = self.store.get(bank_storage.VARBIT_CURRENT_TAB)[0]
        self.assertEqual(self.output, [
            interface_output.close_sub(*POPUP),
            encode_inv_partial(INV_BANK, self.bank, [0, 1, 2, 3])[:2],
            encode_varp(tab_varp, self.player.varps.get_varp(tab_varp), "")[:2],
            encode_varp(current_varp, self.player.varps.get_varp(current_varp), "")[:2],
        ])
        self.assertFalse(self.player.varps.dirty)
        self.assertIsNone(self.player.pending_count_input)
        # No reopen/repair pass: an immediately following deposit uses the
        # free slot, and withdrawing it restores the same packed bank.
        self.backpack[0] = (1323, 1)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(self.backpack[0])
        self.assert_contents([SHARK, COINS, (1323, 1)], [1])
        self.click(GRID, op=2, sub=2)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.assert_contents([SHARK, COINS], [1])
        # Bank reopen no longer changes the saved layout.
        bank.open_bank(self.player, self.server)
        self.assert_contents([SHARK, COINS], [1])

    def test_clear_all_multiple_renumbered_tabs_preserves_untouched_tabs_and_metadata(self):
        first = item_stack(1323, 1, {"charges": 7})
        second = item_stack(1323, 1, {"charges": 11})
        numbered = [[FILLER], [PLACEHOLDER], [FILLER, FILLER],
                    [FILLER, first], [FILLER], [SHARK], [FILLER, second],
                    [FILLER], [FILLER, COINS]]
        main = [FILLER, (379, 1)]
        original = [entry for tab in numbered for entry in tab] + main
        self.seed(original, [len(tab) for tab in numbered], selected=9)
        self.click(GRID, op=CLEAR_ALL, sub=0)
        self.output.clear()
        self.resume(1)
        self.assert_contents([PLACEHOLDER, first, SHARK, second, COINS, (379, 1)],
                             [1, 1, 1, 1, 1])
        self.assertIs(self.bank[1], first)
        self.assertIs(self.bank[3], second)
        self.assertEqual(item_meta(self.bank[1]), {"charges": 7})
        self.assertEqual(item_meta(self.bank[3]), {"charges": 11})
        self.assertEqual(bank_storage.tab_range(self.player, self.bank, 0),
                         (5, self.bank.size))
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.output[0], interface_output.close_sub(*POPUP))
        self.assertEqual(self.output[1][0], ServerProt.UPDATE_INV_PARTIAL)
        self.assertFalse(self.player.varps.dirty)

    def test_clear_all_tab_layout_matrix(self):
        # For each of three numbered tabs, keep it, trim it, or remove it.
        # Independently test an empty/main-only-filler/mixed main tab.
        survivors = [SHARK, PLACEHOLDER, COINS]
        main_item = (379, 1)
        for modes in product(range(3), repeat=3):
            tabs = [[item] if mode == 0 else [FILLER, item] if mode == 1
                    else [FILLER, FILLER] for mode, item in zip(modes, survivors)]
            for main in ([], [FILLER], [FILLER, main_item]):
                original = [entry for tab in tabs for entry in tab] + main
                if FILLER not in original:
                    continue
                with self.subTest(modes=modes, main=main):
                    self.seed(original, [len(tab) for tab in tabs], selected=3)
                    self.click(GRID, op=CLEAR_ALL, sub=original.index(FILLER))
                    self.output.clear()
                    self.resume(1)
                    remaining_tabs = [item for mode, item in zip(modes, survivors) if mode != 2]
                    self.assert_contents(remaining_tabs + [item for item in main if item != FILLER],
                                         [1] * len(remaining_tabs))
                    self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB),
                                     3 if len(remaining_tabs) == 3 else 0)
                    self.assertEqual(self.output[0], interface_output.close_sub(*POPUP))
                    self.assertEqual(self.output[1][0], ServerProt.UPDATE_INV_PARTIAL)
                    self.assertFalse(self.player.varps.dirty)

    def test_stale_clear_all_answer_after_last_filler_removed_just_closes_popup(self):
        self.seed([FILLER, COINS], [])
        self.click(GRID, op=CLEAR_ALL, sub=0)
        self.click(GRID, op=CLEAR_ONE, sub=0)
        self.assert_contents([COINS], [])
        self.output.clear()
        self.resume(1)
        self.assertEqual(self.output, [interface_output.close_sub(*POPUP)])

    def test_fillers_hold_capacity_without_changing_ordinary_item_transfers(self):
        self.seed([COINS], [], capacity=2)
        self.backpack[0] = SHARK
        self.select(0)
        self.fill()
        self.assert_contents([COINS, FILLER], [])
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertEqual(self.backpack[0], SHARK)
        self.assert_contents([COINS, FILLER], [])
        self.click(GRID, op=CLEAR_ONE, sub=1)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(self.backpack[0])
        self.assert_contents([COINS, SHARK], [])
        self.click(GRID, op=2, sub=1)
        self.assertEqual(self.backpack[0], SHARK)
        self.assert_contents([COINS], [])


if __name__ == "__main__":
    unittest.main()
