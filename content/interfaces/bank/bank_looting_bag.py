from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import display_modal_inventories, hide_modal_inventory, if_set_events
from api.script.script_dsl import modal_open, on_inventory_button, on_modal_button
from engine.game.inv import INV_BANK, INV_LOOTING_BAG, get_inv, inv_refresh, inv_send

from .bank_controls import BANK_MODAL, _OP_EXAMINE_SIDE, _examine, _ops
from .bank_side_view import VARBIT_VIEW_CONTAINER, VIEW_ITEMS, VIEW_LOOTING_BAG, set_view

IFACE_BANKSIDE = refs.interfaces.bankside

COMP_LOOTINGBAG_CONTAINER = refs.components.bankside_lootingbag_container.child
COMP_LOOTINGBAG_BANKALL = refs.components.bankside_lootingbag_bankall.child
COMP_LOOTINGBAG_DISMISS = refs.components.bankside_lootingbag_dismiss.child
COMP_LOOTINGBAG_ITEMS = refs.components.bankside_lootingbag_items

OBJ_LOOTING_BAG = 11941

_MASK_LOOTINGBAG_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 10)
                          | IfEvent.Depth1)


def open_view(session, obj_id):
    if not modal_open(session, BANK_MODAL):
        return
    bag = get_inv(session, INV_LOOTING_BAG)
    set_view(session, VIEW_LOOTING_BAG, obj_id)
    if_set_events(session, COMP_LOOTINGBAG_ITEMS, 0, bag.size - 1,
                  _MASK_LOOTINGBAG_ITEMS)
    display_modal_inventories(session, bag)


def on_dismiss(session, op):
    if session.varps.get_varbit(VARBIT_VIEW_CONTAINER) != VIEW_LOOTING_BAG:
        return
    hide_modal_inventory(session, INV_LOOTING_BAG)
    if_set_events(session, COMP_LOOTINGBAG_ITEMS, 0, get_inv(session, INV_LOOTING_BAG).size - 1, 0)
    set_view(session, VIEW_ITEMS)


def on_deposit(session, server, op, *, deposit_all):
    if op != 1:
        return
    bag = get_inv(session, INV_LOOTING_BAG)
    moved = deposit_all(session, server, bag)
    inv_send(session, bag)
    if moved:
        inv_refresh(session, get_inv(session, INV_BANK))


def register_handlers(bus, server, *, deposit_all):
    def deposit(session, op):
        if session.varps.get_varbit(VARBIT_VIEW_CONTAINER) != VIEW_LOOTING_BAG:
            return False
        on_deposit(session, server, op, deposit_all=deposit_all)

    def bag_item(session, op, sub):
        if session.varps.get_varbit(VARBIT_VIEW_CONTAINER) != VIEW_LOOTING_BAG or op != _OP_EXAMINE_SIDE:
            return False
        _examine(session, server, get_inv(session, INV_LOOTING_BAG), sub)

    on_modal_button(bus, (IFACE_BANKSIDE, COMP_LOOTINGBAG_BANKALL), BANK_MODAL, deposit)
    on_modal_button(bus, (IFACE_BANKSIDE, COMP_LOOTINGBAG_DISMISS), BANK_MODAL, on_dismiss)
    on_inventory_button(bus, COMP_LOOTINGBAG_ITEMS, BANK_MODAL,
                        lambda session: get_inv(session, INV_LOOTING_BAG), bag_item)
