"""
content/interfaces/bank/bank.py — opening the bank.

[rsmod: content/interfaces/bank/scripts/BankOpenScript.kt +
 content/generic/locs/banks/BankBooth.kt +
 content/generic/npcs/banker/Banker.kt]

Deliverable 2 of the bank arc: interfaces 12 (bankmain) and 15
(bankside) open as a main/side pair and inv 95 is transmitted.
Item ops, IF_SETEVENTS grants, tabs and the capacity text are
Deliverables 3 and 4.

TRIGGER
    rsmod hooks the `bank_booth` content group (onOpLoc2) and a
    separate Banker NPC script.  This codebase resolves generic ops by
    op TEXT (doors.py / prayer_plugin.py precedent), which covers the
    same set without an id table:

      locs  op2=Bank  — 63 of them, all in cache category_684:
                        bankbooth 10355, fai_varrock_bankbooth 10583,
                        newbiebankbooth 10083, ...
      npcs  op3=Bank  — banker1 1613, banker2 1618, banker1_west 1633,
                        ...

    The op slot differs between them, so both register across slots
    1-5 and the text match decides.  "Collect" is NOT registered —
    that is the Grand Exchange collection box.

DIVERGENCES FROM RSMOD
    - No onIfOpen event exists here, so the handler opens the pair and
      then transmits rather than transmitting from a side-open hook.
      Same wire order, different mechanism.
    - No stopInvTransmit on close: inv_send is a one-shot full send and
      there is no transmit state to stop.  The client can go stale if
      the bank changes while open; Deliverable 4's per-op resend covers
      it.
    - colour/transparency is (-1, -2), matching rsmod's openBank() in
      content/interfaces/bank/PlayerExtensions.kt.  NOT (-1, -1): the
      transparency argument is not cosmetic, it SIZES the modal slot.
      CS2 917 stores it in %toplevel_mainmodal_bg_trans, and
      [proc,toplevel_resize] branches on it:

          -2  if_setsize(512, 0, ^setsize_abs, ^setsize_minus)  full height
          -3  if_setsize(0, 0, ^setsize_minus, ^setsize_minus)  full viewport
          else if_setsize(512, 334, ^setsize_abs, ^setsize_abs) locked

      bankmain:infinite (12:0) is widthmode/heightmode=minus so it
      inherits that slot, and [proc,bankmain_size_check] then does
      if_setsize(488, ~min(800, height - 3)) on bankmain:universe.  With
      -1 the bank is pinned to 331px tall on every frame — correct-looking
      in fixed (the viewport IS 512x334) and a small panel adrift in a
      large resizable window.

      rsmod is internally inconsistent here: BankBooth.kt calls
      ifOpenMainSidePair(main, side) and takes the (-1, -1) defaults,
      while PlayerExtensions.openBank() passes (-1, -2).  The CS2 says
      -2 is what produces live behaviour, so -2 is what we send.

      WHATS LEFT
      Deliverable 10 - what's actually left

The handover's 10A-10D labels no longer describe the work, since 10B turned out to be two unrelated things:

Piece	Blocked on
Rune pouch panel 15:16-56, view 3 or 4	Nothing. Write against magic_rune_manager.py, which already owns bh_rune_pouch/divine_rune_pouch. Adds a loadout picker (runepouch_select_container) the looting bag had no counterpart for
League secondinv 15:12-18, view 2	Reading ~league_secondinv_allowed
Prepot device 15:57-93, view 5	Reading ~is_prepot_device and ~prepot_device_loadouts_init; four loadouts
"Empty containers" 12:45 and 192:32	Goes last — depends which containers exist
Coal bag, if1 bit 5	Its storage isn't in the cache at all. Needs a chosen container, not a derivation
"""

import logging
from functools import partial

