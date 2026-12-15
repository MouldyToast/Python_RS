"""Shared deposit-lock interface 906 for bankmain and the deposit box.

The editor mirrors the client's slot and setting writes to bank_locked_slots
(varp 4611). The API's bulk-deposit lock check remains in bank_transactions;
nothing here changes transfer rules. Both hosts share this editor, but open it
over their own popup anchors.

Ownership reference: TSPS main 7b4e860766b7f15a7c11542d6cd4631ba12e13fd,
server/plugins/interface/banksettings/DepositLocks.BankSettings.js.
Keep Python_RS's existing count-dialog lifecycle and open/init/grant order;
do not substitute TSPS's separate attribute storage or editor tracking.
"""

import logging

from api.bank.bank_transactions import (
    BANK_LOCK_SLOTS, VARBIT_LOCKS_IGNORE, VARP_BANK_LOCKED_SLOTS,
)
from api.config import refs
from api.player_output.interfaces import pack_combined
from api.player_output.ui_api import if_close_sub, if_open_overlay, if_set_events, run_client_script
from api.script.script_dsl import on_if_button_id
from .bank_controls import _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain

# bankmain:locks — the sibling [proc,script1272] builds in the same
# call, ~script1272($release_placeholders, $locks).  events=6 static.
COMP_LOCKS = refs.components.bankmain_locks.child

# Interface 906 bank_side_locks + its init CS2.  The lock feature is
# client-owned throughout: clientscripts 7787/7788/7791 write varp
# 4611 bank_locked_slots directly. The server mirrors those writes
# and manages the panel's lifecycle.
IFACE_BANK_SIDE_LOCKS = refs.interfaces.bank_side_locks
CS2_BANK_SIDE_LOCKS_INIT = refs.client_scripts.bank_side_locks_init

# 906:10 / 906:11 — transmitop=1 in bank_side_locks.if3, so both
# send Op1 without a grant.  906:8 (the slot grid) has NO events, and
# that asymmetry is the whole shape of this deliverable.
COMP_LOCKS_IGNORE = refs.components.bank_side_locks_ignorelocks
COMP_LOCKS_EXTRAOPTIONS = refs.components.bank_side_locks_extraoptions
# type=layer, children cc_created by [clientscript,bank_side_locks_init],
# no static events — needs a grant, like 12:12 and 15:3.
COMP_LOCKS_SLOTS = refs.components.bank_side_locks_slots

# bank_locked_slots varp: bits 0-27 per backpack slot, bit 30 ignore
# locks, bit 31 showop. The shared lock state is defined in the bank API.
VARBIT_LOCKS_SHOWOP = refs.varbits.bank_side_slot_showop      # bank_side_slot_showop


def _open_lock_panel(session, target):
    """Open bank_side_locks (906) over `target`.  No rsmod equivalent.

    Same choreography as ui_api.confirm_overlay, because it is the
    same client helper — popupoverlay's [clientscript,script4212] and
    [clientscript,bank_side_locks_init] both call ~script4206(clamp,
    fader, window, 0, $component).  Overlay sub on the popup
    component, then the init CS2 with that component packed as its one
    argument; ~script612 wires if_setonsubchange and
    if_setondialogabort on it, which is what dismisses the panel when
    the bank closes underneath it.

    Both close paths end in resume_countdialog — Done via
    [proc,script614]:9, click-outside via [clientscript,script4207]:19
    — so the reply lands on RESUME_P_COUNTDIALOG like a confirm
    overlay's cancel.  The int is always 0 here, so there is no answer
    to read.

    This borrows session.pending_count_input, so opening the panel
    discards a pending Withdraw-X exactly as a second count dialog
    would.  Same trade ui_api.confirm_overlay documents.
    """
    def _resume(_count, _s=session, _t=target):
        if_close_sub(_s, _t, "bank_side_locks")

    session.pending_count_input = _resume
    if_open_overlay(session, IFACE_BANK_SIDE_LOCKS, target)
    run_client_script(session, CS2_BANK_SIDE_LOCKS_INIT,
                      pack_combined(*target))
    # After the init CS2, which cc_creates the cells this addresses.
    if_set_events(session, COMP_LOCKS_SLOTS,
                  0, BANK_LOCK_SLOTS - 1, _ops(1))


