"""Personal-bank item-grid operations and shared transfer feedback.

Revision 243: bankmain:items (12:12), bankside:items (15:3) and
bankmain:depositinv (12:47); bankmain_itemops (669) and bankside_drawitem
(297). Both grids are dynamic and receive their existing event grants.

Reference TSPS main bd06c84559a7c692c0e8f66e2e735b1248d5ca0c:
Bank.handleBankWidget -> asksAmount/actionAmount/promptAmount ->
withdraw/deposits/depositItems, plus BankDepositBooth.plugin.js.
Python_RS continues to delegate mutations to api.bank.bank_transactions
and preserves its own op numbering, placeholder/filler/plugin precedence,
slot-based prompt resumes, and exact feedback/transmit ordering.
"""

import logging

from api.bank import bank_item_forms, bank_storage, bank_transactions
from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, if_set_events, mes
from api.script.script_dsl import on_if_button_id
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_send

from . import bank_fillers, bank_side_ops, slot_locks
from .bank_controls import (
    VARBIT_REQUESTED_QUANTITY,
    _ALL, _DIALOG_TITLE, _OP_EXAMINE_SIDE, _WITHDRAW_FIXED, _examine,
    _last_x_qty, _leftclick_qty, _ops,
)

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

# symbols/component.sym.  Both are `type=layer` with no static
# `events=` in the .if3 — dynamic containers whose children are
# cc_create'd at runtime, so every one needs a grant.
COMP_BANK_ITEMS = refs.components.bankmain_items     # bankmain:items   — the bank grid
COMP_SIDE_ITEMS = refs.components.bankside_items      # bankside:items   — backpack grid

COMP_DEPOSIT_INV = refs.components.bankmain_depositinv.child          # bankmain:depositinv  "Deposit inventory"

# bankmain:items — ops 1..11.  ONE WIDER THAN RSMOD, which grants
# Op1..Op10: rev 239's [proc,script669] + [proc,bankmain_drawitem] put
# Configure-Charges at 9, Placeholder at 10 and Examine at **11**.
# Verified not to be a cc_setop/wire offset: [proc,inventory_setophelds]
# uses cc_setop(10,"Examine") and combat_equipment_ops.BUTTON_OP_EXAMINE
# is 10, so the numbering is 1:1.
#
# Configure-Charges is dispatched to the clicked item's plugin.
_MASK_BANK_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
                    | IfEvent.Depth2 | IfEvent.DragTarget)

# bankside:items — ops 1..10 per [proc,bankside_drawitem].  Matches
# rsmod's sideInvOp exactly, Depth1 (NOT Depth2 — the handover omits
# this).
_MASK_SIDE_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
                    | IfEvent.Depth1 | IfEvent.DragTarget)

def grant_events(session, bank, backpack):
    """Grant the two dynamic item grids before tab and worn grants."""
    if_set_events(session, COMP_BANK_ITEMS,
                  0, bank.size - 1, _MASK_BANK_ITEMS)
    if_set_events(session, COMP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_SIDE_ITEMS)


def _send_transfer_feedback(session, server, result, source):
    """Publish transaction messages and inventory refreshes in their original order."""
    for message in result.messages:
        mes(session, message)
    if result.resync_source:
        inv_send(session, source)
    elif result.refresh_both:
        inv_send(session, result.backpack)
        inv_send(session, result.bank)
        bank_side_ops.refresh_side_ops(session, server)


def deposit(session, server, slot, count):
    """Deposit from a clicked backpack slot, then send its usual feedback."""
    result = bank_transactions.deposit(session, server, slot, count)
    _send_transfer_feedback(session, server, result, result.backpack)


def deposit_all(session, server, from_inv):
    """Bulk deposit from the supplied inventory; callers handle inventory sends."""
    moved, error = bank_transactions.deposit_all(session, server, from_inv)
    if error is not None:
        mes(session, error)
    return moved


