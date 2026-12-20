from functools import partial

from api.combat.combat_commons import COMBAT_ACTIVECOMBAT_DELAY
from api.config.refs import components, interfaces
from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts, handle_equip_side_click, inventory_blocked
from api.inv_plugin.held_op_script import move_inventory_item
from api.inv_plugin.worn_op_script import register_worn_slots
from api.player.actions import stop_action
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import (
    if_close, if_open_main_modal, if_open_main_side_pair,
    if_set_events, if_set_text, interface_inv_init, mes,
)
from api.script.script_dsl import (
    modal_open, on_inventory_button, on_modal_drag, on_overlay_button, on_wearpos_change,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_INVENTORY, _get_inv, inv_send

SIDE = components.equipment_side_items
STATS = (interfaces.equipment, interfaces.equipment_side)
GUIDE_PRICES = (interfaces.ge_pricechecker, interfaces.ge_pricechecker_side)
SIDE_EVENTS = IfEvent.Op1 | IfEvent.Op10 | IfEvent.Depth1 | IfEvent.DragTarget


def refresh_bonuses(ctx, session, wearpos=None):
    if modal_open(session, STATS):
        for component, text in equipment_bonus_texts(ctx, session).items():
            if_set_text(session, component, text)


def resync_backpack(session, source, op, sub):
    inv_send(session, source, force_full=True)


class EquipmentTabPlugin(PluginScript):
    def startup(self, bus, server):
        combat = server.combat_system
        ctx = combat.equip_ctx

        def open_stats(session):
            if inventory_blocked(session):
                return
            stop_action(session, bus, reset_animation=True)
            if inventory_blocked(session):
                return
            backpack = _get_inv(session)
            if_open_main_side_pair(session, *STATS)
            interface_inv_init(session, SIDE, INV_INVENTORY, columns=4, rows=7, options=("Equip",), drag_type=1)
            if_set_events(session, SIDE, 0, backpack.size - 1, SIDE_EVENTS)
            inv_send(session, backpack, force_full=True)
            refresh_bonuses(ctx, session)

        def open_prices(session):
            if not inventory_blocked(session):
                if_close(session, bus, from_overlay=True)
                if_open_main_side_pair(session, *GUIDE_PRICES)

        def open_deathkeep(session):
            if inventory_blocked(session):
                return
            last = session.combat.last_combat
            if last > 0 and last + COMBAT_ACTIVECOMBAT_DELAY >= server.tick:
                mes(session, "You cannot view items kept on death while in combat.")
                return
            stop_action(session, bus)
            if not inventory_blocked(session):
                if_open_main_modal(session, interfaces.deathkeep)

        on_overlay_button(bus, components.wornitems_equipment, open_stats)
        on_overlay_button(bus, components.wornitems_pricechecker, open_prices)
        on_overlay_button(bus, components.wornitems_deathkeep, open_deathkeep)
        register_worn_slots(bus, ctx, combat.equipment_slot_comps, modal=STATS)
        on_inventory_button(bus, SIDE, STATS, _get_inv, partial(handle_equip_side_click, ctx), resync=resync_backpack)
        on_modal_drag(bus, SIDE, SIDE, STATS, move_inventory_item)
        on_wearpos_change(bus, partial(refresh_bonuses, ctx))
