"""Revision-243 bank worn panel and shared deposit-box equipment entry points."""
from engine.plugin.scripts.script_context import script_context
from functools import partial
from api.player.interact.worn_interactions import WornInteractions
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bank import bank_storage, bank_transactions
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.config import refs
from api.inv_plugin.combat_equipment_ops import EquipCtx, equipment_bonus_texts, unequip
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import InterfaceState
from api.player_output.output import _flush_varps
from api.script import script_dsl
from content.interfaces.bank import bank, deposit_box
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv
from engine.game.item import item_stack
from engine.game.varbits import PlayerVarps, VarbitStore
from api.game_process.player.player_input_process import PlayerInputProcess
from net.interface_output import set_text
from net.social_codecs import game_message

SWORD = (1323, 1)
OTHER_SWORD = (1277, 1)
COINS = (995, 1)
SHARK = (385, 1)
SIDE = (15, 4)
WEAPON = (12, 71)
QUIVER = (12, 119)
BULK = (12, 49)


class BankEquipmentFixture:
    """Revision-243 real input/output fixture shared with bankside tests."""
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.loader = DumpsLoader(root).load()
        objs = _parse_config_dump(root / "config/dump.obj")
        cls.defs = SimpleNamespace(objs=objs, objs_by_sym={
            obj.sym_name: obj for obj in objs.values() if obj.sym_name},
            get_examine=lambda kind, obj: f"Examine {obj}")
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
        self.server = SimpleNamespace(entity_defs=self.defs, bus=self.bus)
        self.ctx = EquipCtx(EquipmentDefs(self.defs), self.server, None, None, None)
        self.server.combat_system = SimpleNamespace(equip_ctx=self.ctx)
        self.server.worn_interactions = WornInteractions(self.bus, self.ctx.equipment, partial(unequip, self.ctx))
        self.changes = []
        self.bus.subscribe_unbound("wearpos_change", lambda **_: self.changes.append("changed"))
        bank.BankOpenScript().startup(script_context(self.bus), self.server)
        self.input = SimpleNamespace(bus=self.bus, dumps_loader=self.loader)
        self.player = Player(username="BankWornTester", varps=PlayerVarps(self.store))
        self.player.bank_capacity = 62
        self.player.ui = InterfaceState()
        self.player.current_toplevel = 161
        self.player.player_info_state = SimpleNamespace()
        self.output = []
        self.player.packet_writer = Mock()
        self.player.packet_writer.send_raw.side_effect = (
            lambda prot, payload, context: self.output.append((prot, bytes(payload))) or b"")
        self.player.writer = Mock()
        self.bank = get_inv(self.player, INV_BANK)
        self.backpack = _get_inv(self.player)
        self.worn = get_inv(self.player, INV_WORN)

    def open(self):
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)

    def click(self, component, op=1, sub=-1):
        self.assertTrue(self.bus.keyed.contains("if_button", (component[0] << 16) | component[1]))
        PlayerInputProcess._handle_if_button(self.input, self.player, *component, op, sub)


