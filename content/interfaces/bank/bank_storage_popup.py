import logging

from api.bank.bank_storage import (TAB_ALL, TAB_LAST, TAB_POTIONSTORE,
                                   VARBIT_CURRENT_TAB)
from api.config import refs
from api.script.script_dsl import on_modal_button
from .bank_controls import BANK_MODAL
from . import group_storage

logger = logging.getLogger("rsprox.content.bank")
IFACE_BANKMAIN = refs.interfaces.bankmain

COMP_POPUP_OUT = refs.components.bankmain_popup_button_out.child
COMP_POPUP_IN = refs.components.bankmain_popup_button_in.child
COMP_POTIONSTORE_BUTTON = refs.components.bankmain_potionstore_button.child

OP_POPUP_GIM = 2
OP_POPUP_POTIONSTORE = 3

VARBIT_POPUP_TAB_OPEN = refs.varbits.bank_popuptab_open

VARBIT_POTIONSTORE_PREV_TAB = refs.varbits.potionstore_previous_tab
VARBIT_POTIONSTORE_UNLOCKED = refs.varbits.mm_potion_storage_unlocked


def _on_popup_tab_toggle(session, value, op):
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_POPUP_TAB_OPEN, value)


def _select_potionstore(session):
    current = session.varps.get_varbit(VARBIT_CURRENT_TAB)
    if current == TAB_POTIONSTORE:
        prev = session.varps.get_varbit(VARBIT_POTIONSTORE_PREV_TAB)
        session.varps.set_varbit(
            VARBIT_CURRENT_TAB,
            prev if TAB_ALL <= prev <= TAB_LAST else TAB_ALL)
        return
    session.varps.set_varbit(VARBIT_POTIONSTORE_PREV_TAB, current)
    session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_POTIONSTORE)


def _on_potionstore_button(session, op):
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_POTIONSTORE_UNLOCKED) != 1:
        logger.info(f"[{session.username}] bank: potion store click "
                    f"with mm_potion_storage_unlocked = 0")
        return
    _select_potionstore(session)


def _on_popup_out_op(session, server, op):
    if op == 1:
        _on_popup_tab_toggle(session, 1, op)
    elif op == OP_POPUP_GIM:
        group_storage._on_gim_storage(session, server, 1)
    elif op == OP_POPUP_POTIONSTORE:
        _on_potionstore_button(session, 1)
    else:
        logger.info(f"[{session.username}] bank: unhandled popup tab "
                    f"op {op}")


def register_popup_handlers(bus, server):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_POPUP_OUT), BANK_MODAL,
                    lambda session, op: _on_popup_out_op(session, server, op), ops=(1, 2, 3))
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_POPUP_IN), BANK_MODAL,
                    lambda session, op: _on_popup_tab_toggle(session, 0, op))


def register_potionstore_handler(bus):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_POTIONSTORE_BUTTON), BANK_MODAL, _on_potionstore_button)
