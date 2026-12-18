import logging
from functools import partial

from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, if_open_main_modal, if_set_events
from api.script.script_dsl import on_inventory_button, on_modal_button, on_if_button_id, on_if_drag, on_op_loc_generic
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv, inv_send
from . import bank_item_ops, bank_reorder, bank_settings, bank_side_ops, bank_worn, slot_locks
from .bank_controls import _ALL, _DIALOG_TITLE, _OP_SLOTS, _ops

logger = logging.getLogger("rsprox.content.bank")


IFACE_DEPOSITBOX = refs.interfaces.bank_depositbox

COMP_BOX_INVENTORY = refs.components.bank_depositbox_inventory
BOX_MODAL = (IFACE_DEPOSITBOX,)
BOX_EVENTS = _ops(1, 2, 3, 4, 5, 6, 9, 10) | IfEvent.Depth1 | IfEvent.DragTarget

COMP_BOX_DEPOSIT_WORN = refs.components.bank_depositbox_deposit_worn.child
COMP_BOX_DEPOSIT_INV = refs.components.bank_depositbox_deposit_inv.child
COMP_BOX_DEPOSITWORN_TOGGLE = refs.components.bank_depositbox_depositworn_toggle.child
COMP_BOX_LOCK_MENU = refs.components.bank_depositbox_lock_menu.child
COMP_BOX_POPUP = refs.components.bank_depositbox_popup

COMP_BOX_QUANTITY = {
    refs.components.bank_depositbox_1.child: 0,
    refs.components.bank_depositbox_5.child: 1,
    refs.components.bank_depositbox_10.child: 4,
    refs.components.bank_depositbox_x.child: 3,
    refs.components.bank_depositbox_all.child: 2,
}
BOX_MODE_X = 3

COMP_BOX_WORN_SLOTS = {
    refs.components.bank_depositbox_slot0.child: 0,
    refs.components.bank_depositbox_slot1.child: 1,
    refs.components.bank_depositbox_slot2.child: 2,
    refs.components.bank_depositbox_slot3.child: 3,
    refs.components.bank_depositbox_slot4.child: 4,
    refs.components.bank_depositbox_slot5.child: 5,
    refs.components.bank_depositbox_slot7.child: 7,
    refs.components.bank_depositbox_slot9.child: 9,
    refs.components.bank_depositbox_slot10.child: 10,
    refs.components.bank_depositbox_slot12.child: 12,
    refs.components.bank_depositbox_slot13.child: 13,
}
COMP_BOX_QUIVER_AMMO = refs.components.bank_depositbox_extra_quiver_ammo.child

VARBIT_BOX_MODE = refs.varbits.depositbox_mode
VARP_BOX_REQUESTED = refs.varps.depositbox_requestedquantity

_BOX_FIXED = {2: 1, 3: 5, 4: 10}
BOX_OP_X = 5
BOX_OP_ALL = 6
BOX_OP_EXTRA = 9
BOX_OP_EXAMINE = 10

LOC_CATEGORY_DEPOSITBOX = "category_276"

COMP_BOX_SETTING_TOGGLES = {
    refs.components.bank_depositbox_depositworn_toggle.child: refs.varbits.depositbox_hidedepositworn,
}


def _box_leftclick_qty(session):
    mode = session.varps.get_varbit(VARBIT_BOX_MODE)
    if mode == 1:
        return 5
    if mode == 4:
        return 10
    if mode == 2:
        return _ALL
    if mode == BOX_MODE_X:
        return max(1, session.varps.get_varp(VARP_BOX_REQUESTED))
    return 1


def _box_prompted_deposit(session, server, slot, amount):
    amount = max(0, int(amount))
    session.varps.set_varp(VARP_BOX_REQUESTED, amount)
    if amount > 0:
        bank_item_ops.deposit(session, server, slot, amount)


def _on_box_grid_op(session, server, equip_ctx, op, sub):
    if op in (BOX_OP_EXTRA, BOX_OP_EXAMINE):
        return bank_item_ops.backpack_action(session, server, equip_ctx, op, sub)
    if op == BOX_OP_X:
        count_dialog(session, _DIALOG_TITLE, partial(_box_prompted_deposit, session, server, sub))
        return
    if op == BOX_OP_ALL:
        bank_item_ops.deposit(session, server, sub, _ALL)
        return
    if op == 1:
        bank_item_ops.deposit(session, server, sub, _box_leftclick_qty(session))
        return
    bank_item_ops.deposit(session, server, sub, _BOX_FIXED[op])


def open_deposit_box(session, server):
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)
    if_open_main_modal(session, IFACE_DEPOSITBOX)
    if_set_events(session, COMP_BOX_INVENTORY, 0, backpack.size - 1, BOX_EVENTS)
    bank_side_ops.refresh_side_ops(session, server)
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] deposit box opened "
                f"({bank.occupied_space()}/{bank.size} banked)")


def _on_deposit_box_loc(session, server, info):
    defn = info.get("defn") if info else None
    if defn is None or defn.category != LOC_CATEGORY_DEPOSITBOX:
        return
    open_deposit_box(session, server)


def register_handlers(bus, server, equip_ctx):
    for _op in _OP_SLOTS:
        on_op_loc_generic(bus, _op, "deposit",
                          lambda session, info=None, _s=server, **_:
                              _on_deposit_box_loc(session, _s, info))

    on_inventory_button(bus, COMP_BOX_INVENTORY, BOX_MODAL, _get_inv, BOX_EVENTS,
                        partial(_on_box_grid_op, server=server, equip_ctx=equip_ctx),
                        empty_slot=slot_locks.unlock_empty_slot, resync=bank_side_ops.resync_backpack)
    on_modal_button(bus, (IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_INV), BOX_MODAL,
                    lambda session, op: bank_item_ops.on_deposit_inventory(session, server))
    on_modal_button(bus, (IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_WORN), BOX_MODAL,
                    lambda session, op: bank_worn.on_deposit_worn(
                        session, server, equip_ctx, deposit_all=bank_item_ops.deposit_all))

    for child, mode in COMP_BOX_QUANTITY.items():
        on_modal_button(bus, (IFACE_DEPOSITBOX, child), BOX_MODAL,
                        lambda session, op, mode=mode: session.varps.set_varbit(VARBIT_BOX_MODE, mode))

    bank_worn.register_worn_slots(bus, BOX_MODAL, {**COMP_BOX_WORN_SLOTS, COMP_BOX_QUIVER_AMMO: 13},
                                 server, equip_ctx, bank_side_ops.refresh_side_ops)

    on_if_button_id(bus, IFACE_DEPOSITBOX, 32,
                    lambda session, op=1, **_:
                        logger.info(
                            f"[{session.username}] deposit box: "
                            f"'Empty containers' not implemented"))
    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_LOCK_MENU,
                    lambda session, op=1, **_:
                        slot_locks._on_locks_button(session, op, COMP_BOX_POPUP))

    on_if_drag(bus, "bank_depositbox:inventory",
               "bank_depositbox:inventory",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   bank_reorder.on_drag_side_grid(session, _s, sel_sub, tgt_sub, sel_obj,
                                                  refresh_side_ops=bank_side_ops.refresh_side_ops))

    for _child, _varbit in COMP_BOX_SETTING_TOGGLES.items():
        on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                        lambda session, op=1, _ch=_child,
                        _vb=_varbit, _s=server, **_:
                            bank_settings.on_setting_toggle(session, _s, _ch, _vb, op,
                                                           refresh_side_ops=bank_side_ops.refresh_side_ops))
