"""Revision-243 incinerator grants and confirmation, through real input dispatch."""
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_storage
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import IfEvent, InterfaceState
from api.player_output.output import _flush_varps
from api.script import script_dsl
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank_worn
from content.interfaces.bank import bank
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.item import item_stack, item_meta
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net.protocol import encode_if_set_events, encode_inv_partial, encode_varp
from net.state_codecs import encode_inv_full

FILLER = (20594, 1)
COINS = (995, 17)
SHARK = (385, 1)
PLACEHOLDER = (15469, 0)
GRID = (12, 12)
TARGET = (12, 54)
CONFIRM = (12, 55)
TOGGLE = (12, 130)
SHOW_VARBIT = 5102


class BankIncineratorTests(unittest.TestCase):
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
        self.player = Player(username="IncineratorTester", varps=PlayerVarps(self.store))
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
        self.open_output = list(self.output)
        self.output.clear()

    def click(self, comp, op=1, sub=-1):
        self.assertTrue(self.bus.keyed.contains("if_button", (comp[0] << 16) | comp[1]))
        PlayerInputProcess._handle_if_button(self.input, self.player, *comp, op, sub)

    def drag(self, slot):
        PlayerInputProcess._handle_if_buttond(self.input, self.player, dict(
            sel_interface=GRID[0], sel_component=GRID[1], sel_sub=slot,
            sel_obj=self.bank[slot][0], tgt_interface=TARGET[0],
            tgt_component=TARGET[1], tgt_sub=-1, tgt_obj=-1))

    def assert_contents(self, entries, sizes=()):
        self.assertEqual(list(self.bank)[:len(entries)], entries)
        self.assertTrue(all(entry is None for entry in list(self.bank)[len(entries):]))
        self.assertEqual(self.bank.occupied_space(), len(entries))
        self.assertEqual([bank_storage.tab_size(self.player, t) for t in range(1, 10)],
                         list(sizes) + [0] * (9 - len(sizes)))

    def test_open_grants_entire_confirmation_range_and_drag_is_client_owned(self):
        expected = encode_if_set_events(*CONFIRM, 1, self.bank.size, IfEvent.Op1)
        self.assertEqual(self.bank.size, 1410)
        self.assertEqual(self.open_output.count(expected), 1)
        worn_grant = encode_if_set_events(*bank_worn.COMP_SIDE_WORNOPS, 0,
            self.backpack.size - 1, IfEvent.Op1 | IfEvent.Op9 | IfEvent.Op10 |
            IfEvent.Depth1 | IfEvent.DragTarget)
        self.assertEqual(self.open_output[self.open_output.index(expected) - 1], worn_grant)
        self.assertFalse(self.bus.keyed.contains("if_drag", EventBus.compose_long_key(
            (GRID[0] << 16) | GRID[1], (TARGET[0] << 16) | TARGET[1])))
        self.drag(0)
        self.assert_contents([COINS])
        self.assertEqual(self.output, [])
        self.assertIsNone(self.player.pending_count_input)

    def test_confirmation_removes_whole_stack_at_offset_and_preserves_metadata(self):
        charged = item_stack(1323, 1, {"charges": 7})
        self.seed([charged, COINS, SHARK], [])
        self.backpack[0] = (379, 1)
        self.worn[3] = (1277, 1)
        pending = Mock()
        self.player.pending_count_input = pending
        # IF_BUTTONX's obj is not used by the existing normal button route.
        PlayerInputProcess._handle_if_button(
            self.input, self.player, *CONFIRM, 1, 2, obj=COINS[0])
        self.assert_contents([charged, SHARK])
        self.assertIs(self.bank[0], charged)
        self.assertEqual(item_meta(self.bank[0]), {"charges": 7})
        self.assertEqual(self.backpack[0], (379, 1))
        self.assertEqual(self.worn[3], (1277, 1))
        self.assertEqual(self.output, [encode_inv_partial(INV_BANK, self.bank, [1, 2])[:2]])
        self.assertIs(self.player.pending_count_input, pending)
        pending.assert_not_called()

    def test_empty_numbered_tab_compacts_and_resets_selection(self):
        self.seed([COINS, SHARK, (379, 1)], [1, 1], selected=2)
        self.click(CONFIRM, sub=1)
        self.assert_contents([SHARK, (379, 1)], [1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.assertEqual(self.output[0], encode_inv_partial(INV_BANK, self.bank, [0, 1, 2])[:2])
        tab_varp = self.store.defs[bank_storage.VARBIT_TAB_SIZE[2]][0]
        current_varp = self.store.defs[bank_storage.VARBIT_CURRENT_TAB][0]
        self.assertEqual(self.output[1:], [
            encode_varp(varp, self.player.varps.get_varp(varp), "")[:2]
            for varp in (tab_varp, current_varp)])
        self.assertFalse(self.player.varps.dirty)

    def test_other_ops_and_placeholders_do_not_remove_items(self):
        self.seed([PLACEHOLDER, COINS], [1])
        for op in range(2, 11):
            self.click(CONFIRM, op=op, sub=2)
        self.click(CONFIRM, sub=1)
        self.assert_contents([PLACEHOLDER, COINS], [1])
        self.assertEqual(self.output, [])
        self.assertIsNone(self.player.pending_count_input)

    def test_missing_slot_resends_bank_without_mutation(self):
        for sub in (-1, 0, 2, self.bank.size + 1):
            with self.subTest(sub=sub):
                self.click(CONFIRM, sub=sub)
                self.assert_contents([COINS])
                self.assertEqual(self.output, [encode_inv_full(INV_BANK, self.bank)[:2]])
                self.output.clear()

    def test_final_confirm_subcomponent_maps_to_final_bank_slot(self):
        self.seed([FILLER] * (self.bank.size - 1) + [COINS], [], capacity=self.bank.size)
        self.click(CONFIRM, sub=self.bank.size)
        self.assert_contents([FILLER] * (self.bank.size - 1))
        self.assertEqual(self.output, [
            encode_inv_partial(INV_BANK, self.bank, [self.bank.size - 1])[:2]])

    def test_visibility_toggle_remains_a_separate_persistent_setting(self):
        varp, start, end = self.store.defs[SHOW_VARBIT]
        self.assertEqual(start, end)
        entries = [COINS, SHARK, (379, 1), FILLER]
        self.seed(entries, [1, 1, 1, 1])
        other_bits = self.player.varps.get_varp(varp) & 0xffffffff & ~(1 << start)
        self.assertNotEqual(other_bits, 0)  # The varp also stores tab sizes.
        self.player.varps.set_varp(varp, other_bits)
        _flush_varps(self.player)
        self.output.clear()
        self.click(TOGGLE, op=2)
        self.assertEqual(self.output, [])
        for value in (1, 0):
            self.click(TOGGLE)
            self.assertEqual(self.player.varps.get_varbit(SHOW_VARBIT), value)
            expected = other_bits | (value << start)
            expected = expected - (1 << 32) if expected >= (1 << 31) else expected
            self.assertEqual(self.player.varps.get_varp(varp), expected)
            self.assertEqual(self.output, [encode_varp(varp, expected, "")[:2]])
            self.output.clear()
        self.assert_contents(entries, [1, 1, 1, 1])

    def test_freed_capacity_is_available_to_existing_deposit_withdraw_paths(self):
        self.seed([COINS, SHARK], [], capacity=2)
        self.backpack[0] = (1323, 1)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.assert_contents([COINS, SHARK])
        self.click(CONFIRM, sub=2)
        self.assert_contents([COINS])
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(self.backpack[0])
        self.assert_contents([COINS, (1323, 1)])
        self.click(GRID, op=2, sub=1)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.assert_contents([COINS])