from api.config import refs
from api.bank import bank_item_forms, bank_storage, bank_transactions
from api.bank.bank_transactions import VARBIT_WITHDRAW_NOTES
from api.bank.bank_storage import (
    BANK_DEFAULT_CAPACITY, BANK_PURCHASABLE_CAPACITY,
)
from engine.events.event_bus import EventBus, PluginScript
from engine.game.inv import (INV_BANK, INV_WORN, _get_inv, get_inv,
                             inv_send, inv_send_stop)
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (count_dialog,
                                      if_open_main_side_pair,
                                      if_set_events, if_set_text, mes,
                                      run_client_script)
from api.script.script_dsl import (on_if_button_id, on_if_close_id,
                                   on_op_loc_generic,
                                   on_op_npc_generic)

from . import (bank_fillers, bank_incinerator, bank_looting_bag,
               bank_placeholders, bank_reorder, bank_settings, bank_side_ops,
               bank_side_view, bank_storage_popup, bank_tabs, bank_tutorial, bank_worn,
               deposit_box, group_storage, slot_locks)
from .bank_controls import (
    CS2_MESLAYER_CLOSE, MESLAYER_MODE_OBJSEARCH,
    VARBIT_QUANTITY_TYPE, VARBIT_REQUESTED_QUANTITY,
    _ALL, _DIALOG_TITLE, _OP_EXAMINE_SIDE, _OP_SLOTS, _WITHDRAW_FIXED, _examine,
    _last_x_qty, _leftclick_qty, _on_note_toggle, _on_quantity_button,
    _on_swap_insert_toggle, _ops,
)

logger = logging.getLogger("rsprox.content.bank")

# symbols/interface.sym — 12 bankmain, 15 bankside
IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

# symbols/component.sym.  All three are `type=layer` with no static
# `events=` in the .if3 — dynamic containers whose children are
# cc_create'd at runtime, so every one needs a grant.
COMP_BANK_ITEMS = refs.components.bankmain_items     # bankmain:items   — the bank grid
COMP_SIDE_ITEMS = refs.components.bankside_items      # bankside:items   — backpack grid

# Bulk deposit buttons.  All three declare events=2 in bankmain.if3,
# so they send without a grant.
#   12:45 depositcontainers "Empty containers" — looting bag / rune
#         pouch, out of scope.
COMP_NOTE = refs.components.bankmain_note.child                 # bankmain:note  "Enable/Disable Notes"
COMP_DEPOSIT_INV = refs.components.bankmain_depositinv.child          # bankmain:depositinv  "Deposit inventory"

# rsmod bank_components.confirmation_overlay_target = "bankmain:popup".
COMP_POPUP = refs.components.bankmain_popup         # bankmain:popup

# bankmain:swap_insert.  events=2 (Op1) — no grant.  The .if3's
# `onop=bankmain_depositall(...)` is a static default that
# [proc,bankmain_swapinsert] replaces at runtime; that clientscript
# only flashes the graphic and writes nothing.
COMP_SWAP_INSERT = refs.components.bankmain_swap_insert.child

# Header fraction: occupied (12:5) / line (12:6) / capacity (12:8).
# 12:5 is set CLIENT-side by [proc,bankmain_finishbuilding]
# (`if_settext(tostring($int14), $component7)`), so only the capacity
# half is ours.
COMP_CAPACITY_TEXT = refs.components.bankmain_capacity        # bankmain:capacity
COMP_CAPACITY_LAYER = refs.components.bankmain_capacity_layer       # bankmain:capacity_layer
COMP_TOOLTIP = refs.components.bankmain_tooltip            # bankmain:tooltip

# rsmod ClientScripts.tooltip:
#   runClientScript(1495, text, container.packed, tooltip.packed)
CS2_TOOLTIP = refs.client_scripts.bank_capacity_explanation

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