def on_deposit_inventory(session, server):
    """[rsmod BankInvScript.depositInv]"""
    backpack = _get_inv(session)
    if not deposit_all(session, server, backpack):
        return
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_BANK))
    bank_side_ops.refresh_side_ops(session, server)


# Op -> deposit quantity.  [proc,bankside_drawitem], confirmed by the
# Deliverable 3 click experiment (left-click arrived as op 2).
#   1  View/Configure  — containers only, client-side, no server op
#   7  Deposit-X       — needs the count dialog, deferred
#   9  extra op        — needs setBanksideExtraOps varps, deferred
_DEPOSIT_FIXED = {3: 1, 4: 5, 5: 10, 8: _ALL}


def _prompted_deposit(session, server, slot, amount):
    """Resume of the Deposit-X dialog.

    The slot is re-read inside deposit(); the item may have changed
    while the prompt was open. Retain the existing slot-based resume
    semantics rather than adding TSPS's item-identity guard here.
    """
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    if amount > 0:
        deposit(session, server, slot, amount)


def _prompted_withdraw(session, server, slot, amount):
    """Resume of the Withdraw-X dialog."""
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    if amount > 0:
        withdraw(session, server, slot, amount)


def on_side_op(session, server, equip_ctx, op, sub):
    """[rsmod BankInvScript.sideInvOp]"""
    if op == _OP_EXAMINE_SIDE:
        # [proc,bankside_drawitem] relabels op 10 Lock-slot/Unlock-slot
        # when ~script7795 holds, so the same wire op means two things.
        if slot_locks._locking_active(session):
            slot_locks._toggle_slot_lock(session, sub)
            return
        _examine(session, server, _get_inv(session), sub)
        return
    if op == 2:
        deposit(session, server, sub, _leftclick_qty(session))
        return
    if op == 6:
        deposit(session, server, sub, _last_x_qty(session))
        return
    if op == 7:                       # Deposit-X
        # rsmod stores the input in lastQtyInput but does NOT change
        # the quantity mode — only the X button does that.
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _prompted_deposit(_s, _sv, _slot, n))
        return
    if op == 9:                       # the extra op — Wear / Eat / Drink
        bank_side_ops.on_side_extra_op(session, server, equip_ctx, sub)
        return
    count = _DEPOSIT_FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] bank: unhandled side op "
                    f"{op} sub={sub}")
        return
    deposit(session, server, sub, count)


def withdraw(session, server, slot, count, placehold=False):
    """Withdraw from a clicked bank slot, then send its usual feedback."""
    result = bank_transactions.withdraw(session, server, slot, count, placehold)
    _send_transfer_feedback(session, server, result, result.bank)


# Op -> withdraw quantity.  [proc,script669], ops 1-8 identical in
# rsmod's mainInvWithdraw.  Ops 1/5/7/8 depend on runtime state and
# are resolved in the dispatcher.
#   6   Withdraw-X          — needs the count dialog, deferred
#   9   Configure-Charges   — out of scope (rsmod reads 9 as
#                             all+placeholder; rev 239 disagrees)
#   10  Placeholder         — handled in on_main_op: withdraw all
#                             with placehold=True
# _WITHDRAW_FIXED lives in bank_controls and is shared with group storage.

# [proc,script669] cc_setop(10, "Placeholder"), gated on
# %bank_leaveplaceholders = 0.  rsmod's equivalent is Op9
# (BankInvScript.kt:163) — the same one-op offset that moved Examine
# from 10 to 11.
OP_PLACEHOLDER_BANK = 10

# Rev-239 [proc,bankmain_drawitem] puts Examine at 11, one further out
# than rsmod's Op10, because rev 239 inserted Configure-Charges at 9,
# pushing Placeholder to 10 and Examine to 11.  CONFIRMED by click —
# rsmod's mainInvOp table is a revision behind for this grid.
OP_EXAMINE_BANK = 11
OP_CONFIGURE_CHARGES = 9
BANK_ITEM_OP_EVENT = "bank:item-op"


