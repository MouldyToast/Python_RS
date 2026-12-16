"""Bank tab selection, relocation and reordering via real rev243 input dispatch."""
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_storage, bank_transactions
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import IfEvent, InterfaceState
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close
from api.script import script_dsl
from content.interfaces.bank import bank, bank_side_ops, bank_controls, deposit_box
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_INVENTORY, INV_WORN, _get_inv, get_inv, inv_send
from engine.game.item import item_meta, item_stack
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net.protocol import encode_if_set_events, encode_inv_partial, encode_varp
from net.state_codecs import encode_inv_full
from net.social_codecs import game_message

COINS = (995, 17)
SHARK = (385, 1)
LOBSTER = (379, 1)
SWORD = (1323, 1)
PLACEHOLDER = (15469, 0)
GRID = (12, 12)
TABS = (12, 10)
SIDE = (15, 3)
WORN_SIDE = (15, 4)
SEARCH = (12, 42)
EXT_MAIN = 1428


class BankTabsReorderTests(unittest.TestCase):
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
        self.player = Player(username="BankTabsTester", varps=PlayerVarps(self.store))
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

    def flush(self):
        _flush_varps(self.player)
        self.output.clear()

    def drag(self, src, dst, source, target, obj=-1, target_obj=-1):
        key = EventBus.compose_long_key((src[0] << 16) | src[1], (dst[0] << 16) | dst[1])
        self.assertTrue(self.bus.keyed.contains("if_drag", key))
        PlayerInputProcess._handle_if_buttond(self.input, self.player, dict(
            sel_interface=src[0], sel_component=src[1], sel_sub=source, sel_obj=obj,
            tgt_interface=dst[0], tgt_component=dst[1], tgt_sub=target, tgt_obj=target_obj))

    def tabs(self):
        return [bank_storage.tab_size(self.player, t) for t in range(1, 10)]

    def assert_layout(self, entries, sizes=()):
        self.assertEqual(list(self.bank)[:len(entries)], entries)
        self.assertTrue(all(entry is None for entry in list(self.bank)[len(entries):]))
        self.assertEqual(self.tabs(), list(sizes) + [0] * (9 - len(sizes)))

    def assert_bank_update(self, slots, *varps):
        self.assertEqual(self.output, [
            encode_inv_partial(INV_BANK, self.bank, slots)[:2],
            *(encode_varp(v, self.player.varps.get_varp(v), "")[:2] for v in varps),
        ])
        self.assertFalse(self.player.varps.dirty)
        self.output.clear()

    def tab_varp(self, tab):
        return self.store.defs[bank_storage.VARBIT_TAB_SIZE[tab]][0]

    def test_open_grants_tab_icons_and_extended_drop_targets_in_original_order(self):
        tab_main = encode_if_set_events(*TABS, 10, 10, IfEvent.Op1 | IfEvent.Op7 | IfEvent.DragTarget)
        tab_other = encode_if_set_events(*TABS, 11, 19, IfEvent.Op1 | IfEvent.Op6 |
                                         IfEvent.Op7 | IfEvent.Depth1 | IfEvent.DragTarget)
        ext = encode_if_set_events(*GRID, EXT_MAIN, EXT_MAIN+9, IfEvent.DragTarget)
        side = encode_if_set_events(*SIDE, 0, self.backpack.size-1,
            bank_controls._ops(*range(1, 11)) | IfEvent.Depth1 | IfEvent.DragTarget)
        worn = encode_if_set_events(*WORN_SIDE, 0, self.backpack.size-1,
            IfEvent.Op1 | IfEvent.Op9 | IfEvent.Op10 | IfEvent.Depth1 | IfEvent.DragTarget)
        start = self.open_output.index(side)
        self.assertEqual(self.open_output[start:start+5], [side, tab_main, tab_other, ext, worn])
        self.assertEqual(self.open_output.count(tab_main), 1)
        self.assertEqual(self.open_output.count(tab_other), 1)
        self.assertEqual(self.open_output.count(ext), 1)

    def test_tab_and_search_view_mirror_preserve_shared_note_varbit(self):
        self.seed([COINS, SHARK], [1, 1], selected=2)
        self.player.varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        self.flush()
        current = bank_storage.VARBIT_CURRENT_TAB
        parent = self.store.defs[current][0]
        self.click(TABS, sub=11)
        self.assertEqual(self.player.varps.get_varbit(current), 1)
        self.assertEqual(self.output, [encode_varp(parent, self.player.varps.get_varp(parent), "")[:2]])
        self.output.clear()
        self.click(TABS, sub=13)
        self.assertEqual(self.output, [game_message(
            "To create a new tab, drag items from your bank onto this tab.")])
        self.output.clear()
        self.click(TABS, sub=9)
        self.click(TABS, sub=20)
        self.click(SEARCH, op=2)
        self.assertEqual(self.output, [])
        self.assertEqual(self.player.varps.get_varbit(current), 1)
        self.click(SEARCH)
        self.assertEqual(self.player.varps.get_varbit(current), 0)
        self.assertEqual(self.player.varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
        self.assertEqual(self.output, [encode_varp(parent, self.player.varps.get_varp(parent), "")[:2]])
        self.assert_layout([COINS, SHARK], [1, 1])

    def test_collapse_tab_moves_its_block_into_main_and_resets_invalid_selection(self):
        self.seed([COINS, SHARK, SWORD, LOBSTER, (1277, 1)], [2, 1, 1], selected=3)
        self.click(TABS, op=6, sub=12)
        self.assert_layout([COINS, SHARK, LOBSTER, (1277, 1), SWORD], [2, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        # Collapse writes tab 2 to zero before compacting it back to one,
        # so even the unchanged final value is flushed in its original order.
        self.assert_bank_update([2, 3, 4], self.tab_varp(2), self.tab_varp(3),
                                self.store.defs[bank_storage.VARBIT_CURRENT_TAB][0])

    def test_drag_creates_new_tab_and_preserves_item_stack_metadata(self):
        charged = item_stack(1323, 1, {"charges": 7})
        self.seed([COINS, SHARK, charged], [])
        self.drag(GRID, TABS, 2, 11, obj=1323)
        self.assert_layout([charged, COINS, SHARK], [1])
        self.assertIs(self.bank[0], charged)
        self.assertEqual(item_meta(self.bank[0]), {"charges": 7})
        self.assert_bank_update([0, 1, 2], self.tab_varp(1))

    def test_extended_and_icon_drop_share_tab_move_and_tab_counters(self):
        self.seed([COINS, SHARK, SWORD, LOBSTER, (1277, 1)], [2, 1, 1])
        self.drag(GRID, GRID, 0, EXT_MAIN+2, obj=COINS[0])
        self.assert_layout([SHARK, SWORD, COINS, LOBSTER, (1277, 1)], [1, 2, 1])
        parents = list(dict.fromkeys([self.tab_varp(1), self.tab_varp(2)]))
        self.assert_bank_update([0, 1, 2], *parents)
        self.drag(GRID, TABS, 4, 11, obj=1277)
        self.assert_layout([SHARK, (1277, 1), SWORD, COINS, LOBSTER], [2, 2, 1])
        self.assert_bank_update([1, 2, 3, 4], self.tab_varp(1))

    def test_drag_last_item_to_main_compacts_numbered_tabs_then_transfer_works(self):
        self.seed([COINS, SHARK, LOBSTER], [1, 1], selected=2, capacity=4)
        self.drag(GRID, GRID, 0, EXT_MAIN, obj=COINS[0])
        self.assert_layout([SHARK, LOBSTER, COINS], [1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 0)
        self.click(TABS, sub=11)
        self.backpack[0] = SWORD
        self.click(SIDE, op=2, sub=0)
        self.assert_layout([SHARK, SWORD, LOBSTER, COINS], [2])
        self.assertIsNone(self.backpack[0])
        self.click(GRID, op=2, sub=1)
        self.assert_layout([SHARK, LOBSTER, COINS], [1])
        self.assertEqual(self.backpack[0], SWORD)

    def test_tab_icon_reorder_rotates_blocks_and_keeps_current_tab_number(self):
        self.seed([COINS, SHARK, SWORD, LOBSTER, (1277, 1)], [1, 2, 1], selected=1)
        self.drag(TABS, TABS, 11, 13)
        self.assert_layout([SHARK, SWORD, LOBSTER, COINS, (1277, 1)], [2, 1, 1])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 1)
        parents = list(dict.fromkeys([self.tab_varp(1), self.tab_varp(2)]))
        self.assert_bank_update([0, 1, 2, 3], *parents)
        for source, target in ((10, 11), (11, 10), (14, 11), (11, 14), (11, 11)):
            self.drag(TABS, TABS, source, target)
            self.assertEqual(self.output, [])

    def test_grid_swap_insert_and_adjacent_reorder_both_directions(self):
        charged = item_stack(1323, 1, {"charges": 9})
        self.seed([COINS, SHARK, LOBSTER, charged], [4])
        self.drag(GRID, GRID, 0, 3, obj=COINS[0])
        self.assert_layout([charged, SHARK, LOBSTER, COINS], [4])
        self.assert_bank_update([0, 3])
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        self.flush()
        self.drag(GRID, GRID, 0, 3, obj=1323)
        self.assert_layout([SHARK, LOBSTER, COINS, charged], [4])
        self.assert_bank_update([0, 1, 2, 3])
        self.drag(GRID, GRID, 3, 0, obj=1323)
        self.assert_layout([charged, SHARK, LOBSTER, COINS], [4])
        self.assert_bank_update([0, 1, 2, 3])
        self.drag(GRID, GRID, 0, 1, obj=1323)
        self.assert_layout([SHARK, charged, LOBSTER, COINS], [4])
        self.assert_bank_update([0, 1])
        self.assertIs(self.bank[1], charged)

    def test_grid_cross_tab_empty_source_and_same_tab_drop_resync(self):
        self.seed([COINS, SHARK, LOBSTER], [1, 1])
        expected = encode_inv_full(INV_BANK, self.bank)[:2]
        for src, dst, a, b in ((GRID, GRID, 0, 1), (GRID, GRID, 3, 2),
                                (GRID, TABS, 0, 11), (GRID, GRID, 0, EXT_MAIN+1),
                                (GRID, TABS, 3, 13), (GRID, GRID, -1, EXT_MAIN)):
            self.drag(src, dst, a, b)
            self.assertEqual(self.output, [expected])
            self.output.clear()
        for a, b in ((-1, 0), (0, -1), (0, 0), (0, EXT_MAIN+10)):
            self.drag(GRID, GRID, a, b)
            self.assertEqual(self.output, [])
        self.assert_layout([COINS, SHARK, LOBSTER], [1, 1])

    def test_invalid_computed_tab_target_keeps_existing_double_resync(self):
        # A malformed saved tab count can compute a target beyond the bank.
        # Preserve both resends on this existing guard path, without mutating.
        self.seed([COINS], [1])
        bank_storage.set_tab_size(self.player, 1, self.bank.size + 1)
        self.flush()
        self.drag(GRID, TABS, 0, 12, obj=COINS[0])
        expected = encode_inv_full(INV_BANK, self.bank)[:2]
        self.assertEqual(self.output, [expected, expected])
        self.assert_layout([COINS], [self.bank.size + 1])

    def test_main_empty_target_swaps_but_numbered_insert_into_gap_is_refused(self):
        self.seed([COINS, SHARK, LOBSTER], [])
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        self.flush()
        self.drag(GRID, GRID, 0, 5, obj=COINS[0])
        self.assert_layout([None, SHARK, LOBSTER, None, None, COINS])
        self.assert_bank_update([0, 5])
        self.seed([COINS, PLACEHOLDER, SHARK, LOBSTER], [4])
        self.click((12, 140))
        PlayerInputProcess._handle_resume_countdialog(self.input, self.player, 1)
        self.output.clear()
        self.drag(GRID, GRID, 3, 1, obj=LOBSTER[0])
        self.assert_layout([COINS, None, SHARK, LOBSTER], [4])
        self.assertEqual(self.output, [encode_inv_full(INV_BANK, self.bank)[:2]])

    def test_all_three_backpack_drag_hosts_share_swap_and_mask_refresh(self):
        self.player.varps.set_varbit(bank_controls.VARBIT_INSERT_MODE, 1)
        for comp in (SIDE, WORN_SIDE, deposit_box.COMP_BOX_INVENTORY):
            with self.subTest(comp=comp):
                if comp == deposit_box.COMP_BOX_INVENTORY:
                    deposit_box.open_deposit_box(self.player, self.server, bank._deposit_box_actions())
                self.backpack[0], self.backpack[2] = SWORD, SHARK
                inv_send(self.player, self.backpack)
                bank_side_ops.refresh_side_ops(self.player, self.server)
                self.flush()
                self.drag(comp, comp, 0, 2, obj=1323)
                self.assertEqual((self.backpack[0], self.backpack[2]), (SHARK, SWORD))
                self.assertEqual(self.player.varps.get_varp(bank_side_ops.VARP_IF2_WEAR), 4)
                self.assertEqual(self.player.varps.get_varp(bank_side_ops.VARP_IF3_CONSUMABLE), 1)
                self.assertEqual(self.output, [
                    encode_inv_partial(INV_INVENTORY, self.backpack, [0, 2])[:2],
                    encode_varp(bank_side_ops.VARP_IF2_WEAR, 4, "")[:2],
                    encode_varp(bank_side_ops.VARP_IF3_CONSUMABLE, 1, "")[:2],
                ])
                self.output.clear()
                self.drag(comp, comp, 1, 2)
                self.assertEqual(self.output, [encode_inv_full(INV_INVENTORY, self.backpack)[:2]])
                self.output.clear()
                self.drag(comp, comp, 0, self.backpack.size)
                self.assertEqual(self.output, [])