def _on_locks_button(session, op, target):
    """Op1 on bankmain:locks (12:141) or bank_depositbox:lock_menu
    (192:34).  Both are events=6 layers whose op text [proc,script1272]
    sets at runtime, so neither needs a grant, and the client's own
    onop is opsound(event_op, 6) — a sound and nothing else.
    """
    if op != 1:
        logger.info(f"[{session.username}] locks button: unhandled "
                    f"op {op}")
        return
    _open_lock_panel(session, target)


def _locking_active(session):
    """[proc,script7795] — whether op 10 reads Lock-slot or Examine.

        %bank_side_slot_ignoreinvlocks = 0 & %bank_side_slot_showop = 1

    Both varbits are client-owned and mirrored by
    _on_locks_panel_toggle, so this is a local read.  It is false
    after VARP_RESET, which is why op 10 says Examine on a fresh
    login until the player turns extra options on.
    """
    return (session.varps.get_varbit(VARBIT_LOCKS_IGNORE) == 0
            and session.varps.get_varbit(VARBIT_LOCKS_SHOWOP) == 1)


def _on_locks_panel_toggle(session, varbit, op):
    """Op1 on 906:10 ignorelocks / 906:11 extraoptions.

    Client-owned mirror, same shape as bank_settings.on_setting_toggle: clientscripts
    7788 and 7791 have already flipped the varbit and relabelled the
    button, so this only echoes it back to keep the server's gate
    correct and to persist it into the save file.

    The showop guard is [clientscript,bank_side_locks_extraoptions_op]'s
    own — it flips showop only `if (%bank_side_slot_ignoreinvlocks =
    0)`.  Without it the mirror inverts a bit the client left alone.
    ignorelocks itself (7788) is unguarded.
    """
    if op != 1:
        return
    if (varbit == VARBIT_LOCKS_SHOWOP
            and session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0):
        return
    current = session.varps.get_varbit(varbit)
    session.varps.set_varbit(varbit, 0 if current else 1)


def _toggle_slot_lock(session, slot):
    """Flip bit `slot` of varp 4611.
    [clientscript,bank_side_locks_opslot] does the same client-side.

    The range guard is load-bearing, not defensive: bits 28-31 of this
    varp are ignoreinvlocks and showop, so an out-of-range slot would
    silently turn the lock feature itself on or off rather than raise.
    """
    if not 0 <= slot < BANK_LOCK_SLOTS:
        logger.warning(f"[{session.username}] lock toggle: slot "
                       f"{slot} outside 0..{BANK_LOCK_SLOTS - 1}")
        return
    pv = session.varps
    pv.set_varp(VARP_BANK_LOCKED_SLOTS,
                pv.get_varp(VARP_BANK_LOCKED_SLOTS) ^ (1 << slot))


def _on_locks_grid_click(session, op, sub):
    """Op1 on a cell of 906:8.
    [clientscript,bank_side_locks_opslot], which has already flipped
    the bit client-side — this keeps our copy level with it.

    The ignoreinvlocks gate is that clientscript's own:
        if (%bank_side_slot_ignoreinvlocks = 0) { ...flip... }
    Skipping it here would flip a bit the client left alone, and the
    two copies would disagree from then on.
    """
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0:
        return
    _toggle_slot_lock(session, sub)


def register_handlers(bus, bank_popup):
    """Register at the original BankOpenScript startup position."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_LOCKS,
                    lambda session, op=1, **_:
                        _on_locks_button(session, op, bank_popup))

    # Interface 906's two client-owned toggles transmit Op1 statically;
    # the dynamically created 28-slot grid needs its own grant.
    for _comp, _vb in ((COMP_LOCKS_IGNORE, VARBIT_LOCKS_IGNORE),
                       (COMP_LOCKS_EXTRAOPTIONS,
                        VARBIT_LOCKS_SHOWOP)):
        on_if_button_id(bus, IFACE_BANK_SIDE_LOCKS, _comp[1],
                        lambda session, op=1, _v=_vb, **_:
                            _on_locks_panel_toggle(session, _v, op))

    # 906:8 — the panel's own 28-cell grid, granted in
    # _open_lock_panel.  [clientscript,bank_side_locks_opslot]
    # gates its client-side flip on ignoreinvlocks = 0; mirror
    # that or the two copies drift apart.
    on_if_button_id(bus, IFACE_BANK_SIDE_LOCKS, COMP_LOCKS_SLOTS[1],
                    lambda session, op=1, sub=-1, **_:
                        _on_locks_grid_click(session, op, sub))
