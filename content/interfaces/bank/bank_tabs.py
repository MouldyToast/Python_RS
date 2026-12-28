from functools import partial

from api.bank import bank_storage
from api.bank.bank_storage import TAB_ALL, TAB_LAST, VARBIT_CURRENT_TAB
from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events, mes
from api.script.script_dsl import on_modal_button
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import BANK_MODAL, _ops

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_BANK_TABS = refs.components.bankmain_tabs
COMP_BANK_ITEMS = refs.components.bankmain_items

TAB_MAIN = 10
TAB_OTHER_FIRST = 11
TAB_OTHER_LAST = 19
EXT_TAB_OFFSET_FIRST = 19
EXT_TAB_OFFSET_LAST = 28
COMP_SEARCH = refs.components.bankmain_search.child

_MASK_TAB_MAIN = _ops(1, 7) | IfEvent.DragTarget
_MASK_TAB_OTHER = _ops(1, 6, 7) | IfEvent.Depth1 | IfEvent.DragTarget


def grant_events(session, bank):
    if_set_events(session, COMP_BANK_TABS,
                  TAB_MAIN, TAB_MAIN, _MASK_TAB_MAIN)
    if_set_events(session, COMP_BANK_TABS,
                  TAB_OTHER_FIRST, TAB_OTHER_LAST, _MASK_TAB_OTHER)

    if_set_events(session, COMP_BANK_ITEMS,
                  bank.size - 1 + EXT_TAB_OFFSET_FIRST,
                  bank.size - 1 + EXT_TAB_OFFSET_LAST,
                  IfEvent.DragTarget)


def _on_search_toggle(session, op):
    session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)


def _on_tab_op(session, server, op, sub):
    tab = sub - TAB_MAIN
    if not TAB_ALL <= tab <= TAB_LAST:
        return False

    bank = get_inv(session, INV_BANK)
    if op == 7:
        if not bank_storage.remove_tab_placeholders(session, server, bank, tab):
            mes(session, "You don't have any placeholders to release.")
            return
        inv_send(session, bank)
    elif tab != TAB_ALL and not bank_storage.tab_size(session, tab):
        if op == 1:
            mes(session, "To create a new tab, drag items from your bank onto this tab.")
        return False
    elif op == 6:
        bank_storage.collapse_tab(session, bank, tab)
        inv_send(session, bank)
    else:
        session.varps.set_varbit(VARBIT_CURRENT_TAB, tab)


def register_handlers(bus, server):
    on_modal_button(bus, COMP_BANK_TABS, BANK_MODAL, partial(_on_tab_op, server=server),
                    ops=(1, 6, 7), dynamic=True)


def register_search_handler(bus):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_SEARCH), BANK_MODAL, _on_search_toggle)
