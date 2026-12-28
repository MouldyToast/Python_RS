from api.bank.bank_transactions import (
    BANK_LOCK_SLOTS, VARBIT_LOCKS_IGNORE, VARP_BANK_LOCKED_SLOTS, slot_locked,
)
from api.config import refs
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import if_set_events, open_input_overlay, run_client_script
from api.script.script_dsl import on_modal_button, on_overlay_button
from engine.game.inv import _get_inv
from .bank_controls import BANK_MODAL

COMP_LOCKS = refs.components.bankmain_locks.child
IFACE_BANK_SIDE_LOCKS = refs.interfaces.bank_side_locks
CS2_BANK_SIDE_LOCKS_INIT = refs.client_scripts.bank_side_locks_init
COMP_LOCKS_IGNORE = refs.components.bank_side_locks_ignorelocks
COMP_LOCKS_EXTRAOPTIONS = refs.components.bank_side_locks_extraoptions
COMP_LOCKS_SLOTS = refs.components.bank_side_locks_slots
VARBIT_LOCKS_SHOWOP = refs.varbits.bank_side_slot_showop


def open_lock_panel(session, target):
    open_input_overlay(session, IFACE_BANK_SIDE_LOCKS, target)
    run_client_script(session, CS2_BANK_SIDE_LOCKS_INIT, pack_combined(*target))
    if_set_events(session, COMP_LOCKS_SLOTS, 0, BANK_LOCK_SLOTS - 1, IfEvent.Op1)


def locking_active(session):
    return (not session.varps.get_varbit(VARBIT_LOCKS_IGNORE)
            and session.varps.get_varbit(VARBIT_LOCKS_SHOWOP))


def _toggle_ignore(session):
    session.varps.set_varbit(VARBIT_LOCKS_IGNORE, 1 - session.varps.get_varbit(VARBIT_LOCKS_IGNORE))


def _toggle_options(session):
    if not session.varps.get_varbit(VARBIT_LOCKS_IGNORE):
        session.varps.set_varbit(VARBIT_LOCKS_SHOWOP, 1 - session.varps.get_varbit(VARBIT_LOCKS_SHOWOP))


def unlock_empty_slot(session, op, sub):
    if op == 10 and locking_active(session) and slot_locked(session, _get_inv(session), sub):
        toggle_slot_lock(session, sub)
        return True


def toggle_slot_lock(session, slot):
    if not 0 <= slot < BANK_LOCK_SLOTS or session.varps.get_varbit(VARBIT_LOCKS_IGNORE):
        return
    locks = session.varps.get_varp(VARP_BANK_LOCKED_SLOTS)
    session.varps.set_varp(VARP_BANK_LOCKED_SLOTS, locks ^ (1 << slot))


def register_handlers(bus, bank_popup):
    on_modal_button(bus, refs.components.bankmain_locks, BANK_MODAL,
                    lambda session, op: open_lock_panel(session, bank_popup))
    on_overlay_button(bus, COMP_LOCKS_IGNORE, _toggle_ignore)
    on_overlay_button(bus, COMP_LOCKS_EXTRAOPTIONS, _toggle_options)
    on_overlay_button(bus, COMP_LOCKS_SLOTS, toggle_slot_lock, dynamic=True)
