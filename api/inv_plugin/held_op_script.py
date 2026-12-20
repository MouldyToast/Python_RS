from api.config.refs import components
from api.inv_plugin.combat_equipment_ops import inventory_blocked
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_close, if_set_events, mes
from api.script.script_dsl import on_if_buttonx_id, on_if_drag_id, on_if_open_id
from engine.events.event_bus import EventBus, PluginScript
from engine.game.inv import _get_inv, inv_send
from engine.interact.interaction_state import clear_interaction


INVENTORY_EVENTS = (
    IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op6 | IfEvent.Op7 | IfEvent.Op10
    | IfEvent.TgtObj | IfEvent.TgtNpc | IfEvent.TgtLoc | IfEvent.TgtPlayer | IfEvent.TgtInv
    | IfEvent.TgtCom | IfEvent.Depth1 | IfEvent.DragTarget | IfEvent.Target
)


def _grant_inventory(session, send):
    if_set_events(session, components.inventory_items, 0, len(_get_inv(session)) - 1, INVENTORY_EVENTS, send=send)


class HeldOpScript(PluginScript):
    def startup(self, bus, server):
        from api.inv_plugin.combat_equipment_ops import handle_inventory_click

        self.bus = bus
        combat = server.combat_system
        interface, child = components.inventory_items
        packed = (interface << 16) | child

        def click(**event):
            handle_inventory_click(combat.equip_ctx, **event)
            return True

        on_if_open_id(bus, interface, _grant_inventory)
        on_if_buttonx_id(bus, interface, child, click)
        bus.subscribe("if_subop", packed, click)
        on_if_drag_id(bus, packed, packed, self.drag)
        bus.subscribe("if_button_t", EventBus.compose_key(packed, packed), self.use_item)

    def drag(self, session, **event):
        if_close(session, self.bus, from_overlay=True)
        move_inventory_item(session, **event)

    def use_item(self, session, sel_sub, sel_obj, tgt_sub, tgt_obj, **_):
        inv = _get_inv(session)
        if inventory_blocked(session):
            inv_send(session, inv, force_full=True)
            return
        if_close(session, self.bus, from_overlay=True)
        if (inventory_blocked(session) or sel_sub == tgt_sub
                or not inv.matches(sel_sub, sel_obj) or not inv.matches(tgt_sub, tgt_obj)):
            inv_send(session, inv, force_full=True)
            return
        clear_interaction(session)
        session.player_info_state.set_face_entity(-1)
        for first, source, second, target in ((sel_obj, sel_sub, tgt_obj, tgt_sub),
                                              (tgt_obj, tgt_sub, sel_obj, sel_sub)):
            if self.bus.publish("held_u", EventBus.compose_key(first, second), session=session,
                                first_obj=first, first_slot=source, second_obj=second, second_slot=target):
                return
        mes(session, "Nothing interesting happens.")


def move_inventory_item(session, sel_sub, tgt_sub, sel_obj, tgt_obj, **_):
    inv = _get_inv(session)
    if not 0 <= tgt_sub < len(inv) or not 0 <= sel_sub < len(inv) or sel_sub == tgt_sub:
        return
    if not inventory_blocked(session) and inv.matches_drag(
        sel_sub, tgt_sub, sel_obj, tgt_obj, allow_redraw=not getattr(session, "browser_client", False)
    ):
        inv.reorder(sel_sub, tgt_sub)
    inv_send(session, inv, force_full=True)
