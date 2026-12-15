"""Deposit box interface 192 and its loc/button/drag handlers.

The box has distinct quantity modes and op numbers but uses the same bank
transactions, worn-item updates, scratch varps and slot-lock UI as bankmain.
Bind those existing shared interface actions at startup rather than duplicate
them or import bank.py back from this module.

Ownership reference: TSPS main 7b4e860766b7f15a7c11542d6cd4631ba12e13fd,
server/plugins/objects/BankDepositBooth.plugin.js (shared Bank operations).
Python_RS's category_276 gate and existing packet/state order are retained.
"""

import logging
from dataclasses import dataclass
from typing import Callable

from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, if_open_main_modal, if_set_events
from api.script.script_dsl import on_if_button_id, on_if_drag, on_op_loc_generic
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv, inv_send
from .bank_controls import _ALL, _DIALOG_TITLE, _OP_SLOTS, _examine, _ops

logger = logging.getLogger("rsprox.content.bank")


@dataclass(frozen=True)
class DepositBoxActions:
    """Shared bank-interface operations bound by BankOpenScript."""

    deposit: Callable
    deposit_inventory: Callable
    deposit_worn: Callable
    worn_slot_op: Callable
    side_extra_op: Callable
    refresh_side_ops: Callable
    drag_side_grid: Callable
    locks_button: Callable
    locking_active: Callable
    toggle_slot_lock: Callable
    setting_toggle: Callable


# ── deposit box ───────────────────────────────────────────────────
# symbols/interface.sym — 192 bank_depositbox.  A standalone modal
# over the same inv 95, with its OWN op numbering and its own
# quantity var; it is not a second view of interface 12.
IFACE_DEPOSITBOX = refs.interfaces.bank_depositbox

# type=layer, children cc_created by [clientscript,
# bank_depositbox_init] — the only component here needing a grant.
COMP_BOX_INVENTORY = refs.components.bank_depositbox_inventory

COMP_BOX_DEPOSIT_WORN = refs.components.bank_depositbox_deposit_worn.child
COMP_BOX_DEPOSIT_INV = refs.components.bank_depositbox_deposit_inv.child
COMP_BOX_DEPOSITWORN_TOGGLE = refs.components.bank_depositbox_depositworn_toggle.child
COMP_BOX_LOCK_MENU = refs.components.bank_depositbox_lock_menu.child        # bank_depositbox:lock_menu, events=6
COMP_BOX_POPUP = refs.components.bank_depositbox_popup     # bank_depositbox:popup — overlay anchor

# [proc,script1648] passes the mode as its last argument per button.
COMP_BOX_QUANTITY = {
    refs.components.bank_depositbox_1.child: 0,     # "1"
    refs.components.bank_depositbox_5.child: 1,     # "5"
    refs.components.bank_depositbox_10.child: 4,     # "10"
    refs.components.bank_depositbox_x.child: 3,     # "X"
    refs.components.bank_depositbox_all.child: 2,     # "All"
}
BOX_MODE_X = 3

# enum_2737, wearpos -> component.  bankmain's layout again, so
# _on_worn_slot_op serves unchanged.  All carry events=1030.
COMP_BOX_WORN_SLOTS = {
    refs.components.bank_depositbox_slot0.child: 0,
    refs.components.bank_depositbox_slot1.child: 1,
    refs.components.bank_depositbox_slot2.child: 2,
    refs.components.bank_depositbox_slot3.child: 3,
    refs.components.bank_depositbox_slot4.child: 4,
    refs.components.bank_depositbox_slot5.child: 5,
    refs.components.bank_depositbox_slot7.child: 7,
    refs.components.bank_depositbox_slot9.child: 9,
    refs.components.bank_depositbox_slot10.child: 10,
    refs.components.bank_depositbox_slot12.child: 12,
    refs.components.bank_depositbox_slot13.child: 13,
}
COMP_BOX_QUIVER_AMMO = refs.components.bank_depositbox_extra_quiver_ammo.child

# symbols/varbit.sym; basevar prayer23, bits 28-31.
VARBIT_BOX_MODE = refs.varbits.depositbox_mode
# symbols/varp.sym — a VARP, not a varbit, unlike the bank's
# bank_requestedquantity.
VARP_BOX_REQUESTED = refs.varps.depositbox_requestedquantity

