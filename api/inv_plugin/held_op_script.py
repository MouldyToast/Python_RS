"""Default inventory button dispatch (OpenRune HeldOpScript.kt)."""

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id


class HeldOpScript(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from api.inv_plugin.combat_equipment_ops import handle_inventory_click

        combat = server.combat_system
        equip_ctx = combat.equip_ctx

        # ── inventory:items (149:0) click ──────────────────────────
        # OpenRune HeldOpScript.kt: onIfOverlayButton("component.inventory:items")
        # Replaces: BUTTON_HANDLERS[inv_comp] = inv_click (direct assign)
        # `op` is the SHIFTED client button op (rsmod HeldOpScript
        # toHeldOp mapping {2→iop1, 3→iop2, 4→iop3, 6→iop4, 7→iop5});
        # handle_inventory_click owns that translation.
        inv_if, inv_child = combat.inv_comp

        def inv_click(session, op, sub=-1, _ctx=equip_ctx, **_):
            handle_inventory_click(_ctx, session, op, sub)

        on_if_button_id(bus, inv_if, inv_child, inv_click)
