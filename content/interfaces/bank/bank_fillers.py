from api.bank import bank_storage
from api.bank.bank_storage import TAB_ALL
from api.config import refs
from api.player_output.ui_api import confirm_overlay, count_dialog, mes
from api.script.script_dsl import on_modal_button
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import BANK_MODAL, _ALL, _DIALOG_TITLE

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_POPUP = refs.components.bankmain_popup

OBJ_BANK_FILLER = 20594

VARBIT_FILLER_MODE = refs.varbits.bank_fillermode

COMP_FILLER_MODES = {
    refs.components.bankmain_bank_filler_1.child: 1,
    refs.components.bankmain_bank_filler_10.child: 2,
    refs.components.bankmain_bank_filler_50.child: 3,
    refs.components.bankmain_bank_filler_x.child: 4,
    refs.components.bankmain_bank_filler_all.child: 0,
}
COMP_FILLER_CONFIRM = refs.components.bankmain_bank_filler_confirm.child

FILLER_MODE_X = 4
_FILLER_COUNTS = {1: 1, 2: 10, 3: 50}

OP_FILLER_REMOVE_ONE = 7
OP_FILLER_REMOVE_ALL = 8


def _is_filler(obj_id):
    return obj_id == OBJ_BANK_FILLER


def _add_fillers(session, server, count):
    bank = get_inv(session, INV_BANK)
    capacity = bank_storage.bank_capacity(session)
    free = capacity - bank.occupied_space()
    if free <= 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return

    count = min(free, max(0, int(count)))
    if count == 0:
        return

    start, _end = bank_storage.tab_range(session, bank, TAB_ALL)
    added = 0
    for slot in range(start, min(capacity, bank.size)):
        if added >= count:
            break
        if bank[slot] is None:
            bank[slot] = (OBJ_BANK_FILLER, 1)
            added += 1

    if added == 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return
    mes(session, f"You add {added} bank "
                 f"{'filler' if added == 1 else 'fillers'} to your bank.")
    inv_send(session, bank)


def _clear_fillers(session, server, confirmed):
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    tabs = set()
    for slot in range(bank.size):
        entry = bank[slot]
        if entry is not None and _is_filler(entry[0]):
            tabs.add(bank_storage.tab_of_slot(session, bank, slot))
            bank[slot] = None
    if not tabs:
        return
    removed_tabs = 0
    for original_tab in sorted(tabs, key=lambda t: (t == TAB_ALL, t)):
        tab = original_tab - removed_tabs if original_tab != TAB_ALL else TAB_ALL
        size = bank_storage.tab_size(session, tab)
        gaps = bank_storage.trim_tab(session, bank, tab)
        if tab != TAB_ALL and size > 0 and gaps == size:
            removed_tabs += 1
    inv_send(session, bank)


def _on_remove_fillers(session, server):
    confirm_overlay(
        session, COMP_POPUP,
        "Clear all fillers?",
        "This option will clear <col=ffb83f>all</col> the bank "
        "fillers throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Clear them all</col>",
        lambda ok, _s=session, _sv=server: _clear_fillers(_s, _sv, ok))


def _on_filler_confirm(session, server):
    mode = session.varps.get_varbit(VARBIT_FILLER_MODE)
    if mode == FILLER_MODE_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server:
                         _add_fillers(_s, _sv, n))
        return
    _add_fillers(session, server, _FILLER_COUNTS.get(mode, _ALL))


def on_item_op(session, server, bank, op, sub):
    if op == OP_FILLER_REMOVE_ONE:
        bank[sub] = None
        bank_storage.bank_slot_freed(session, bank, sub)
        inv_send(session, bank)
    elif op == OP_FILLER_REMOVE_ALL:
        _on_remove_fillers(session, server)


def register_handlers(bus, server):
    for child, mode in COMP_FILLER_MODES.items():
        on_modal_button(bus, (IFACE_BANKMAIN, child), BANK_MODAL,
                        lambda session, op, mode=mode: session.varps.set_varbit(VARBIT_FILLER_MODE, mode))
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_FILLER_CONFIRM), BANK_MODAL,
                    lambda session, op: _on_filler_confirm(session, server))