# [proc,bank_depositbox_drawslot].  Ops 2-6 keep fixed meanings; the
# selected quantity is promoted to op1 and removed from its usual
# slot, which is why only op1 depends on the mode.  In mode 0 nothing
# is promoted, op1 is never set, and a left-click takes op2.
_BOX_FIXED = {2: 1, 3: 5, 4: 10}
BOX_OP_X = 5
BOX_OP_ALL = 6
BOX_OP_EXTRA = 9
BOX_OP_EXAMINE = 10

# dump.loc category_276 — 26 members, and the discriminator that
# separates real deposit boxes from the 60 locs carrying an op whose
# text is exactly "Deposit" (party room chest, motherlode hopper,
# tithe sacks, lunar dream logs, raids food troughs, ...).
LOC_CATEGORY_DEPOSITBOX = "category_276"

# The deposit box's own "Deposit worn items" toggle — 192:42, writing
# depositbox_hidedepositworn (bank_extratab bit 24), separate from
# bankmain's 12:135 / bank_hidedepositworn.  Same client-owned shape,
# so it reuses _on_setting_toggle.
COMP_BOX_SETTING_TOGGLES = {
    refs.components.bank_depositbox_depositworn_toggle.child: refs.varbits.depositbox_hidedepositworn,
}


def _box_leftclick_qty(session):
    """op1's quantity, which is whatever the mode promoted there.

    Mode 0 never sets op1 at all — [proc,bank_depositbox_drawslot]'s
    default case starts at op2 — so a left-click arrives as op2 and
    this is unreachable for it.  It still answers 1, so a client that
    does send op1 in mode 0 deposits one rather than nothing.
    """
    mode = session.varps.get_varbit(VARBIT_BOX_MODE)
    if mode == 1:
        return 5
    if mode == 4:
        return 10
    if mode == 2:
        return _ALL
    if mode == BOX_MODE_X:
        return max(1, session.varps.get_varp(VARP_BOX_REQUESTED))
    return 1


def _box_prompted_deposit(session, server, slot, amount, actions):
    """Resume of the deposit box's Deposit-X dialog.

    The quantity is stored on VARP 1794, not a varbit — the deposit
    box keeps its own, separate from the bank's
    bank_requestedquantity.
    """
    amount = max(0, int(amount))
    session.varps.set_varp(VARP_BOX_REQUESTED, amount)
    if amount > 0:
        actions.deposit(session, server, slot, amount)


def _on_box_grid_op(session, server, equip_ctx, op, sub, actions):
    """[proc,bank_depositbox_drawslot] — the deposit box's own ops.

    NOT bankside's numbering: op2..op6 are the fixed quantities, op9
    is the same extra op the bankside shows, and op10 is Examine
    (Lock-slot once deliverable 9 lands).  Deposits go through
    deposit() unchanged, so they land in the selected bank tab —
    rsmod's invDeposit reads selectedTab whatever interface asked.
    """
    if op == BOX_OP_EXAMINE:
        # [proc,bank_depositbox_drawslot] gates on the same ~script7795
        # as bankside, so both grids gain locking together.
        if actions.locking_active(session):
            actions.toggle_slot_lock(session, sub)
            return
        _examine(session, server, _get_inv(session), sub)
        return
    if op == BOX_OP_EXTRA:
        actions.side_extra_op(session, server, equip_ctx, sub)
        return
    if op == BOX_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _box_prompted_deposit(_s, _sv, _slot, n, actions))
        return
    if op == BOX_OP_ALL:
        actions.deposit(session, server, sub, _ALL)
        return
    if op == 1:
        actions.deposit(session, server, sub, _box_leftclick_qty(session))
        return
    count = _BOX_FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] deposit box: unhandled op "
                    f"{op} sub={sub}")
        return
    actions.deposit(session, server, sub, count)


