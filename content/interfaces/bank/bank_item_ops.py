from functools import partial

from api.bank import bank_item_forms, bank_storage, bank_transactions
from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, if_set_events, mes
from api.script.script_dsl import on_inventory_button, on_modal_button
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_send

from . import bank_fillers, bank_side_ops, slot_locks
from .bank_controls import (
    BANK_MODAL, VARBIT_REQUESTED_QUANTITY,
    _ALL, _DIALOG_TITLE, _OP_EXAMINE_SIDE, _WITHDRAW_FIXED, _examine,
    _last_x_qty, _leftclick_qty, _ops,
)

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

COMP_BANK_ITEMS = refs.components.bankmain_items
COMP_SIDE_ITEMS = refs.components.bankside_items

COMP_DEPOSIT_INV = refs.components.bankmain_depositinv.child

_MASK_BANK_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
                    | IfEvent.Depth2 | IfEvent.DragTarget)

_MASK_SIDE_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
                    | IfEvent.Depth1 | IfEvent.DragTarget)


def grant_events(session, bank, backpack):
    if_set_events(session, COMP_BANK_ITEMS,
                  0, bank.size - 1, _MASK_BANK_ITEMS)
    if_set_events(session, COMP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_SIDE_ITEMS)


def _send_transfer_feedback(session, server, result, source):
    for message in result.messages:
        mes(session, message)
    if result.resync_source:
        inv_send(session, source)
    elif result.refresh_both:
        inv_send(session, result.backpack)
        inv_send(session, result.bank)
        bank_side_ops.refresh_side_ops(session, server)


def deposit(session, server, slot, count):
    result = bank_transactions.deposit(session, server, slot, count)
    _send_transfer_feedback(session, server, result, result.backpack)


def deposit_all(session, server, from_inv):
    moved, error = bank_transactions.deposit_all(session, server, from_inv)
    if error is not None:
        mes(session, error)
    return moved


def on_deposit_inventory(session, server):
    backpack = _get_inv(session)
    if not deposit_all(session, server, backpack):
        return
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_BANK))
    bank_side_ops.refresh_side_ops(session, server)


_DEPOSIT_FIXED = {3: 1, 4: 5, 5: 10, 8: _ALL}


def _prompt_transfer(session, server, slot, transfer):
    def submit(amount):
        session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
        if amount > 0:
            transfer(session, server, slot, amount)

    count_dialog(session, _DIALOG_TITLE, submit)


def backpack_action(session, server, equip_ctx, op, sub):
    if op == 9:
        return bank_side_ops.on_side_extra_op(session, server, equip_ctx, sub)
    if slot_locks._locking_active(session):
        slot_locks._toggle_slot_lock(session, sub)
    else:
        _examine(session, server, _get_inv(session), sub)


def on_side_op(session, server, equip_ctx, op, sub):
    if op in (9, _OP_EXAMINE_SIDE):
        return backpack_action(session, server, equip_ctx, op, sub)
    if op == 2:
        deposit(session, server, sub, _leftclick_qty(session))
        return
    if op == 6:
        deposit(session, server, sub, _last_x_qty(session))
        return
    if op == 7:
        _prompt_transfer(session, server, sub, deposit)
        return
    count = _DEPOSIT_FIXED.get(op)
    if count is None:
        return False
    deposit(session, server, sub, count)


def withdraw(session, server, slot, count, placehold=False):
    result = bank_transactions.withdraw(session, server, slot, count, placehold)
    _send_transfer_feedback(session, server, result, result.bank)


OP_PLACEHOLDER_BANK = 10

OP_EXAMINE_BANK = 11
OP_CONFIGURE_CHARGES = 9
BANK_ITEM_OP_EVENT = "bank:item-op"


def on_main_op(session, server, op, sub):
    bank = get_inv(session, INV_BANK)

    if op == OP_EXAMINE_BANK:
        _examine(session, server, bank, sub)
        return

    entry = bank[sub]
    if bank_item_forms.is_placeholder(server, entry[0]):
        if op != 8:
            return False
        bank[sub] = None
        bank_storage.bank_slot_freed(session, bank, sub)
        inv_send(session, bank)
        return

    if bank_fillers._is_filler(entry[0]):
        if op not in (7, 8):
            return False
        bank_fillers.on_item_op(session, server, bank, op, sub)
        return

    bus = getattr(server, "bus", None)
    if bus is not None and bus.publish(
            BANK_ITEM_OP_EVENT, EventBus.compose_key(entry[0], op),
            session=session, bank=bank, slot=sub, item=entry):
        return

    held = entry[1]

    if op == 6:
        _prompt_transfer(session, server, sub, withdraw)
        return

    if op == 1:
        count = _leftclick_qty(session)
    elif op == 5:
        count = _last_x_qty(session)
    elif op == 7:
        count = held
    elif op == 8:
        count = held - 1
    elif op == OP_PLACEHOLDER_BANK:
        withdraw(session, server, sub, held, placehold=True)
        return
    else:
        count = _WITHDRAW_FIXED.get(op)

    if count is None:
        return False
    withdraw(session, server, sub, count)


def register_grid_handlers(bus, server, equip_ctx):
    on_inventory_button(bus, COMP_SIDE_ITEMS, BANK_MODAL, _get_inv, _MASK_SIDE_ITEMS,
                        partial(on_side_op, server=server, equip_ctx=equip_ctx),
                        empty_slot=slot_locks.unlock_empty_slot, resync=bank_side_ops.resync_backpack)
    on_inventory_button(bus, COMP_BANK_ITEMS, BANK_MODAL, partial(get_inv, inv_id=INV_BANK),
                        _MASK_BANK_ITEMS, partial(on_main_op, server=server),
                        resync=lambda session, bank, op, slot: inv_send(session, bank))


def register_deposit_handler(bus, server):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_DEPOSIT_INV), BANK_MODAL,
                    lambda session, op: on_deposit_inventory(session, server))
