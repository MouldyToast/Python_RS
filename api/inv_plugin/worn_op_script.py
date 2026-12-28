from api.script.script_dsl import modal_open, on_if_button_id, on_if_buttonx_id
from engine.events.event_bus import PluginScript


def register_worn_slots(bus, ctx, slots, *, modal=None):
    from api.inv_plugin.combat_equipment_ops import handle_worn_click

    for wearpos, (group, child) in slots.items():
        def worn_click(session, op, sub=-1, slot=wearpos, interface=group, **event):
            if sub != -1 or not getattr(session, "logged_in", True):
                return True
            if modal is None:
                if not session.ui.contains_overlay(interface):
                    return True
            elif not modal_open(session, modal):
                return True
            handle_worn_click(ctx, session, slot, op, from_overlay=modal is None, **event)
            return True

        on_if_button_id(bus, group, child, worn_click)
        on_if_buttonx_id(bus, group, child, worn_click)
        bus.subscribe("if_subop", (group << 16) | child, worn_click)


class WornOpScript(PluginScript):
    def startup(self, bus, server):
        combat = server.combat_system
        register_worn_slots(bus, combat.equip_ctx, combat.worn_slot_comps)
