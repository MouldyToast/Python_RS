from functools import partial

from api.bank import bank_storage
from api.script.script_dsl import on_inventory_drag, on_modal_drag
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_send
from . import bank_item_ops, bank_side_ops, bank_tabs, bank_worn
from .bank_controls import BANK_MODAL, VARBIT_INSERT_MODE


def _matches_icon(session, bank, tab, obj):
    if not bank_storage.TAB_ALL <= tab <= bank_storage.TAB_LAST:
        return False
    if obj == -1:
        return tab <= bank_storage.last_used_tab(session) + 1
    if tab == bank_storage.TAB_ALL or not bank_storage.tab_size(session, tab):
        return False
    start, _ = bank_storage.tab_range(session, bank, tab)
    return bank.matches_drop(start, obj)


def _move_to_tab(session, bank, source, tab):
    moved = bank_storage.move_slot_to_tab(session, bank, source, tab)
    if moved is None:
        inv_send(session, bank)
    inv_send(session, bank)
    return bool(moved)


def _drop_on_icon(session, source, target, source_obj, target_obj):
    bank = get_inv(session, INV_BANK)
    tab = target - bank_tabs.TAB_MAIN
    if not bank.matches(source, source_obj) or not _matches_icon(session, bank, tab, target_obj):
        inv_send(session, bank, force_full=True)
        return False
    return _move_to_tab(session, bank, source, tab)


def _drop_past_tab(session, bank, source, target):
    first = bank.size - 1 + bank_tabs.EXT_TAB_OFFSET_FIRST
    tab = target - first
    if tab != bank_storage.TAB_ALL and not bank_storage.tab_size(session, tab):
        inv_send(session, bank)
        return False
    return _move_to_tab(session, bank, source, tab)


def _reorder_tabs(session, source, target, source_obj, target_obj):
    bank = get_inv(session, INV_BANK)
    from_tab = source - bank_tabs.TAB_MAIN
    into_tab = target - bank_tabs.TAB_MAIN
    for tab, obj in ((from_tab, source_obj), (into_tab, target_obj)):
        if tab == bank_storage.TAB_ALL or not bank_storage.tab_size(session, tab):
            return False
        if not _matches_icon(session, bank, tab, obj):
            inv_send(session, bank, force_full=True)
            return False
    bank_storage.reorder_tabs(session, bank, from_tab, into_tab)
    inv_send(session, bank)


def _reorder_bank(session, bank, source, target, *, insert):
    tab = bank_storage.tab_of_slot(session, bank, source)
    cross_tab = tab != bank_storage.tab_of_slot(session, bank, target)
    empty_insert = insert and bank[target] is None and abs(target - source) > 1
    if cross_tab or (empty_insert and tab != bank_storage.TAB_ALL):
        inv_send(session, bank)
        return False
    bank.reorder(source, target, insert=insert and bank[target] is not None)
    inv_send(session, bank)


def register_backpack_drag(bus, server, component, modal):
    def swap(session, backpack, source, target, *, insert):
        backpack.reorder(source, target, insert=insert)
        inv_send(session, backpack)
        bank_side_ops.refresh_side_ops(session, server)

    on_inventory_drag(bus, component, modal, _get_inv, swap)


def register_handlers(bus, server):
    grid = bank_item_ops.COMP_BANK_ITEMS
    tabs = bank_tabs.COMP_BANK_TABS
    on_modal_drag(bus, grid, tabs, BANK_MODAL, _drop_on_icon)
    on_modal_drag(bus, tabs, tabs, BANK_MODAL, _reorder_tabs)
    on_inventory_drag(bus, grid, BANK_MODAL, partial(get_inv, inv_id=INV_BANK),
                      _reorder_bank, insert_varbit=VARBIT_INSERT_MODE, extended=_drop_past_tab)
    register_backpack_drag(bus, server, bank_item_ops.COMP_SIDE_ITEMS, BANK_MODAL)
    register_backpack_drag(bus, server, bank_worn.COMP_SIDE_WORNOPS, BANK_MODAL)
