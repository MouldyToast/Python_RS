"""The bank's looting-bag side panel, using shared bank transactions.

Reference TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1:
LootingBag.plugin.js viewInBank -> clickBankView -> bankAll/bankSlot.
Python_RS keeps its existing bulk deposit, Examine and log-only individual
ops, its source-only transmit, and shared deposit-box extra-op entry point.

Revision 243: bankside:lootingbag_bankall 15:6, dismiss 15:8, items 15:11;
bankside_bag_draw (3744), bankside_init and bank_viewcontainer.
"""

import logging

from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_LOOTING_BAG, get_inv, inv_send

from .bank_controls import _OP_EXAMINE_SIDE, _examine, _ops
from .bank_side_view import VIEW_ITEMS, VIEW_LOOTING_BAG, set_view

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKSIDE = refs.interfaces.bankside

# ── looting bag (15:5-11) ─────────────────────────────────────────
# symbols/component.sym.  Only 15:11 needs a grant; 15:6 and 15:8
# carry events=2 in bankside.if3.
COMP_LOOTINGBAG_CONTAINER = refs.components.bankside_lootingbag_container.child    # type=layer, hide=yes
COMP_LOOTINGBAG_BANKALL = refs.components.bankside_lootingbag_bankall.child      # events=2, op1="Deposit loot"
COMP_LOOTINGBAG_DISMISS = refs.components.bankside_lootingbag_dismiss.child      # events=2, op1="Dismiss"
COMP_LOOTINGBAG_ITEMS = refs.components.bankside_lootingbag_items # bare layer — no static events

# symbols/obj.sym.  iop1=Open, iop2=Check, iop3=Deposit.
OBJ_LOOTING_BAG = 11941

# Ops 1-8 plus Examine, matching the other side grids.  The exact
# table is [proc,bankside_bag_draw]'s and is not yet confirmed against
# a live click — on_item_op logs anything it does not know, so
# the first real right-click settles it.
_MASK_LOOTINGBAG_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 10)
                          | IfEvent.Depth1)


def open_view(session, server, obj_id):
    """"Open" on a looting bag in the bankside panel.

    The op reaches here because bank_side_ops.refresh_side_ops sets the slot's if3
    bit — [proc,bankside_extraop]'s default branch then renders
    oc_iop($obj, 1), which for obj 11941 is "Open".  It is the same
    mask the eat/drink op uses; if3 is not consumable-specific, that is
    just what it has been used for so far.

    The grant on 15:11 is here rather than in _grant_bank_events
    because the panel is hidden until now, and re-granting on each open
    costs one packet against carrying a range for a panel that is
    usually not visible.
    """
    bag = get_inv(session, INV_LOOTING_BAG)
    set_view(session, VIEW_LOOTING_BAG, obj_id)
    if_set_events(session, COMP_LOOTINGBAG_ITEMS, 0, bag.size - 1,
                  _MASK_LOOTINGBAG_ITEMS)
    inv_send(session, bag)


def on_dismiss(session, op):
    """15:8 Dismiss.

    bankside_init binds this client-side —
    if_setonop("bankside_switchview(event_op, null, ..., 0)",
    $lootingbag_dismiss) — so the client has already returned to view
    0.  The component still carries events=2 and the click arrives
    here; this mirrors it.  Without the mirror the server's bankcert
    copy keeps bits 1-3 at 1, and the next tab click resends the varp
    and puts the player back in the bag.
    """
    if op != 1:
        return
    set_view(session, VIEW_ITEMS)


def on_deposit(session, server, op, *, deposit_all):
    """15:6 "Deposit loot" — the whole bag into the bank.

    Its onop is opsound(event_op, -1), the click sound and nothing
    else, so the transfer is entirely ours.

    deposit_all() takes a source container and is already the
    every-occupied-slot path used by "Deposit inventory", so the bag
    needs no special case — it is a 28-slot container like any other.
    """
    if op != 1:
        return
    bag = get_inv(session, INV_LOOTING_BAG)
    deposit_all(session, server, bag)
    inv_send(session, bag)


def on_item_op(session, server, op, sub):
    """Op on 15:11 lootingbag_items — withdraw from the bag.

    [proc,bankside_bag_draw] governs the table.  Registered so the
    grant added in open_view has something to answer;
    unrecognised ops are logged with their number so the table can be
    corrected from a real click rather than guessed.
    """
    bag = get_inv(session, INV_LOOTING_BAG)
    if not 0 <= sub < bag.size:
        return
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, bag, sub)
        return
    logger.info(f"[{session.username}] looting bag: op {op} sub={sub} "
                f"— table not yet confirmed against "
                f"[proc,bankside_bag_draw]")


def register_handlers(bus, server, *, deposit_all):
    """Bind bulk transfer and panel handlers in the original order."""
    # ── looting bag (15:5-11) ────────────────────────────────
    # 15:6 and 15:8 carry events=2 in bankside.if3; 15:11 is
    # granted in open_view, when the panel is shown.
    on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_BANKALL,
                    lambda session, op=1, _s=server, **_:
                        on_deposit(session, _s, op, deposit_all=deposit_all))
    on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_DISMISS,
                    lambda session, op=1, **_:
                        on_dismiss(session, op))
    on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_ITEMS[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        on_item_op(session, _s, op, sub))
