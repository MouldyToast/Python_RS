"""Default worn-item button dispatch (OpenRune WornOpScript.kt)."""

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id


class WornOpScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from api.inv_plugin.combat_equipment_ops import handle_worn_click

        combat = server.combat_system
        equip_ctx = combat.equip_ctx

        # ── wornitems slots (387:x) — op1 Remove, op10 Examine ─────
        # OpenRune WornOpScript.kt: one onIfOverlayButton per wearpos
        # from enum equipment_tab_to_slots_map (our enum 2775, already
        # resolved into combat.worn_slot_comps).
        # Replaces: BUTTON_HANDLERS[comp] = worn_click loop
        for wearpos, (w_if, w_child) in combat.worn_slot_comps.items():
            def worn_click(session, op, sub=-1, _wp=wearpos,
                           _ctx=equip_ctx, **_):
                handle_worn_click(_ctx, session, _wp, op)
            on_if_button_id(bus, w_if, w_child, worn_click)