def _on_box_quantity(session, mode, op):
    """The five quantity buttons.  Same shape as the bank's — the
    client owns %depositbox_mode and the value is named by whichever
    component was clicked, so there is no drift.

    Unlike the bank's X button this one does not prompt: the mode is
    set here and the amount comes from the grid's Deposit-X op.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_BOX_MODE, mode)


def open_deposit_box(session, server, actions):
    """Open interface 192 over the same inv 95.

    The extra op on the grid is [proc,bankside_extraop], the same one
    the bankside uses, reading varps 261-264 — which is why
    _refresh_side_ops runs here too.  bank_depositbox_init's
    vartransmit list names if1..if4, so a mask change rebuilds the
    panel on its own.
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)
    if_open_main_modal(session, IFACE_DEPOSITBOX)
    if_set_events(session, COMP_BOX_INVENTORY,
                  0, backpack.size - 1,
                  _ops(1, 2, 3, 4, 5, 6, 9, 10)
                  | IfEvent.Depth1 | IfEvent.DragTarget)
    actions.refresh_side_ops(session, server)
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] deposit box opened "
                f"({bank.occupied_space()}/{bank.size} banked)")


def _on_deposit_box_loc(session, server, info, actions):
    """Loc op filter.

    Sixty locs carry an op whose text is exactly "Deposit" and most
    are not deposit boxes, so the op text alone is not enough — unlike
    "Bank", where it is.  dump.loc's category_276 is the deposit-box
    category and separates them cleanly, the same way category_684
    identifies bank booths.
    """
    defn = info.get("defn") if info else None
    if defn is None or defn.category != LOC_CATEGORY_DEPOSITBOX:
        return
    open_deposit_box(session, server, actions)


def register_handlers(bus, server, equip_ctx, actions):
    """Register in the original BankOpenScript startup order."""
    # ── deposit box (interface 192) ──────────────────────────
    # Registered on the op text like the bank, but the handler
    # filters on category_276 — "Deposit" is not distinctive.
    for _op in _OP_SLOTS:
        on_op_loc_generic(bus, _op, "deposit",
                          lambda session, info=None, _s=server, **_:
                              _on_deposit_box_loc(session, _s, info, actions))

    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_INVENTORY[1],
                    lambda session, op=1, sub=-1, _s=server,
                    _c=equip_ctx, **_:
                        _on_box_grid_op(session, _s, _c, op, sub, actions))

    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_INV,
                    lambda session, _s=server, **_:
                        actions.deposit_inventory(session, _s))
    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_WORN,
                    lambda session, _s=server, _c=equip_ctx, **_:
                        actions.deposit_worn(session, _s, _c))

    for _child, _mode in COMP_BOX_QUANTITY.items():
        on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                        lambda session, op=1, _m=_mode, **_:
                            _on_box_quantity(session, _m, op))

    # Worn slots — enum_2737 is bankmain's layout, events=1030.
    for _child, _wearpos in COMP_BOX_WORN_SLOTS.items():
        on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                        lambda session, op=1, _wp=_wearpos,
                        _s=server, _c=equip_ctx, **_:
                            actions.worn_slot_op(session, _s, _c, _wp, op))
    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_QUIVER_AMMO,
                    lambda session, op=1, _s=server,
                    _c=equip_ctx, **_:
                        actions.worn_slot_op(session, _s, _c, 13, op))

    # 192:32 deposit_lootingbag is deliverable 10.  Static events,
    # so it will send — logged rather than left to look broken.
    on_if_button_id(bus, IFACE_DEPOSITBOX, 32,
                    lambda session, op=1, **_:
                        logger.info(
                            f"[{session.username}] deposit box: "
                            f"'Empty containers' not implemented"))
    on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_LOCK_MENU,
                    lambda session, op=1, **_:
                        actions.locks_button(session, op, COMP_BOX_POPUP))

    on_if_drag(bus, "bank_depositbox:inventory",
               "bank_depositbox:inventory",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   actions.drag_side_grid(session, _s, sel_sub, tgt_sub, sel_obj))

    for _child, _varbit in COMP_BOX_SETTING_TOGGLES.items():
        on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                        lambda session, op=1, _ch=_child,
                        _vb=_varbit, _s=server, **_:
                            actions.setting_toggle(session, _s, _ch, _vb, op))
