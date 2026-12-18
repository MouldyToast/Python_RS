from api.script.script_dsl import on_if_button_id, on_if_buttonx_id
from engine.events.event_bus import PluginScript


class WornOpScript(PluginScript):
    def startup(self, bus, server):
        from api.inv_plugin.combat_equipment_ops import handle_worn_click

        combat = server.combat_system
        for wearpos, (group, child) in combat.worn_slot_comps.items():
            def worn_click(session, op, sub=-1, slot=wearpos, interface=group, **event):
                if sub == -1 and session.ui.contains_overlay(interface):
                    handle_worn_click(combat.equip_ctx, session, slot, op, from_overlay=True, **event)
                return True

            on_if_button_id(bus, group, child, worn_click)
            on_if_buttonx_id(bus, group, child, worn_click)
            bus.subscribe("if_subop", (group << 16) | child, worn_click)
