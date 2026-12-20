from functools import partial

from api.config import refs
from api.bank.bank_storage import MAX_STACK_SIZE, clear_bank_slots
from api.bank.bank_transactions import VARBIT_WITHDRAW_NOTES
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import confirm_overlay, count_dialog, mes, meslayer_close
from api.script.script_dsl import on_modal_button
from engine.game.inv import INV_BANK, get_inv, inv_send


VARBIT_INSERT_MODE = refs.varbits.bank_insertmode

VARBIT_QUANTITY_TYPE = refs.varbits.bank_quantity_type
VARBIT_REQUESTED_QUANTITY = refs.varbits.bank_requestedquantity

_QTY_BY_MODE = {0: 1, 1: 5, 2: 10}

_ALL = MAX_STACK_SIZE

_OP_SLOTS = (1, 2, 3, 4, 5)


def _leftclick_qty(session):
    mode = session.varps.get_varbit(VARBIT_QUANTITY_TYPE)
    if mode == 3:
        return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))
    if mode == 4:
        return _ALL
    return _QTY_BY_MODE.get(mode, 1)


def _last_x_qty(session):
    return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


QUANTITY_MODE_X = 3

_DIALOG_TITLE = "Enter amount:"


def _set_custom_quantity(session, amount):
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    session.varps.set_varbit(VARBIT_QUANTITY_TYPE,
                             0 if amount == 0 else QUANTITY_MODE_X)


def _on_quantity_button(session, mode, op):
    if mode != QUANTITY_MODE_X:
        session.varps.set_varbit(VARBIT_QUANTITY_TYPE, mode)
        return
    if op == 2:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session: _set_custom_quantity(_s, n))
        return
    _set_custom_quantity(
        session, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


def _on_note_toggle(session):
    current = session.varps.get_varbit(VARBIT_WITHDRAW_NOTES)
    session.varps.set_varbit(VARBIT_WITHDRAW_NOTES, 0 if current else 1)


def _on_swap_insert_toggle(session, op):
    if op != 1:
        return
    current = session.varps.get_varbit(VARBIT_INSERT_MODE)
    session.varps.set_varbit(VARBIT_INSERT_MODE, 0 if current else 1)


def _examine(session, server, inv, slot):
    entry = inv[slot] if 0 <= slot < inv.size else None
    if entry is None:
        return
    defs = getattr(server, "entity_defs", None)
    defn = defs.objs.get(entry[0]) if defs is not None else None
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


_WITHDRAW_FIXED = {2: 1, 3: 5, 4: 10}
_OP_EXAMINE_SIDE = 10

MESLAYER_MODE_OBJSEARCH = 11
close_search = partial(meslayer_close, mode=MESLAYER_MODE_OBJSEARCH)


def _ops(*nums):
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


IFACE_BANKMAIN = refs.interfaces.bankmain
BANK_MODAL = (IFACE_BANKMAIN, refs.interfaces.bankside)
COMP_NOTE = refs.components.bankmain_note.child

COMP_SWAP_INSERT = refs.components.bankmain_swap_insert.child

COMP_QUANTITY = {
    refs.components.bankmain_quantity1.child: 0,
    refs.components.bankmain_quantity5.child: 1,
    refs.components.bankmain_quantity10.child: 2,
    refs.components.bankmain_quantityx.child: 3,
    refs.components.bankmain_quantityall.child: 4,
}
COMP_QUANTITY_X = refs.components.bankmain_quantityx.child


def confirm_bank_removal(session, matches, title, text, confirm, *, trim_tabs):
    bank = get_inv(session, INV_BANK)

    def targets():
        return {slot: item for slot, item in enumerate(bank) if item and matches(item[0])}

    selected = targets()
    if not selected:
        return False

    def remove():
        if session.invs.get(INV_BANK) is bank and targets() == selected:
            clear_bank_slots(session, bank, selected, trim_tabs=trim_tabs)
            inv_send(session, bank)

    confirm_overlay(session, refs.components.bankmain_popup, title, text,
                    "<col=ff0000>Cancel</col>", confirm, remove)


def register_quantities(bus, modal, buttons):
    for child, mode in buttons.items():
        on_modal_button(bus, (modal[0], child), modal,
                        lambda session, op, mode=mode: _on_quantity_button(session, mode, op),
                        ops=(1, 2) if mode == QUANTITY_MODE_X else (1,))


def register_handlers(bus):
    register_quantities(bus, BANK_MODAL, COMP_QUANTITY)
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_NOTE), BANK_MODAL,
                    lambda session, op: _on_note_toggle(session))


def register_swap_handler(bus):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_SWAP_INSERT), BANK_MODAL, _on_swap_insert_toggle)
