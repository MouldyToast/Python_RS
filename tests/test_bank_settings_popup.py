"""Bank settings and storage-tab mirrors, through normal rev243 input dispatch."""
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_transactions
from api.bank import bank_storage
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import InterfaceState
from api.player_output.output import _flush_varps
from api.script import script_dsl
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import bank, bank_side_ops, deposit_box, group_storage
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net.protocol import encode_varp

COINS = (995, 17)
SHARK = (385, 1)
GRID = (12, 12)
POPUP_OUT = (12, 52)
POPUP_IN = (12, 124)
POTION = (12, 126)
BOX_TOGGLE = (192, 42)
SHOW_POPUP = 19722
FORGET_POPUP = 19723
BOX_HIDE_WORN = 20095
PREVIOUS_TAB = 11033
POTION_UNLOCKED = 11295
SETTINGS = dict(zip(range(130, 140), (
    5102, 10336, 10079, 16125, 8352, 5364, 19721, 19723, 11437, 17871,
)))


class BankSettingsPopupTests(unittest.TestCase):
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
        self.player = Player(username="SettingsTester", varps=PlayerVarps(self.store))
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

    def flush(self):
        _flush_varps(self.player)
        self.output.clear()

    def assert_varp_packets(self, *varps):
        self.assertEqual(self.output, [
            encode_varp(v, self.player.varps.get_varp(v), "")[:2] for v in varps])
        self.assertFalse(self.player.varps.dirty)
        self.output.clear()

    def test_all_ten_toggles_mirror_only_their_own_bit(self):
        entries = [COINS] * 9
        self.seed(entries, [1] * 9, selected=9)
        # Keep a pending count prompt unchanged, as in the existing handler.
        pending = Mock()
        self.player.pending_count_input = pending
        for child, bit in SETTINGS.items():
            with self.subTest(child=child):
                parent, start, end = self.store.defs[bit]
                self.assertEqual(start, end)
                self.click((12, child), op=2)
                self.assertEqual(self.output, [])
                for value in (1, 0):
                    old = self.player.varps.get_varp(parent)
                    self.click((12, child))
                    self.assertEqual(self.player.varps.get_varbit(bit), value)
                    self.assertEqual(self.player.varps.get_varp(parent) & 0xffffffff,
                                     (old & 0xffffffff) ^ (1 << start))
                    self.assert_varp_packets(parent)
                self.assertIs(self.player.pending_count_input, pending)
                self.assertEqual(list(self.bank)[:9], entries)
                self.assertEqual([bank_storage.tab_size(self.player, t) for t in range(1, 10)],
                                 [1] * 9)
        pending.assert_not_called()

    def test_sideops_toggle_refreshes_masks_after_setting_write(self):
        self.backpack[0] = (1323, 1)  # wearable
        self.backpack[1] = SHARK     # consumable
        self.player.varps.set_varp(bank_side_ops.VARP_IF1_SPECIAL, 16)
        self.player.varps.set_varp(bank_side_ops.VARP_IF4_FILL, 32)
        self.flush()
        parent = self.store.defs[SETTINGS[132]][0]
        # An unrelated toggle must not refresh the stale masks.
        self.click((12, 131))
        self.assert_varp_packets(self.store.defs[SETTINGS[131]][0])
        self.assertEqual(self.player.varps.get_varp(bank_side_ops.VARP_IF1_SPECIAL), 16)
        self.click((12, 132))
        for varp, value in ((bank_side_ops.VARP_IF2_WEAR, 1),
                            (bank_side_ops.VARP_IF3_CONSUMABLE, 2),
                            (bank_side_ops.VARP_IF1_SPECIAL, 0),
                            (bank_side_ops.VARP_IF4_FILL, 0)):
            self.assertEqual(self.player.varps.get_varp(varp), value)
        self.assert_varp_packets(parent, bank_side_ops.VARP_IF2_WEAR, bank_side_ops.VARP_IF3_CONSUMABLE,
                                 bank_side_ops.VARP_IF1_SPECIAL, bank_side_ops.VARP_IF4_FILL)
        self.click((12, 132))
        self.assert_varp_packets(parent)  # no redundant mask packets

    def test_deposit_box_toggle_shares_handler_not_bank_worn_setting(self):
        self.seed([COINS] * 9, [1] * 9, selected=9)
        self.player.varps.set_varbit(SHOW_POPUP, 1)
        self.player.varps.set_varbit(FORGET_POPUP, 1)
        self.flush()
        # Open through the same callbacks that the loc handler uses.
        deposit_box.open_deposit_box(self.player, self.server, bank._deposit_box_actions())
        self.flush()
        self.click(BOX_TOGGLE, op=2)
        self.assertEqual(self.output, [])
        parent = self.store.defs[BOX_HIDE_WORN][0]
        for value in (1, 0):
            self.click(BOX_TOGGLE)
            self.assertEqual(self.player.varps.get_varbit(BOX_HIDE_WORN), value)
            self.assertEqual(self.player.varps.get_varbit(SETTINGS[135]), 0)
            self.assertEqual(self.player.varps.get_varbit(SHOW_POPUP), 1)
            self.assertEqual(self.player.varps.get_varbit(FORGET_POPUP), 1)
            self.assertEqual(bank_storage.tab_size(self.player, 9), 1)
            self.assert_varp_packets(parent)

    def test_popup_open_close_are_absolute_and_preserve_tab_nine(self):
        self.seed([COINS] * 9, [1] * 9, selected=9)
        varps = self.player.varps
        varps.set_varbit(FORGET_POPUP, 1)
        varps.set_varbit(BOX_HIDE_WORN, 1)
        self.flush()
        parent = self.store.defs[SHOW_POPUP][0]
        for comp, value in ((POPUP_OUT, 1), (POPUP_IN, 0)):
            self.click(comp)
            self.assertEqual(varps.get_varbit(SHOW_POPUP), value)
            self.assert_varp_packets(parent)
            self.click(comp)
            self.assertEqual(self.output, [])
            self.assertEqual(varps.get_varbit(FORGET_POPUP), 1)
            self.assertEqual(varps.get_varbit(BOX_HIDE_WORN), 1)
            self.assertEqual(bank_storage.tab_size(self.player, 9), 1)
        self.click(POPUP_IN, op=2)
        self.assertEqual(self.output, [])

    def test_locked_potion_paths_and_invalid_ops_do_not_change_tab(self):
        self.seed([COINS, SHARK], [1, 1], selected=2)
        for comp, op in ((POTION, 1), (POPUP_OUT, 3)):
            with self.assertLogs("rsprox.content.bank", level="INFO"):
                self.click(comp, op)
            self.assertEqual(self.output, [])
        self.player.varps.set_varbit(POTION_UNLOCKED, 1)
        self.flush()
        self.click(POTION, op=2)
        self.click(POPUP_IN, op=3)
        self.assertEqual(self.output, [])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 2)
        self.assertEqual(self.player.varps.get_varbit(PREVIOUS_TAB), 0)

    def test_potion_button_and_shortcut_restore_previous_tab_and_shared_notes(self):
        self.seed([COINS, SHARK], [1, 1], selected=2)
        varps = self.player.varps
        varps.set_varbit(POTION_UNLOCKED, 1)
        varps.set_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES, 1)
        self.flush()
        current = bank_storage.VARBIT_CURRENT_TAB
        prev_parent, current_parent = self.store.defs[PREVIOUS_TAB][0], self.store.defs[current][0]
        for comp, op in ((POTION, 1), (POPUP_OUT, 3)):
            self.click(comp, op)
            self.assertEqual(varps.get_varbit(current), 15)
            self.assertEqual(varps.get_varbit(PREVIOUS_TAB), 2)
            self.assertEqual(varps.get_varbit(bank_transactions.VARBIT_WITHDRAW_NOTES), 1)
            self.assertEqual(bank_storage.current_tab(self.player), 0)
            if comp == POTION:
                self.assert_varp_packets(prev_parent, current_parent)
            else:
                self.assert_varp_packets(current_parent)
            self.click(comp, op)
            self.assertEqual(varps.get_varbit(current), 2)
            self.assert_varp_packets(current_parent)
        varps.set_varbit(current, 15)
        varps.set_varbit(PREVIOUS_TAB, 14)
        self.flush()
        self.click(POTION)
        self.assertEqual(varps.get_varbit(current), 0)
        self.assert_varp_packets(current_parent)

    def test_group_shortcut_gates_then_opens_real_group_storage_and_returns(self):
        self.click(POPUP_OUT, op=2)
        self.assertEqual(self.output, [])
        self.assertTrue(bank.is_bank_open(self.player))
        self.player.varps.set_varbit(group_storage.VARBIT_IRONMAN, 4)
        self.flush()
        self.click(POPUP_OUT, op=2)
        self.assertFalse(bank.is_bank_open(self.player))
        self.assertIn(group_storage.IFACE_SHARED_BANK, self.player.open_modal_ifaces)
        self.assertIn(group_storage.IFACE_SHARED_BANK_SIDE, self.player.open_modal_ifaces)
        self.click((group_storage.IFACE_SHARED_BANK, group_storage.COMP_GROUP_MAIN_BANK))
        self.assertTrue(bank.is_bank_open(self.player))
        self.assertEqual(self.bank[0], COINS)

    def test_potion_tab_plumbing_does_not_change_existing_transfers(self):
        self.seed([COINS, SHARK], [1], selected=1)
        self.player.varps.set_varbit(POTION_UNLOCKED, 1)
        self.flush()
        self.click(POPUP_OUT, 3)
        self.assertEqual(bank_storage.current_tab(self.player), 0)
        self.backpack[0] = (1323, 1)
        self.click(bank_item_ops.COMP_SIDE_ITEMS, op=2, sub=0)
        self.assertIsNone(self.backpack[0])
        self.assertEqual(self.bank[2], (1323, 1))
        self.click(GRID, op=2, sub=2)
        self.assertEqual(self.backpack[0], (1323, 1))
        self.assertIsNone(self.bank[2])
        self.assertEqual(self.player.varps.get_varbit(bank_storage.VARBIT_CURRENT_TAB), 15)
        self.assertEqual(bank_storage.tab_size(self.player, 1), 1)