def on_main_op(session, server, op, sub):
    """[rsmod BankInvScript.mainInvOp]"""
    bank = get_inv(session, INV_BANK)

    if op == OP_EXAMINE_BANK:
        _examine(session, server, bank, sub)
        return

    entry = bank[sub] if 0 <= sub < bank.size else None
    if entry is None:
        inv_send(session, bank)
        return

    # rsmod tests isPlaceholder BEFORE the op switch
    # (BankInvScript.kt:124-127), so ANY op on a placeholder clears
    # the slot — left-click, Withdraw-5, All-but-1 alike.  Examine is
    # already handled above, matching rsmod's mainInvOp, which routes
    # Op10 to objExamine before it reaches mainInvWithdraw.
    #
    # Reaching withdraw() with a placeholder would be a silent no-op
    # instead: held is 0, so min(count, held) is 0 and it returns
    # before touching anything.
    if bank_item_forms.is_placeholder(server, entry[0]):
        bank[sub] = None
        bank_storage.bank_slot_freed(session, bank, sub)
        inv_send(session, bank)
        return

    # rsmod tests this immediately after isPlaceholder and above the
    # op switch (BankInvScript.kt:127-136), so every op other than
    # these two is a no-op on a filler.  Examine is unaffected — it is
    # handled before we get here.
    if bank_fillers._is_filler(entry[0]):
        bank_fillers.on_item_op(session, server, bank, op, sub)
        return

    bus = getattr(server, "bus", None)
    if bus is not None and bus.publish(
            BANK_ITEM_OP_EVENT, EventBus.compose_long_key(entry[0], op),
            session=session, bank=bank, slot=sub, item=entry):
        return

    held = entry[1]

    if op == 6:                       # Withdraw-X
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _prompted_withdraw(_s, _sv, _slot, n))
        return

    if op == 1:
        count = _leftclick_qty(session)
    elif op == 5:
        count = _last_x_qty(session)
    elif op == 7:                     # All
        count = held
    elif op == 8:                     # All-but-1
        count = held - 1
    elif op == OP_PLACEHOLDER_BANK:   # 10 — withdraw all, leave one
        # [proc,script669]:
        #     if (%bank_leaveplaceholders = 0) {
        #         cc_setop(10, "Placeholder");
        #     }
        # so this op only appears while the toggle is OFF; with it on,
        # every withdrawal places one and the menu entry is redundant.
        withdraw(session, server, sub, held, placehold=True)
        return
    else:
        count = _WITHDRAW_FIXED.get(op)

    if count is None:
        logger.info(
            f"[{session.username}] bank: UNHANDLED main op {op} "
            f"sub={sub}. If that was 'Examine', set OP_EXAMINE_BANK = "
            f"{op} (currently {OP_EXAMINE_BANK}).")
        return

    withdraw(session, server, sub, count)


def register_grid_handlers(bus, server, equip_ctx):
    """Register backpack deposit then bank withdrawal in the original order."""
    # bankside:items — deposit.  IF_BUTTONX carries the obj id as
    # well as the sub, but _handle_if_button does not forward it
    # (player_input_process.py:190 passes only op and sub).  Not
    # needed — deposit reads the server's own slot, so the client's
    # claim is never trusted — but it does mean we cannot detect a
    # desync and resend.  Worth wiring through if ghost items ever
    # show up.
    on_if_button_id(bus, IFACE_BANKSIDE, COMP_SIDE_ITEMS[1],
                    lambda session, op=1, sub=-1, _s=server,
                    _c=equip_ctx, **_:
                        on_side_op(session, _s, _c, op, sub))

    # bankmain:items — withdraw.
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_ITEMS[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        on_main_op(session, _s, op, sub))


def register_deposit_handler(bus, server):
    """Register the bulk deposit-inventory button at its original position."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_DEPOSIT_INV,
                    lambda session, _s=server, **_:
                        on_deposit_inventory(session, _s))
