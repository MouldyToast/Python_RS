import logging
from functools import partial

from api.config import refs
from api.bank import group_storage as transactions
from api.bank.group_storage import GROUP_STORAGE_SLOTS
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (close_modals, count_dialog,
                                      if_open_main_side_pair, if_set_events,
                                      mes, run_client_script)
from api.script.script_dsl import on_inventory_button, on_modal_button, on_if_button_id, on_if_close_id, on_if_drag
from engine.game.inv import (INV_GROUP_STORAGE, INV_PLAYER_TEMP, _get_inv,
                             get_inv, inv_send)
from .bank_controls import (
    BANK_MODAL, CS2_MESLAYER_CLOSE, MESLAYER_MODE_OBJSEARCH, VARBIT_INSERT_MODE,
    _ALL, _DIALOG_TITLE, _WITHDRAW_FIXED, _examine,
    _last_x_qty, _leftclick_qty, _on_note_toggle, register_quantities,
    _on_swap_insert_toggle, _ops,
)

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_GIM_STORAGE = refs.components.bankmain_gim_storage.child

VARBIT_IRONMAN = refs.varbits.ironman
_GROUP_IRONMAN_MODES = (4, 5, 6)

IFACE_SHARED_BANK = refs.interfaces.shared_bank
IFACE_SHARED_BANK_SIDE = refs.interfaces.shared_bank_side
GROUP_MODAL = (IFACE_SHARED_BANK, IFACE_SHARED_BANK_SIDE)

COMP_GROUP_ITEMS = refs.components.shared_bank_items
COMP_GROUP_SIDE_ITEMS = refs.components.shared_bank_side_items

COMP_GROUP_CLOSE = refs.components.shared_bank_close.child
COMP_GROUP_MAIN_BANK = refs.components.shared_bank_main_bank.child
COMP_GROUP_UNLOCKS = refs.components.shared_bank_storage_unlocks.child
COMP_GROUP_COMPRESS = refs.components.shared_bank_compress.child
COMP_GROUP_SEARCH = refs.components.shared_bank_search.child
COMP_GROUP_DEPOSIT_INV = refs.components.shared_bank_depositinv.child
COMP_GROUP_SWAP_INSERT = refs.components.shared_bank_swap_insert.child
COMP_GROUP_NOTE = refs.components.shared_bank_note.child
COMP_GROUP_SAVE = refs.components.shared_bank_save_button.child
COMP_GROUP_POPUP = refs.components.shared_bank_popup

VARP_GROUP_COUNT = refs.varps.if1
VARP_GROUP_ACCESS = refs.varps.if2
VARP_GROUP_SLOTS = refs.varps.if3
VARP_GROUP_SHOW_BACK = refs.varps.if4

GROUP_ACCESS_FULL = 2

VARBIT_GROUP_HASEDITED = refs.varbits.gim_shared_bank_hasedited

GROUP_OP_X = 6
GROUP_OP_ALL = 7
GROUP_OP_ALL_BUT_1 = 8
GROUP_OP_EXAMINE = 10


def _on_gim_storage(session, server, op):
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_IRONMAN) not in _GROUP_IRONMAN_MODES:
        return
    close_modals(session)
    open_group_storage(session, server)


_MASK_GROUP_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 10)
                     | IfEvent.Depth2 | IfEvent.DragTarget)
_MASK_GROUP_SIDE_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 10)
                          | IfEvent.Depth1 | IfEvent.DragTarget)


def _group_send(session, storage, backpack):
    staged = get_inv(session, INV_PLAYER_TEMP)
    for i in range(staged.size):
        want = backpack[i] if i < backpack.size else None
        if staged[i] != want:
            staged[i] = want
    inv_send(session, storage)
    inv_send(session, staged)
    session.varps.set_varp(VARP_GROUP_COUNT, storage.occupied_space())


def _send_group_transfer_feedback(session, result):
    for message in result.messages:
        mes(session, message)
    if result.refresh:
        _group_send(session, result.storage, result.backpack)


def _group_withdraw(session, server, slot, count):
    _send_group_transfer_feedback(session, transactions.withdraw(session, server, slot, count))


def _group_deposit(session, server, slot, count):
    _send_group_transfer_feedback(session, transactions.deposit(session, server, slot, count))


def _group_item_op(session, server, op, sub, *, withdraw):
    source = get_inv(session, INV_GROUP_STORAGE) if withdraw else _get_inv(session)
    transfer = _group_withdraw if withdraw else _group_deposit
    if op == GROUP_OP_EXAMINE:
        _examine(session, server, source, sub)
        return
    if op == GROUP_OP_X:
        count_dialog(session, _DIALOG_TITLE, partial(transfer, session, server, sub))
        return
    if op == 1:
        count = _leftclick_qty(session)
    elif op == 5:
        count = _last_x_qty(session)
    elif op == GROUP_OP_ALL:
        count = _ALL
    elif op == GROUP_OP_ALL_BUT_1:
        count = source[sub][1] - 1
    else:
        count = _WITHDRAW_FIXED[op]
    if count > 0:
        transfer(session, server, sub, count)


def _on_group_deposit_inv(session, server):
    backpack = _get_inv(session)
    for slot in range(backpack.size):
        if backpack[slot] is not None:
            _group_deposit(session, server, slot, _ALL)


