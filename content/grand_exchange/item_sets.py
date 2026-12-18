from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_open_main_side_pair, if_set_events, mes
from api.script.script_dsl import on_if_buttonx_id, on_op_npc
from content.grand_exchange.ge_defs import GE_CLERKS, OP_SETS
from content.grand_exchange.item_sets_defs import (
    ENUM_1033_SIZE, IFACE_ITEM_SETS, IFACE_ITEM_SETS_SIDE, INDEX_TO_SET, ITEM_SETS,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_send


class ItemSetsPlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server
        for npc_id in GE_CLERKS:
            on_op_npc(bus, OP_SETS, npc_id, self.open_sets)
        on_if_buttonx_id(bus, IFACE_ITEM_SETS, 2, self.pack)
        on_if_buttonx_id(bus, IFACE_ITEM_SETS_SIDE, 0, self.unpack)

    def open_sets(self, session, **_):
        inv = _get_inv(session)
        if_open_main_side_pair(session, IFACE_ITEM_SETS, IFACE_ITEM_SETS_SIDE)
        events = IfEvent.Op1 | IfEvent.Op10
        if_set_events(session, (IFACE_ITEM_SETS, 2), 0, ENUM_1033_SIZE - 1, events)
        if_set_events(session, (IFACE_ITEM_SETS_SIDE, 0), 0, len(inv) - 1, events)
        inv_send(session, inv)

    def pack(self, session, op, sub, obj):
        if IFACE_ITEM_SETS not in (getattr(session, "open_modal_ifaces", None) or ()) or INDEX_TO_SET.get(sub) != obj:
            return True
        components = ITEM_SETS.get(obj)
        if not components:
            return True
        if op == 10:
            self.examine(session, obj)
        elif op == 1:
            costs = [(item, 1) for item in components]
            if not inv_exchange(session, self.server, costs, [(obj, 1)]):
                types = self.server.obj_types
                names = [types[item].name if item in types else f"item {item}" for item in components]
                mes(session, "<col=ff0000>" + ", ".join(names) + ".</col>")
        return True

    def unpack(self, session, op, sub, obj):
        inv = _get_inv(session)
        if (IFACE_ITEM_SETS_SIDE not in (getattr(session, "open_modal_ifaces", None) or ()) or not 0 <= sub < len(inv)
                or inv[sub] is None or inv[sub][0] != obj):
            return True
        if op == 10:
            self.examine(session, obj)
        elif op == 1:
            item = self.server.obj_types.get(obj)
            set_id = item.certlink if item and item.certtemplate != -1 and item.certlink > 0 else obj
            components = ITEM_SETS.get(set_id)
            if components:
                outputs = [(component, 1) for component in components]
                if not inv_exchange(session, self.server, [(obj, 1)], outputs, slot=sub):
                    mes(session, "Not enough space in your inventory.")
        return True

    def examine(self, session, obj):
        item = self.server.obj_types.get(obj)
        if item:
            mes(session, getattr(item, "examine", None) or item.name)