class BankWornTests(BankEquipmentFixture, unittest.TestCase):
    def bonus_packet(self):
        # Retain the existing source-to-destination mapping, including
        # the equipment interface's historical range/magic defence mapping.
        texts = equipment_bonus_texts(self.ctx, self.player)
        return set_text(*refs.components.bankmain_stabatt,
                        texts[refs.components.equipment_stabatt])

    def test_open_sends_bonuses_without_worn_toggle_handler(self):
        self.worn[3] = SWORD
        self.open()
        self.assertIn(self.bonus_packet(), self.output)
        self.assertFalse(self.bus.keyed.contains("if_button", (12 << 16) | 107))
        text_packets = [packet for packet in self.output if packet[0] == set_text(12, 0, "")[0]]
        self.assertEqual(len(text_packets), 19)  # capacity plus 18 bonuses

    def test_worn_side_equips_and_removes_through_real_equipment_api(self):
        self.worn[3] = OTHER_SWORD
        self.backpack[4] = SWORD
        self.open()
        self.output.clear()
        self.player.varps.set_varp(301, 1)
        self.click(SIDE, 1, 4)
        self.assertEqual((self.worn[3], self.backpack[4]), (SWORD, OTHER_SWORD))
        self.assertEqual(self.player.player_info_state.worn_objs[3], SWORD[0])
        self.assertEqual(self.player.varps.get_varp(301), 0)
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)
        self.assertTrue(bank.is_bank_open(self.player))
        self.output.clear()
        self.click(WEAPON, 1)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.backpack[0], SWORD)
        self.assertIsNone(self.player.player_info_state.worn_objs[3])
        self.assertEqual(self.changes, ["changed", "changed"])
        self.assertIn(self.bonus_packet(), self.output)

    def test_worn_and_backpack_examine_do_not_refresh_bonuses(self):
        self.worn[3] = SWORD
        self.backpack[0] = OTHER_SWORD
        self.open()
        self.output.clear()
        self.click(WEAPON, 10)
        self.assertEqual(self.output, [game_message("Examine 1323")])
        self.output.clear()
        self.click(SIDE, 10, 0)
        self.assertEqual(self.output, [game_message("A razor sharp shortsword.")])
        self.assertEqual(self.changes, [])

    def test_single_worn_deposit_preserves_metadata_and_ignores_backpack_lock(self):
        charged = item_stack(SWORD[0], 1, {"charges": 17})
        self.worn[3] = charged
        self.player.varps.set_varp(bank_transactions.VARP_BANK_LOCKED_SLOTS, 1 << 3)
        self.open()
        self.output.clear()
        self.click(WEAPON, 2)
        self.assertIs(self.bank[0], charged)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)

    def test_extra_quiver_button_keeps_existing_ammo_slot_mapping(self):
        self.worn[13] = (882, 17)
        self.open()
        self.click(QUIVER, 2)
        self.assertEqual(self.bank[0], (882, 17))
        self.assertIsNone(self.worn[13])
        self.assertEqual(self.changes, ["changed"])

    def test_worn_side_deposit_and_bulk_deposit_preserve_refresh_rules(self):
        self.backpack[3] = SHARK
        self.worn[3] = SWORD
        self.open()
        self.output.clear()
        self.click(SIDE, 9, 3)
        self.assertEqual(self.bank[0], SHARK)
        self.assertIsNone(self.backpack[3])
        self.assertEqual(self.changes, [])
        self.assertIn(self.bonus_packet(), self.output)
        self.output.clear()
        self.click(BULK)
        self.assertEqual(self.bank[1], SWORD)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        # Bulk worn deposit historically updates equipment but does not
        # refresh the bank bonus texts. Do not change that in a move.
        self.assertNotIn(self.bonus_packet(), self.output)

    def test_full_bank_and_full_backpack_keep_worn_item(self):
        self.worn[3] = SWORD
        self.bank[0] = COINS
        self.player.bank_capacity = 1
        self.backpack[:] = [SHARK] * self.backpack.size
        self.open()
        self.output.clear()
        self.click(WEAPON, 2)
        self.assertEqual(self.worn[3], SWORD)
        self.assertEqual(self.output, [game_message("You don't have enough space in your bank account.")])
        self.output.clear()
        self.click(WEAPON, 1)
        self.assertEqual(self.worn[3], SWORD)
        self.assertEqual(self.changes, [])
        self.assertIn(self.bonus_packet(), self.output)

    def test_deposit_box_single_and_bulk_use_same_real_equipment_updates(self):
        self.worn[3] = SWORD
        self.worn[13] = (882, 17)
        deposit_box.open_deposit_box(self.player, self.server, bank._deposit_box_actions())
        self.output.clear()
        child = next(child for child, slot in deposit_box.COMP_BOX_WORN_SLOTS.items() if slot == 3)
        self.click((192, child), 2)
        self.assertEqual(self.bank[0], SWORD)
        self.assertIsNone(self.worn[3])
        self.assertEqual(self.changes, ["changed"])
        self.assertIn(self.bonus_packet(), self.output)
        self.click((192, deposit_box.COMP_BOX_DEPOSIT_WORN))
        self.assertEqual(self.bank[1], (882, 17))
        self.assertTrue(self.worn.is_empty())
        self.assertEqual(self.changes, ["changed", "changed"])


if __name__ == "__main__":
    unittest.main()
