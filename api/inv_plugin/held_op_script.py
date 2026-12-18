from api.inv_plugin.combat_equipment_ops import inventory_blocked
from api.player_output.ui_api import clear_interaction, if_close, mes
from api.script.script_dsl import on_if_buttonx_id, on_if_drag_id
from engine.events.event_bus import EventBus, PluginScript
from engine.game.inv import _get_inv, inv_send


class HeldOpScript(PluginScript):
    def startup(self, bus, server):
        from api.inv_plugin.combat_equipment_ops import handle_inventory_click

        self.bus = bus
        combat = server.combat_system
        interface, child = combat.inv_comp
        packed = (interface << 16) | child

        def click(**event):
            handle_inventory_click(combat.equip_ctx, **event)
            return True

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
                or not _matches(inv, sel_sub, sel_obj) or not _matches(inv, tgt_sub, tgt_obj)):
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


def _matches(inv, slot, obj):
    return 0 <= slot < len(inv) and inv[slot] is not None and inv[slot][0] == obj


def move_inventory_item(session, sel_sub, sel_obj, tgt_sub, tgt_obj, **_):
    inv = _get_inv(session)
    if not 0 <= tgt_sub < len(inv) or not 0 <= sel_sub < len(inv) or sel_sub == tgt_sub:
        return
    target = inv[tgt_sub]
    target_matches = tgt_obj in (-1, 6512) if target is None else tgt_obj == target[0]
    if not inventory_blocked(session) and _matches(inv, sel_sub, sel_obj) and target_matches:
        inv[sel_sub], inv[tgt_sub] = target, inv[sel_sub]
    inv_send(session, inv, force_full=True)