# ── quantity buttons ──────────────────────────────────────────────
# 12:29/31/33/35/37.  ALL FIVE already declare `events=` in
# bankmain.if3 (2 = Op1; 6 = Op1|Op2 on X), so they need NO grant —
# adding one would be the Part 4.2 mistake.
#
# Mode numbers come from [proc,bankmain_quantity_buttons]'s
# if_setonop("bankmain_quantity_op(..., N)", $componentN) calls, read
# against bankmain_init's onload argument order.
COMP_QUANTITY = {
    refs.components.bankmain_quantity1.child: 0,     # quantity1
    refs.components.bankmain_quantity5.child: 1,     # quantity5
    refs.components.bankmain_quantity10.child: 2,     # quantity10
    refs.components.bankmain_quantityx.child: 3,     # quantityx
    refs.components.bankmain_quantityall.child: 4,     # quantityall
}
COMP_QUANTITY_X = refs.components.bankmain_quantityx.child

def _grant_bank_events(session, bank, backpack):
    """[rsmod BankOpenScript.setBankIfEvents]

    Runtime grants, not login-time _EVENT_TABLE rows: the grid range is
    the CONTAINER'S size, which is per-player state, so it cannot be a
    boot-time constant.  rsmod grants these from onIfOpen(bank_side)
    for the same reason.

    IF_SETEVENTS controls whether the client SENDS the server a packet.
    It does not create the menu entry — cc_setop already did that,
    client-side.  So "the menu appeared" does not mean the grant
    worked, and "nothing happened" does not mean it didn't.  The only
    evidence either way is an IF_BUTTONX line in the log.

    Ranges are end-INCLUSIVE, matching rsmod (`start = range.first`,
    `end = range.last`) and the existing _EVENT_TABLE rows.  Both wire
    fields are 16-bit, so 1409 is comfortably in range.
    """
    if_set_events(session, COMP_BANK_ITEMS,
                  0, bank.size - 1, _MASK_BANK_ITEMS)
    if_set_events(session, COMP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_SIDE_ITEMS)
    bank_tabs.grant_events(session, bank)

    bank_worn.grant_events(session, backpack)

    bank_incinerator.grant_events(session, bank)

    # DELIBERATELY NOT GRANTED (rsmod does, out of scope):
    #   bankmain:items  lastIndex+10..+18 (Op1) — not a drag range,
    #                   and nothing routes it yet.
    #   bankside:lootingbag_items 15:11, league inv, prepot device
    #   bankmain:dropdown_content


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


def _on_deposit_inventory(session, server):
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

    The slot is re-read inside deposit(), so a bank change while the
    dialog was open cannot move the wrong item — same guarantee rsmod
    gets from re-reading `inventory[slot]` after its coroutine resumes.
    The obj could still have CHANGED in that slot; rsmod doesn't check
    that either.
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


def _on_side_op(session, server, equip_ctx, op, sub):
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
#   10  Placeholder         — handled in _on_main_op: withdraw all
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


def is_bank_open(session):
    return IFACE_BANKMAIN in (getattr(session, "open_modal_ifaces", None) or ())


def _on_main_op(session, server, op, sub):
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
            BANK_ITEM_OP_EVENT, EventBus.compose_key(entry[0], op),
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


def _send_capacity(session):
    """[rsmod BankOpenScript.onBankOpen — ifSetText + tooltip]

    Only the capacity half of the header.  The occupied count (12:5)
    is written by the client in [proc,bankmain_finishbuilding] on
    every rebuild, so sending it would be redundant and would fight
    the client on the next inv transmit.
    """
    capacity = bank_storage.bank_capacity(session)
    if_set_text(session, COMP_CAPACITY_TEXT, str(capacity))
    run_client_script(
        session, CS2_TOOLTIP,
        f"Members' capacity: {BANK_DEFAULT_CAPACITY}<br>"
        f"A banker can sell you up to "
        f"{BANK_PURCHASABLE_CAPACITY} more.",
        pack_combined(*COMP_CAPACITY_LAYER),
        pack_combined(*COMP_TOOLTIP))


