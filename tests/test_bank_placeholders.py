"""Bank placeholder controls, through normal rev243 button/count dispatch."""
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_item_forms, bank_storage, bank_transactions
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import InterfaceState
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close
from api.script import script_dsl
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net import interface_output, script_codecs
from net.protocol import encode_if_open_sub, encode_inv_partial, encode_varp
from net.state_codecs import encode_inv_full
from net.social_codecs import game_message

COINS = (995, 17)
SHARK = (385, 1)
PLACEHOLDER = (15469, 0)
GRID = (12, 12)
TAB = (12, 10)
TOGGLE = (12, 40)
RELEASE_ALL = (12, 140)
POPUP = (12, 109)
LEAVE_VARBIT = 3755


class BankPlaceholderTests(unittest.TestCase):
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
        self.input = SimpleNamespace(bus=self.bus, dumps_loader=self.loader)
        self.player = Player(username="PlaceholderTester", varps=PlayerVarps(self.store))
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

    def resume(self, count):
        PlayerInputProcess._handle_resume_countdialog(self.input, self.player, count)

    def tabs(self):
        return [bank_storage.tab_size(self.player, t) for t in range(1, 10)]

    def assert_layout(self, entries, sizes):
        self.assertEqual(list(self.bank)[:len(entries)], entries)
        self.assertTrue(all(entry is None for entry in list(self.bank)[len(entries):]))
        self.assertEqual(self.tabs(), sizes + [0] * (9 - len(sizes)))

    def assert_popup(self):
        self.assertEqual(self.output, [
            encode_if_open_sub(289, *POPUP, 1),
            script_codecs.run_client_script(4212,
                "Release all placeholders?|This option will release <col=ffb83f>all</col> the "
                "placeholders throughout your <col=ffb83f>whole bank</col>."
                "<br><br>Are you sure?|<col=ff0000>Cancel</col>|<col=0dc10d>Release them all</col>",
                (POPUP[0] << 16) | POPUP[1]),
        ])

    def test_toggle_preserves_tab_sizes_and_other_bits_of_shared_varp(self):
        self.seed([COINS] * 9, [1] * 9, selected=9)
        self.assertEqual(bank_transactions.VARBIT_LEAVE_PLACEHOLDERS, LEAVE_VARBIT)
        parent, start, end = self.store.defs[LEAVE_VARBIT]
        self.assertEqual((start, end), (29, 29))
        old = self.player.varps.get_varp(parent)
        self.assertNotEqual(old, 0)
        for op in (2, 10):
            self.click(TOGGLE, op=op)
            self.assertEqual(self.output, [])
        for value in (1, 0):
            self.click(TOGGLE)
            self.assertEqual(self.player.varps.get_varbit(LEAVE_VARBIT), value)
            expect = old | (value << start)
            self.assertEqual(self.player.varps.get_varp(parent), expect)
            self.assertEqual(self.output, [encode_varp(parent, expect, "")[:2]])
            self.output.clear()
        self.assert_layout([COINS] * 9, [1] * 9)

    def test_no_placeholders_and_other_ops_leave_existing_prompt_alone(self):
        pending = Mock()
        self.player.pending_count_input = pending
        self.click(RELEASE_ALL)
        self.assertEqual(self.output, [])
        self.assertIs(self.player.pending_count_input, pending)
        self.seed([PLACEHOLDER, COINS], [1])
        self.player.pending_count_input = pending
        self.click(RELEASE_ALL, op=2)
        self.assertEqual(self.output, [])
        self.assertIs(self.player.pending_count_input, pending)
        self.assert_layout([PLACEHOLDER, COINS], [1])
        pending.assert_not_called()

    def test_cancel_exact_confirmation_and_consume_answer_once(self):
        self.seed([PLACEHOLDER, COINS], [1])
        pending = Mock()
        self.player.pending_count_input = pending
        self.click(RELEASE_ALL)
        self.assert_popup()
        self.assertIsNot(self.player.pending_count_input, pending)
        self.output.clear()
        self.resume(0)
        self.assertEqual(self.output, [interface_output.close_sub(*POPUP)])
        self.assert_layout([PLACEHOLDER, COINS], [1])
        self.assertIsNone(self.player.pending_count_input)
        self.output.clear()
        self.resume(1)
        self.assertEqual(self.output, [])
        pending.assert_not_called()

    def test_confirm_removes_only_placeholders_and_defers_compaction_until_reopen(self):
        charged = item_stack(1323, 1, {"charges": 7})
        other = (bank_item_forms.placeholder_for(self.server, 379), 0)
        self.assertIsNotNone(other[0])
        entries = [PLACEHOLDER, charged, other, COINS, PLACEHOLDER]
        self.seed(entries, [1, 2, 1], selected=3)
        self.click(RELEASE_ALL)
        self.assert_popup()
        self.output.clear()
        # RESUME_P_COUNTDIALOG treats nonzero (including -1) as Yes.
        self.resume(-1)
        self.assert_layout([None, charged, None, COINS, None], [1, 2, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 3)
        self.assertIs(self.bank[1], charged)
        self.assertEqual(item_meta(self.bank[1]), {"charges": 7})
        self.assertEqual(self.output, [
            interface_output.close_sub(*POPUP),
            encode_inv_partial(INV_BANK, self.bank, [0, 2, 4])[:2],
        ])
        self.assertTrue(self.backpack.is_empty())
        self.assertTrue(self.worn.is_empty())
        self.assertIsNone(self.player.pending_count_input)
        self.assertFalse(self.player.varps.dirty)
        self.output.clear()
        if_close(self.player, self.bus)
        self.assert_layout([None, charged, None, COINS, None], [1, 2, 1])
        self.output.clear()
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)
        self.assert_layout([charged, COINS], [1, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertIn(encode_inv_full(INV_BANK, self.bank)[:2], self.output)
        self.assertIs(self.bank[0], charged)
        self.assertEqual(item_meta(self.bank[0]), {"charges": 7})

    def test_close_cancels_pending_release_before_reopen(self):
        self.seed([PLACEHOLDER, COINS], [1])
        self.click(RELEASE_ALL)
        self.assertIsNotNone(self.player.pending_count_input)
        if_close(self.player, self.bus)
        self.assertIsNone(self.player.pending_count_input)
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)
        self.output.clear()
        self.resume(1)
        self.assertEqual(self.output, [])
        self.assert_layout([PLACEHOLDER, COINS], [1])

    def test_stale_confirmation_after_slot_cleared_only_closes_popup(self):
        self.seed([PLACEHOLDER, COINS], [1])
        self.click(RELEASE_ALL)
        self.click(GRID, op=2, sub=0)
        self.assert_layout([COINS], [])
        self.output.clear()
        self.resume(1)
        self.assertEqual(self.output, [interface_output.close_sub(*POPUP)])
        self.assert_layout([COINS], [])

    def test_reopened_bank_reuses_freed_capacity_for_existing_transfers(self):
        self.seed([PLACEHOLDER, COINS], [1, 1], selected=2, capacity=2)
        self.backpack[0] = (1323, 1)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.click(RELEASE_ALL)
        self.resume(1)
        self.assert_layout([None, COINS], [1, 1])
        if_close(self.player, self.bus)
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)
        self.assert_layout([COINS], [1])
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(self.backpack[0])
        self.assert_layout([COINS, (1323, 1)], [1])
        self.click(GRID, op=2, sub=1)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.assert_layout([COINS], [1])

    def test_toggle_withdrawal_refill_and_explicit_placeholder_op(self):
        self.seed([SHARK, COINS], [1], selected=1)
        self.click(TOGGLE)
        self.click(GRID, op=2, sub=0)
        self.assert_layout([PLACEHOLDER, COINS], [1])
        self.assertEqual(self.backpack[0], SHARK)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assert_layout([SHARK, COINS], [1])
        self.assertIsNone(self.backpack[0])
        self.click(TOGGLE)
        self.click(GRID, op=10, sub=0)
        self.assert_layout([PLACEHOLDER, COINS], [1])
        self.assertEqual(self.backpack[0], SHARK)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assert_layout([SHARK, COINS], [1])
        self.click(GRID, op=2, sub=0)
        self.assert_layout([COINS], [])
        self.assertEqual(self.backpack[0], SHARK)

    def test_individual_and_tab_release_keep_immediate_compaction(self):
        self.seed([PLACEHOLDER, COINS, PLACEHOLDER, (379, 1)], [1, 1, 1], selected=3)
        self.click(TAB, op=7, sub=11)
        self.assert_layout([COINS, PLACEHOLDER, (379, 1)], [1, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.output.clear()
        self.click(TAB, op=7, sub=11)
        self.assertEqual(self.output, [game_message("You don't have any placeholders to release.")])
        self.output.clear()
        self.click(GRID, op=2, sub=1)
        self.assert_layout([COINS, (379, 1)], [1])
