"""Worn overlay handlers mapped by equipment_tab_to_slots_map."""
from functools import partial

from api.combat.combat_weapon.combat_equipment import (
    BUTTON_OP_EXAMINE, INV_WORN, WORN_CAPACITY, WORN_ENUM_ID,
)
from api.parsers.dumps_loader import DumpsLoader
from api.player.interact.worn_interactions import WornInteractions
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output import output, ui_api
from api.script.script_dsl import on_if_button_id
from engine.events.event_bus import EventBus
from engine.plugin.scripts.plugin_script import PluginScript


class WornOpScript(PluginScript):
    def __init__(self, event_bus: EventBus, interactions: WornInteractions,
                 protected_access: ProtectedAccessLauncher, definitions: DumpsLoader):
        self.event_bus = event_bus
        self.interactions = interactions
        self.protected_access = protected_access
        self.definitions = definitions

    def mapped_components(self):
        values = self.definitions.enums.get(WORN_ENUM_ID, {}).get("values", {})
        if not values:
            raise ValueError("Empty equipment_tab_to_slots_map")
        result = {}
        for key, name in values.items():
            slot = int(key)
            comp = self.definitions.component_ids.get(name)
            if not 0 <= slot < WORN_CAPACITY or not comp or slot in result or comp in result.values():
                raise ValueError(f"Invalid equipment mapping {key} -> {name}")
            result[slot] = comp
        return result

    def startup(self, context):
        for slot, (iface, child) in self.mapped_components().items():
            on_if_button_id(context.event_bus, iface, child, partial(self.op_worn_button, slot))
            context.event_bus.subscribe_keyed("if_overlay_subop", (iface << 16) | child,
                                        partial(self.op_worn_sub_op, slot))

    def op_worn_button(self, slot, session, op, **_):
        worn = session.worn
        if op == BUTTON_OP_EXAMINE:
            self.interactions.examine(session, worn, slot)
            return
        ui_api.if_close(session, self.event_bus)
        if not self.protected_access.launch(
                session, lambda access: self.interactions.interact(session, worn, slot, op)):
            output._send_inv(session, INV_WORN, worn)

    def op_worn_sub_op(self, slot, session, obj, op, subop, **_):
        item = session.worn[slot] if slot < len(session.worn) else None
        if item is None or (obj >= 0 and item[0] != obj):
            output._send_inv(session, INV_WORN, session.worn)
            return
        ui_api.if_close(session, self.event_bus)
        self.event_bus.publish("worn_subop", item[0],
                               session=session, wearpos=slot, obj_id=item[0], op=op, subop=subop)