def _on_group_drag_grid(session, server, sel_sub, tgt_sub, sel_obj):
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not (0 <= sel_sub < GROUP_STORAGE_SLOTS
            and 0 <= tgt_sub < GROUP_STORAGE_SLOTS):
        return
    if sel_sub == tgt_sub:
        return
    if storage[sel_sub] is None:
        logger.info(f"[{session.username}] group storage drag "
                    f"rejected: slot {sel_sub} is empty")
        _group_send(session, storage, backpack)
        return

    insert = bool(session.varps.get_varbit(VARBIT_INSERT_MODE))
    transactions.move_stored(storage, sel_sub, tgt_sub, insert)

    _group_send(session, storage, backpack)


def _on_group_drag_side(session, server, sel_sub, tgt_sub, sel_obj):
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not (0 <= sel_sub < backpack.size
            and 0 <= tgt_sub < backpack.size):
        return
    if sel_sub == tgt_sub:
        return
    if backpack[sel_sub] is None:
        _group_send(session, storage, backpack)
        return

    transactions.move_held(backpack, sel_sub, tgt_sub)
    _group_send(session, storage, backpack)


def _on_group_compress(session, server, op):
    if op != 1:
        return
    storage = get_inv(session, INV_GROUP_STORAGE)
    if not transactions.compress(storage):
        return
    _group_send(session, storage, _get_inv(session))


def _on_group_close(session):
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)


def open_group_storage(session, server):
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    session.varps.set_varp(VARP_GROUP_COUNT, storage.occupied_space())
    session.varps.set_varp(VARP_GROUP_ACCESS, GROUP_ACCESS_FULL)
    session.varps.set_varp(VARP_GROUP_SLOTS, GROUP_STORAGE_SLOTS)
    session.varps.set_varp(VARP_GROUP_SHOW_BACK, 1)
    session.varps.set_varbit(VARBIT_GROUP_HASEDITED, 0)
    _flush_varps(session)

    if_open_main_side_pair(session, IFACE_SHARED_BANK,
                           IFACE_SHARED_BANK_SIDE,
                           colour=-1, transparency=-2)
    if_set_events(session, COMP_GROUP_ITEMS,
                  0, GROUP_STORAGE_SLOTS - 1, _MASK_GROUP_ITEMS)
    if_set_events(session, COMP_GROUP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_GROUP_SIDE_ITEMS)
    _group_send(session, storage, backpack)
    logger.info(f"[{session.username}] group storage opened "
                f"({storage.occupied_space()}/{GROUP_STORAGE_SLOTS} "
                f"used)")


def _on_group_save(session, server, op):
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_GROUP_HASEDITED, 0)
    _group_send(session, get_inv(session, INV_GROUP_STORAGE),
                _get_inv(session))


def _on_group_back_to_bank(session, server, op, open_bank):
    if op != 1:
        return
    close_modals(session)
    open_bank(session, server)
    _flush_varps(session)


def _on_group_unlocks(session, op):
    if op != 1:
        return
    mes(session, f"All {GROUP_STORAGE_SLOTS} group storage slots are "
                 f"already unlocked.")


def register_handlers(bus, server, open_bank):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_GIM_STORAGE), BANK_MODAL,
                    lambda session, op: _on_gim_storage(session, server, op))

    on_inventory_button(bus, COMP_GROUP_ITEMS, GROUP_MODAL, partial(get_inv, inv_id=INV_GROUP_STORAGE),
                        _MASK_GROUP_ITEMS, partial(_group_item_op, server=server, withdraw=True))
    on_inventory_button(bus, COMP_GROUP_SIDE_ITEMS, GROUP_MODAL, _get_inv, _MASK_GROUP_SIDE_ITEMS,
                        partial(_group_item_op, server=server, withdraw=False))
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_DEPOSIT_INV), GROUP_MODAL,
                    lambda session, op: _on_group_deposit_inv(session, server))
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_SAVE), GROUP_MODAL,
                    lambda session, op: _on_group_save(session, server, op))
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_MAIN_BANK), GROUP_MODAL,
                    lambda session, op: _on_group_back_to_bank(session, server, op, open_bank))
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_UNLOCKS), GROUP_MODAL, _on_group_unlocks)
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_NOTE), GROUP_MODAL,
                    lambda session, op: _on_note_toggle(session))
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_SWAP_INSERT), GROUP_MODAL, _on_swap_insert_toggle)
    register_quantities(bus, GROUP_MODAL, {31: 0, 33: 1, 35: 2, 37: 3, 39: 4})
    on_modal_button(bus, (IFACE_SHARED_BANK, COMP_GROUP_COMPRESS), GROUP_MODAL,
                    lambda session, op: _on_group_compress(session, server, op))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SEARCH, lambda session, **_: None)

    on_if_drag(bus, "shared_bank:items", "shared_bank:items",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   _on_group_drag_grid(session, _s, sel_sub,
                                       tgt_sub, sel_obj))
    on_if_drag(bus, "shared_bank_side:items",
               "shared_bank_side:items",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   _on_group_drag_side(session, _s, sel_sub,
                                       tgt_sub, sel_obj))

    on_if_close_id(bus, IFACE_SHARED_BANK,
                   lambda session, **_: _on_group_close(session))
