from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.bank import bank_storage
from api.combat.combat_commons.types import CombatState
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.inv_plugin.combat_equipment_ops import EquipCtx
from api.player.player import Player
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import InterfaceState
from api.player_output.output import _flush_varps
from api.player_output.ui_api import count_dialog
from api.script import script_dsl
from content.interfaces.bank import bank, bank_controls, bank_item_ops, bank_side_ops
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_LOOTING_BAG, INV_WORN, _get_inv, get_inv
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.process.player_input_process import PlayerInputProcess
from net import client_encoders
from net.protocol_defs_r243 import ClientProt
from tests.fixtures import item_definitions, loaded_dumps


class BankTestCase(TestCase):
    capacity = 62

    def setUp(self):
        self.loader = loaded_dumps()
        self.store = VarbitStore()
        self.store.defs.update(self.loader.varbit_defs)
        self.store.varp_names = self.loader.varp_ids
        self.store.varbit_names = self.loader.varbit_ids
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        script_dsl.init_resolver(self.loader, None)
        self.bus = EventBus()
        self.input = SimpleNamespace(bus=self.bus, dumps_loader=self.loader)
        self.server = SimpleNamespace(entity_defs=item_definitions(), bus=self.bus, combat_system=None)
        self.player, self.output = self.new_player("BankTester")
        self.bank = get_inv(self.player, INV_BANK)
        self.backpack = _get_inv(self.player)
        self.worn = get_inv(self.player, INV_WORN)

    def new_player(self, name):
        player = Player(username=name, varps=PlayerVarps(self.store))
        player.bank_capacity = self.capacity
        player.ui = InterfaceState()
        player.current_toplevel = 161
        output = []
        player.packet_writer = Mock()
        player.packet_writer.send_raw.side_effect = (
            lambda prot, payload, context: output.append((prot, bytes(payload))) or b""
        )
        player.writer = Mock()
        return player, output

    def start_count(self, callback):
        count_dialog(self.player, "How many?", callback)
        self.output.clear()
        return self.player.pending_input

    def open(self):
        bank.open_bank(self.player, self.server)
        _flush_varps(self.player)

    def click(self, component, op=1, sub=-1, player=None):
        player = player or self.player
        packed = (component[0] << 16) | component[1]
        obj = None
        if self.bus.contains("if_buttonx", packed) and component[0] in (12, 15, 192):
            source = {(12, 12): self.bank, (12, 55): self.bank, (15, 11): get_inv(player, INV_LOOTING_BAG)}.get(
                component, _get_inv(player))
            obj = clicked_item(source, sub - 1 if component == (12, 55) else sub)
        else:
            self.assertTrue(self.bus.contains("if_button", packed))
        PlayerInputProcess._handle_if_button(self.input, player, *component, op, sub, obj)


def clicked_item(inventory, slot):
    entry = inventory[slot] if 0 <= slot < len(inventory) else None
    return entry[0] if entry else 6512


class BankPacketTestCase(BankTestCase):
    def setUp(self):
        super().setUp()
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda _: False), self.bus, None, None)

    def packet(self, encoded):
        (opcode, _), payload = encoded
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def button(self, component, op, slot=-1, item=-1):
        self.packet(client_encoders.if_buttonx(component[0] << 16 | component[1], op, slot, item))

    def reply(self, amount):
        self.inputs._handle_client_packet(self.player, ClientProt.RESUME_P_COUNTDIALOG[0],
                                          amount.to_bytes(4, signed=True))


class BankGridTestCase(BankTestCase):
    def setUp(self):
        super().setUp()
        bank.BankOpenScript().startup(self.bus, self.server)

    def seed(self, entries, sizes, selected=0, capacity=62):
        self.bank[:] = entries + [None] * (self.bank.size - len(entries))
        for tab in range(1, 10):
            bank_storage.set_tab_size(self.player, tab, sizes[tab - 1] if tab <= len(sizes) else 0)
        self.player.bank_capacity = capacity
        self.player.varps.set_varbit(bank_storage.VARBIT_CURRENT_TAB, selected)
        self.open()
        self.open_output = list(self.output)
        self.output.clear()


class BankEquipmentFixture(BankTestCase):
    def setUp(self):
        super().setUp()
        defs = SimpleNamespace(**vars(item_definitions()), get_examine=lambda kind, obj: f"Examine {obj}")
        self.server.entity_defs = defs
        self.ctx = EquipCtx(EquipmentDefs(defs), self.server, None, None, None)
        self.server.combat_system = SimpleNamespace(equip_ctx=self.ctx)
        self.changes = []
        self.bus.subscribe_unbound("wearpos_change", lambda **_: self.changes.append("changed"))
        bank.BankOpenScript().startup(self.bus, self.server)
        self.player.player_info_state = SimpleNamespace()
        self.player.combat = CombatState()


class BankEventTestCase(BankTestCase):
    capacity = bank_storage.BANK_DEFAULT_CAPACITY

    def setUp(self):
        super().setUp()
        self.equip_ctx = object()
        self.server.combat_system = SimpleNamespace(equip_ctx=self.equip_ctx)
        self.effects = Mock()
        self.enterContext(patch.multiple(
            bank_item_ops, inv_send=self.effects.send, mes=self.effects.message,
        ))
        self.enterContext(patch.multiple(
            bank_side_ops, refresh_side_ops=self.effects.refresh, inv_send=self.effects.send,
        ))
        self.enterContext(patch.object(bank_controls, "mes", self.effects.message))
