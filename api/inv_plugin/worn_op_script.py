from api.combat.combat_weapon.combat_equipment import BUTTON_OP_EXAMINE
from api.player_output.ui_api import if_close
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id


class WornOpScript(PluginScript):
    def startup(self, bus, server):
        from api.inv_plugin.combat_equipment_ops import handle_worn_click

        combat = server.combat_system
        equip_ctx = combat.equip_ctx

        for wearpos, (w_if, w_child) in combat.worn_slot_comps.items():
            def worn_click(session, op, slot=wearpos, **_):
                if op != BUTTON_OP_EXAMINE:
                    if_close(session, bus, from_overlay=True)
                handle_worn_click(equip_ctx, session, slot, op)

            on_if_button_id(bus, w_if, w_child, worn_click)