def open_bank(session, server):
    """[rsmod Player.openBank + BankOpenScript.onBankOpen]

    getOrPut the container, open both panels, grant events, populate
    the side-op masks, transmit.  Order matches rsmod's onBankOpen,
    which runs setBankIfEvents and setBanksideExtraOps before
    startInvTransmit.

    `server` is threaded from startup rather than read off the
    session — session.server does not exist (nothing in the tree
    references it, and it is not in PlayerSession.ENTITY_ATTRS).
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)
    # bank_viewcontainer is a varbit on bankcert, so it rides the varps
    # map into the save file and a bag view left open at logout is
    # still 1 here.
    #
    # THE FLUSH MUST PRECEDE THE OPEN.  bankside.if3 15:0 carries
    # onload=bankside_init, and [clientscript,bankside_init] calls
    # ~bankside_switchview at load — reading %bank_viewcontainer at
    # that instant — then registers its vartransmit hook on the NEXT
    # line.  set_varbit only marks varp 115 dirty, and
    # if_open_main_side_pair writes straight to the socket, so
    # flushing afterwards showed the bag panel at load and corrected
    # it a moment later: the panel visibly opened and closed.
    #
    # Same trap as CS2 3413 in bank_tutorial._tutorial_show_page and %if1..%if4 in
    # open_group_storage.  Any varp an onload hook reads has to be on
    # the wire before IF_OPENSUB.
    bank_side_view.set_view(session, bank_side_view.VIEW_ITEMS)
    _flush_varps(session)
    # transparency -2, NOT the -1 default — see the module docstring.
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE,
                           colour=-1, transparency=-2)
    _grant_bank_events(session, bank, backpack)
    _send_capacity(session)
    bank_side_ops.refresh_side_ops(session, server)
    # rsmod queues this a tick after opening (BankOpenScript.kt:82,
    # queue(bank_compress, 1)) to escape the interface-open protected
    # access; nothing here needs that, so it runs inline — before the
    # transmit, so the client draws the repaired state.
    bank_storage.compress_bank(session, bank)
    # The worn panel starts hidden and the view toggle is entirely
    # client-side, so there is no event telling us it opened — the
    # texts have to be right before it can be shown.
    combat = getattr(server, "combat_system", None)
    bank_worn.send_bonuses(session, getattr(combat, "equip_ctx", None)
                           if combat else None)
    inv_send(session, bank)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] bank opened "
                f"({bank.occupied_space()}/{bank.size} used)")


def _on_bank_close(session):
    """[rsmod BankOpenScript.onBankClose, BankOpenScript.kt:76-83]

    The item-search input is a mes-layer the BANK opened, so it goes
    when the bank does — closing the interface out from under it would
    otherwise strand it in the chatbox.

    stopInvTransmit first, then mesLayerClose — rsmod's order
    (BankOpenScript.kt:77-78).  The client drops its cached bank on
    the stop; open_bank's inv_send resends it in full.

    rsmod also queues the compress pass here; bank_storage.compress_bank runs on
    open instead, which covers the same ground one tick later.
    """
    inv_send_stop(session, get_inv(session, INV_BANK))
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)
    bank_tutorial.on_bank_closed(session)


def _deposit_box_actions():
    """Bind the existing shared operations without a reverse interface import."""
    return deposit_box.DepositBoxActions(
        deposit=deposit,
        deposit_inventory=_on_deposit_inventory,
        deposit_worn=partial(bank_worn.on_deposit_worn, deposit_all=deposit_all),
        worn_slot_op=partial(bank_worn.on_worn_slot_op,
                             refresh_side_ops=bank_side_ops.refresh_side_ops),
        side_extra_op=bank_side_ops.on_side_extra_op,
        refresh_side_ops=bank_side_ops.refresh_side_ops,
        drag_side_grid=partial(bank_reorder.on_drag_side_grid,
                               refresh_side_ops=bank_side_ops.refresh_side_ops),
        setting_toggle=partial(bank_settings.on_setting_toggle,
                               refresh_side_ops=bank_side_ops.refresh_side_ops),
    )


class BankOpenScript(PluginScript):
    def startup(self, bus, server):
        # Handlers are published with keyword args and differ between
        # the two paths — loc gets (session, dispatcher, info), npc gets
        # (session, npc, info) plus interaction/tick.  `**_` absorbs
        # both, so one shape serves.
        # EquipCtx first — several handlers below capture it.  Read the
        # same way the API inventory scripts do; combat_system is
        # built at game_server.py:711, before load_plugins at :945.
        combat = getattr(server, "combat_system", None)
        equip_ctx = getattr(combat, "equip_ctx", None) if combat else None
        if equip_ctx is None:
            logger.warning("bank: no EquipCtx — 'Deposit worn items' "
                           "and the Wear side-op will not work")

        for _op in _OP_SLOTS:
            on_op_loc_generic(bus, _op, "bank",
                              lambda session, _s=server, **_:
                                  open_bank(session, _s))
            on_op_npc_generic(bus, _op, "bank",
                              lambda session, _s=server, **_:
                                  open_bank(session, _s))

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
                            _on_side_op(session, _s, _c, op, sub))

        # bankmain:items — withdraw.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_main_op(session, _s, op, sub))

        # Quantity buttons.  No grants — all five carry static
        # `events=` in bankmain.if3 already.
        for _child, _mode in COMP_QUANTITY.items():
            on_if_button_id(bus, IFACE_BANKMAIN, _child,
                            lambda session, op=1, _m=_mode, **_:
                                _on_quantity_button(session, _m, op))

        # Notes toggle.  events=2 in bankmain.if3 — no grant.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_NOTE,
                        lambda session, **_: _on_note_toggle(session))

        bank_settings.register_handlers(bus, server, bank_side_ops.refresh_side_ops)

        bank_placeholders.register_handlers(bus, server)
        slot_locks.register_handlers(bus, COMP_POPUP)

        bank_tabs.register_handlers(bus, server)

        bank_reorder.register_handlers(bus, server, bank_side_ops.refresh_side_ops)

        # Swap/insert toggle.  events=2 in bankmain.if3 — no grant.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_SWAP_INSERT,
                        lambda session, op=1, **_:
                            _on_swap_insert_toggle(session, op))

        bank_worn.register_handlers(bus, server, equip_ctx, deposit=deposit,
                                    refresh_side_ops=bank_side_ops.refresh_side_ops)
        bank_reorder.register_worn_handler(bus, server, bank_side_ops.refresh_side_ops)

        bank_fillers.register_handlers(bus, server)

        bank_incinerator.register_handlers(bus, server)

        deposit_box.register_handlers(bus, server, equip_ctx, _deposit_box_actions())

        bank_tabs.register_search_handler(bus)

        # rsmod onIfClose(bank_main).  Fired from the CLOSE_MODAL
        # branch in player_input_process.
        on_if_close_id(bus, IFACE_BANKMAIN,
                       lambda session, **_: _on_bank_close(session))

        on_if_button_id(bus, IFACE_BANKMAIN, COMP_DEPOSIT_INV,
                        lambda session, _s=server, **_:
                            _on_deposit_inventory(session, _s))
        bank_worn.register_deposit_handler(bus, server, equip_ctx,
                                           deposit_all=deposit_all)

        bank_looting_bag.register_handlers(bus, server, deposit_all=deposit_all)

        # ── storage popup tab + tutorial ─────────────────────────
        # Preserve the original order; the tutorial owns its button
        # and overlay registrations.
        bank_tutorial.register_open_handler(bus, server)
        bank_storage_popup.register_popup_handlers(bus, server)
        group_storage.register_handlers(bus, server, open_bank)
        bank_storage_popup.register_potionstore_handler(bus)

        bank_tutorial.register_overlay_handlers(bus, server, open_bank)

        logger.info("BankOpenScript: 'Bank' op registered on loc and "
                    "npc slots 1-5 (booths use op2, bankers op3); "
                    "deposit on 15:3, withdraw on 12:12 "
                    f"(examine op {OP_EXAMINE_BANK}, confirmed by "
                    f"click); side-op masks on varps "
                    f"{bank_side_ops.VARP_IF2_WEAR}/{bank_side_ops.VARP_IF3_CONSUMABLE}")