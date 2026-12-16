"""Inventory overlay buttons and drag operations."""
from api.combat.combat_weapon.combat_equipment import BUTTON_OP_EXAMINE, BUTTON_OP_TO_HELD_OP
from api.config.refs import components
from api.player.interact.held_interactions import HeldInteractions
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output import output, ui_api
from api.script.script_dsl import on_if_button_id, on_if_drag_id
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, _get_inv
from engine.plugin.scripts.plugin_script import PluginScript


class HeldOpScript(PluginScript):
    def __init__(self, event_bus: EventBus, interactions: HeldInteractions,
                 protected_access: ProtectedAccessLauncher):
        self.event_bus = event_bus
        self.interactions = interactions
        self.protected_access = protected_access

    def startup(self, context):
        iface, child = components.inventory_items
        packed = (iface << 16) | child
        on_if_button_id(context.event_bus, iface, child, self.op_held_button)
        on_if_drag_id(context.event_bus, packed, packed, self.drag_held_button)

    def op_held_button(self, session, op, sub=-1, **_):
        inv = _get_inv(session)
        if not 0 <= sub < len(inv) or inv[sub] is None:
            return
        if op == BUTTON_OP_EXAMINE:
            self.interactions.examine(session, inv, sub)
            return
        held_op = BUTTON_OP_TO_HELD_OP.get(op)
        if held_op is None:
            return
        expected = inv[sub]
        ui_api.if_close(session, self.event_bus)

        def interact(access):
            ui_api.clear_pending_action(session, self.event_bus, close_interfaces=False)
            if inv[sub] != expected:
                output._send_inv(session, INV_INVENTORY, inv)
                return
            self.interactions.interact(session, inv, sub, held_op)

        if not self.protected_access.launch(session, interact):
            output._send_inv(session, INV_INVENTORY, inv)

    def drag_held_button(self, session, sel_sub, tgt_sub, sel_obj, tgt_obj, **_):
        inv = _get_inv(session)
        if not (0 <= sel_sub < len(inv) and 0 <= tgt_sub < len(inv)) or sel_sub == tgt_sub:
            return
        ui_api.if_close(session, self.event_bus)

        def move(access):
            source, target = inv[sel_sub], inv[tgt_sub]
            matches = tgt_obj == target[0] if target is not None else tgt_obj in (-1, 6512)
            if source is not None and source[0] == sel_obj and matches:
                inv[sel_sub], inv[tgt_sub] = target, source

        self.protected_access.launch(session, move)
        output._send_inv(session, INV_INVENTORY, inv)
