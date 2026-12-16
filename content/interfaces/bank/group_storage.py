"""Revision-243 group-storage interface (724/725).

Owns the entry gate, modal lifecycle, component events, staged backpack mirror
and transaction feedback. The existing per-player write-through model lives
in api.bank.group_storage; opening the personal bank is injected at registration
so the two interface modules do not depend on each other.

Ownership reference: TSPS main 7b4e860766b7f15a7c11542d6cd4631ba12e13fd,
GroupStorage.plugin.js and groupstorage/{Buttons,View,Access}.GroupStorage.js.
The TSPS access/session model is deliberately not substituted here.
"""

import logging

from api.config import refs
from api.bank import group_storage as transactions
from api.bank.group_storage import GROUP_STORAGE_SLOTS
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (close_modals, count_dialog,
                                      if_open_main_side_pair, if_set_events,
                                      mes, run_client_script)
from api.script.interface_script_event_extensions import on_if_close
from api.script.script_dsl import on_if_button_id, on_if_drag
from engine.game.inv import (INV_GROUP_STORAGE, INV_PLAYER_TEMP, _get_inv,
                             get_inv, inv_send)
from .bank_controls import (
    CS2_MESLAYER_CLOSE, MESLAYER_MODE_OBJSEARCH, VARBIT_INSERT_MODE,
    _ALL, _DIALOG_TITLE, _OP_EXAMINE_SIDE, _WITHDRAW_FIXED, _examine,
    _last_x_qty, _leftclick_qty, _on_note_toggle, _on_quantity_button,
    _on_swap_insert_toggle, _ops,
)

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_GIM_STORAGE = refs.components.bankmain_gim_storage.child          # bankmain:gim_storage         events=2

# basevar magic_carpet_var, bits 3-5.  [proc,is_group_iron] is
# literally `%ironman = 4 | %ironman = 5 | %ironman = 6`.
VARBIT_IRONMAN = refs.varbits.ironman
_GROUP_IRONMAN_MODES = (4, 5, 6)

# ── group storage ─────────────────────────────────────────────────
# symbols/interface.sym.  A main/side pair like 12/15, opened from
# 12:125 gim_storage or 12:52 op2.  rsmod implements none of this —
# grep for shared_bank across the tree is empty — so the rev-239 CS2
# is the only source.
IFACE_SHARED_BANK = refs.interfaces.shared_bank
IFACE_SHARED_BANK_SIDE = refs.interfaces.shared_bank_side

# Both are bare type=layer with no static events= — the only two
# components on either interface that need a grant.  Everything else
# on 724 declares events=2 in shared_bank.if3.
COMP_GROUP_ITEMS = refs.components.shared_bank_items        # shared_bank:items
COMP_GROUP_SIDE_ITEMS = refs.components.shared_bank_side_items    # shared_bank_side:items

COMP_GROUP_CLOSE = refs.components.shared_bank_close.child                # events=2, op1=*
COMP_GROUP_MAIN_BANK = refs.components.shared_bank_main_bank.child            # events=2, op1=* "Back to bank"
COMP_GROUP_UNLOCKS = refs.components.shared_bank_storage_unlocks.child             # events=2, op1="Storage Unlocks"
COMP_GROUP_COMPRESS = refs.components.shared_bank_compress.child            # events=2, op1="Shuffle items up"
COMP_GROUP_SEARCH = refs.components.shared_bank_search.child              # events=2, op1="Search"
COMP_GROUP_DEPOSIT_INV = refs.components.shared_bank_depositinv.child         # events=2, op1="Deposit inventory"
COMP_GROUP_SWAP_INSERT = refs.components.shared_bank_swap_insert.child         # events=2, op1=*
COMP_GROUP_NOTE = refs.components.shared_bank_note.child                # events=2, op1=*
COMP_GROUP_SAVE = refs.components.shared_bank_save_button.child                # events=2, op1="Save"
COMP_GROUP_POPUP = refs.components.shared_bank_popup        # shared_bank:popup — overlay anchor

# [clientscript,shared_bank_init] reads all four at onload.  THESE ARE
# VARPS 261-264 — the same four bank_side_ops.refresh_side_ops writes as the
# bankside extra-op bit masks (VARP_IF1_SPECIAL and friends), reused
# here with completely different meanings.  Safe only because 724/725
# replace 12/15 in the modal slots and open_bank re-runs
# bank_side_ops.refresh_side_ops on the way back.  Deliverable 10 must not assume
# it owns these.
VARP_GROUP_COUNT = refs.varps.if1      # %if1 — occupied count in the header
VARP_GROUP_ACCESS = refs.varps.if2     # %if2 — 0 view / 1 deposit / 2 full
VARP_GROUP_SLOTS = refs.varps.if3      # %if3 — unlocked slots; cell count AND text
VARP_GROUP_SHOW_BACK = refs.varps.if4  # %if4 — 1 shows "Back to bank" on 724:9

# [proc,shared_bank_drawcap]'s branches: <1 renders "View only",
# <2 "Deposit only", else the count.  The wiki's "only one player can
# access it at a time" is what this gates; solo, the only player
# always holds it.
GROUP_ACCESS_FULL = 2

# symbols/varbit.sym.  NO clientscript writes it — only
# [proc,shared_bank_closebutton] reads it, to relabel 724:3 to "Save
# and Close" and swap its op to opsound (i.e. hand the close to the
# server).  Held at 0 so the close keeps the standard
# closebutton_click path; see the module note on write-through.
VARBIT_GROUP_HASEDITED = refs.varbits.gim_shared_bank_hasedited

# [proc,shared_bank_drawitem].  Ops 1-8 are byte-identical to
# bankmain's, so _WITHDRAW_FIXED and _leftclick_qty are reused.  Ops 9
# (charges) and 10 (placeholder) do NOT exist here, and Examine moves
# from 11 to 10.
GROUP_OP_X = 6
GROUP_OP_ALL = 7
GROUP_OP_ALL_BUT_1 = 8
GROUP_OP_EXAMINE = 10

# [proc,shared_bank_side_drawitem].  NOT bankside's numbering —
# _DEPOSIT_FIXED is {3: 1, 4: 5, 5: 10, 8: _ALL} and this is not, and
# there is no Deposit-All-but-1.
_GROUP_DEPOSIT_FIXED = {2: 1, 3: 5, 4: 10}
GROUP_SIDE_OP_X = 6
GROUP_SIDE_OP_ALL = 7


def _on_gim_storage(session, server, op):
    """Op1 on 12:125 gim_storage, and op2 on 12:52.

    [proc,script5300] sets the op text and binds NO if_setonop, so
    this op is entirely server-side.  It only exists on a group
    ironman: script5300 clears the ops and script9219 if_sethides the
    component unless ~is_group_iron, which is %ironman in (4, 5, 6).

    rsmod implements no group storage, so the rev-239 CS2 is the only
    source — see bank_group_storage_a_v1.md for the derivation.
    close_modals first because open_group_storage opens into the same
    two modal slots bankmain and bankside occupy.
    """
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
# DragTarget matters because both [clientscript,shared_bank_reorder]
# and [clientscript,shared_bank_side_reorder] only REDRAW the affected
# cells — neither writes the inv.  The client's move is optimistic and
# the server performs the real one, so without the grant the display
# and the container diverge until the next transmit.


def _group_send(session, storage, backpack):
    """Transmit both containers the shared bank reads.

    inv_player_temp (660) is kept as a straight mirror of inv 93
    rather than a staged copy — see the write-through note.  Only
    changed slots are written so Inv.modified stays meaningful and
    partial transmit keeps working.
    """
    staged = get_inv(session, INV_PLAYER_TEMP)
    for i in range(staged.size):
        want = backpack[i] if i < backpack.size else None
        if staged[i] != want:
            staged[i] = want
    inv_send(session, storage)
    inv_send(session, staged)
    session.varps.set_varp(VARP_GROUP_COUNT, storage.occupied_space())


def _send_group_transfer_feedback(session, result):
    """Replay feedback before updating storage and the staged backpack."""
    for message in result.messages:
        mes(session, message)
    if result.refresh:
        _group_send(session, result.storage, result.backpack)


def _group_withdraw(session, server, slot, count):
    """724:10 — group storage into the backpack."""
    _send_group_transfer_feedback(session, transactions.withdraw(session, server, slot, count))


def _group_deposit(session, server, slot, count):
    """725:0 — backpack into group storage."""
    _send_group_transfer_feedback(session, transactions.deposit(session, server, slot, count))


def _on_group_grid_op(session, server, op, sub):
    """Op on 724:10.  [proc,shared_bank_drawitem]'s table."""
    storage = get_inv(session, INV_GROUP_STORAGE)
    if not 0 <= sub < GROUP_STORAGE_SLOTS:
        return

    if op == GROUP_OP_EXAMINE:
        _examine(session, server, storage, sub)
        return
    if op == 1:
        _group_withdraw(session, server, sub, _leftclick_qty(session))
        return
    if op in _WITHDRAW_FIXED:
        _group_withdraw(session, server, sub, _WITHDRAW_FIXED[op])
        return
    if op == 5:
        _group_withdraw(session, server, sub, _last_x_qty(session))
        return
    if op == GROUP_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda amount, _sl=sub, _s=server:
                         _group_withdraw(session, _s, _sl, amount))
        return
    if op == GROUP_OP_ALL:
        _group_withdraw(session, server, sub, _ALL)
        return
    if op == GROUP_OP_ALL_BUT_1:
        entry = storage[sub]
        if entry is not None and entry[1] > 1:
            _group_withdraw(session, server, sub, entry[1] - 1)
        return
    logger.info(f"[{session.username}] group storage: unhandled grid "
                f"op {op} sub={sub}")


def _on_group_side_op(session, server, op, sub):
    """Op on 725:0.  [proc,shared_bank_side_drawitem]'s table — NOT
    bankside's, and with no Deposit-All-but-1."""
    backpack = _get_inv(session)
    if not 0 <= sub < backpack.size:
        return

    if op == GROUP_SIDE_OP_ALL:
        _group_deposit(session, server, sub, _ALL)
        return
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, backpack, sub)
        return
    if op == 1:
        _group_deposit(session, server, sub, _leftclick_qty(session))
        return
    if op in _GROUP_DEPOSIT_FIXED:
        _group_deposit(session, server, sub, _GROUP_DEPOSIT_FIXED[op])
        return
    if op == 5:
        _group_deposit(session, server, sub, _last_x_qty(session))
        return
    if op == GROUP_SIDE_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda amount, _sl=sub, _s=server:
                         _group_deposit(session, _s, _sl, amount))
        return
    logger.info(f"[{session.username}] group storage: unhandled side "
                f"op {op} sub={sub}")


def _on_group_deposit_inv(session, server):
    """724:18 "Deposit inventory".  Every occupied backpack slot."""
    backpack = _get_inv(session)
    for slot in range(backpack.size):
        if backpack[slot] is not None:
            _group_deposit(session, server, slot, _ALL)


def _on_group_drag_grid(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder inside 724:10.  [clientscript,shared_bank_reorder]

    Its rule, verbatim:

        if (%bank_insertmode = 0 | $int4 = calc($int2 + 1)
            | $int4 = calc($int2 - 1) | $obj9 = null) { swap }

    NOT bank_reorder._on_drag_main_grid's.  Target-empty sits inside the swap
    condition unconditionally here, where bankmain refuses an insert
    onto empty unless the slot is in the main tab — there are no tabs
    to qualify it with.  Everything tab-shaped in personal-bank reorder
    (extended offsets, bank_storage.move_slot_to_tab, tab_of_slot, the cross-tab
    refusal) has no counterpart on 724 at all.

    No obj verification, for the same reason personal-bank reorder gives:
    the slot is re-read below and the client's claim is never acted on.

    The client refuses drags while searching and the server cannot see
    that state, so a drag mid-search arrives with no client-side move
    behind it.  Every path below ends in _group_send, which corrects
    the display either way.
    """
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
    """Reorder inside 725:0.  [clientscript,shared_bank_side_reorder]

    A plain two-cell swap — that script has NO %bank_insertmode branch,
    which is why this is not bank_reorder.on_drag_side_grid.

    The cells show inv_player_temp, which is a mirror of inv 93, so the
    real move is in the backpack and _group_send re-mirrors.  Writing
    660 directly would be undone by the next mirror pass.
    """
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
    """724:14 "Shuffle items up".

    Server-owned: the component's onop is bankmain_depositall, which is
    only the pressed/unpressed graphic swap, and no clientscript
    compacts anything.

    NOT a port of bank_storage.compress_bank — that is bank_storage.trim_tab over TAB_LAST tabs
    plus TAB_ALL, and there are no tabs here.  A forward-compaction
    preserving order is both the simpler thing and what the op text
    says.
    """
    if op != 1:
        return
    storage = get_inv(session, INV_GROUP_STORAGE)
    if not transactions.compress(storage):
        return
    _group_send(session, storage, _get_inv(session))


def _on_group_close(session):
    """724 closed.  Mirrors _on_bank_close's meslayer half.

    [clientscript,shared_bank_search_toggle] opens the client's search
    entry with ~meslayer_mode11 and the server never learns a search is
    running — ~bankmain_searching is varc.  Closing the interface with
    one open would strand the layer, so the close is unconditional,
    exactly as _on_bank_close does it for 12.

    No inv_send_stop: 659 must keep its transmit state for the next
    open, and 660 is rebuilt from the backpack every send anyway.
    """
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)


def open_group_storage(session, server):
    """Open 724 + 725 over inv 659.

    THE FLUSH IS LOAD-BEARING and for the same reason the tutorial's
    is: shared_bank_init is an `onload=` hook, so it runs the moment
    IF_OPENSUB lands and reads %if1..%if4 as they stand THEN.  Those
    are set_varp writes, which only mark the varp dirty — send them
    first or the client builds the grid from the previous values, and
    on a fresh login that means %if3 = 0 and a bank with no cells.
    """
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
    """724:27 Save.  ~options_bigbutton_init($save_button, "Save",
    "Refresh", b12_full) — two labels, one button.

    Live stages edits against the group's authoritative copy while you
    hold the access lease, and Save commits them.  Writing through
    means there is nothing to commit, so Save IS Refresh: re-transmit
    both containers and clear the dirty flag.  Not a stub — with one
    editor there is no second copy to reconcile.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_GROUP_HASEDITED, 0)
    _group_send(session, get_inv(session, INV_GROUP_STORAGE),
                _get_inv(session))


def _on_group_back_to_bank(session, server, op, open_bank):
    """724:9 main_bank, labelled "Back to bank" when %if4 = 1.

    close_modals first: open_bank opens into the same two modal slots,
    and leaving 724/725 in them would have the client tear down the
    shared bank AFTER the personal bank had already been opened into
    the slot.
    """
    if op != 1:
        return
    close_modals(session)
    open_bank(session, server)
    _flush_varps(session)


def _on_group_unlocks(session, op):
    """724:12 "Storage Unlocks" — interface 743
    gim_shared_bank_unlocks.

    The unlock tasks, their slot rewards and the five-week eligibility
    gate are group-account state this server has none of, and
    GROUP_STORAGE_SLOTS is flat 200 — the cap — so there is nothing
    left to unlock and nothing for 743 to show.  The message is
    invented; live says something else.
    """
    if op != 1:
        return
    mes(session, f"All {GROUP_STORAGE_SLOTS} group storage slots are "
                 f"already unlocked.")


def register_handlers(context, server, open_bank):
    """Register in the original BankOpenScript startup order."""
    bus = context.event_bus
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_GIM_STORAGE,
                    lambda session, op=1, _s=server, **_:
                        _on_gim_storage(session, _s, op))

    # ── group storage (724 / 725) ────────────────────────────
    # Only the two grids need grants; every other component on
    # 724 declares events=2 in shared_bank.if3.
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_ITEMS[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        _on_group_grid_op(session, _s, op, sub))
    on_if_button_id(bus, IFACE_SHARED_BANK_SIDE,
                    COMP_GROUP_SIDE_ITEMS[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        _on_group_side_op(session, _s, op, sub))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_DEPOSIT_INV,
                    lambda session, _s=server, **_:
                        _on_group_deposit_inv(session, _s))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SAVE,
                    lambda session, op=1, _s=server, **_:
                        _on_group_save(session, _s, op))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_MAIN_BANK,
                    lambda session, op=1, _s=server, **_:
                        _on_group_back_to_bank(session, _s, op, open_bank))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_UNLOCKS,
                    lambda session, op=1, **_:
                        _on_group_unlocks(session, op))

    # 724 reuses bankmain's own procs for these three, against the
    # same varbits — ~bankmain_swapinsert, ~bankmain_itemnote and
    # ~bankmain_quantity_buttons are all called from
    # [clientscript,shared_bank_init] — so the existing handlers
    # serve unchanged.
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_NOTE,
                    lambda session, **_: _on_note_toggle(session))
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SWAP_INSERT,
                    lambda session, op=1, **_:
                        _on_swap_insert_toggle(session, op))
    # NOT COMP_QUANTITY — 724's quantity children sit two higher
    # than bankmain's.  component.sym:
    #   bankmain     29 quantity1 .. 37 quantityall
    #   shared_bank  31 quantity1 .. 39 quantityall
    # The modes are the same 0..4 in the same order, and
    # QUANTITY_MODE_X = 3 lands on 724:37 quantityx, which is what
    # routes the "Set custom quantity" op2 branch.
    for _child, _mode in ((31, 0), (33, 1), (35, 2),
                          (37, 3), (39, 4)):
        on_if_button_id(bus, IFACE_SHARED_BANK, _child,
                        lambda session, op=1, _m=_mode, **_:
                            _on_quantity_button(session, _m, op))

    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_COMPRESS,
                    lambda session, op=1, _s=server, **_:
                        _on_group_compress(session, _s, op))

    # 724:16 search is entirely client-side — shared_bank_search
    # _toggle runs meslayer_mode11 and shared_bank_update, and both
    # ~bankmain_searching and ~bankmain_filterstring are varc the
    # server cannot read.  It still has events=2, so the click
    # arrives; there is nothing to do with it.  NOT
    # bank_tabs._on_search_toggle, whose only action is zeroing
    # bank_currenttab, and 724 has no tabs.
    on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SEARCH,
                    lambda session, **_: None)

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

    on_if_close(context, IFACE_SHARED_BANK, lambda event: _on_group_close(event.player))

    # 724:8 countdown gets no code.  It is a bare type=layer with
    # no events, no onload and no op, and shared_bank_init never
    # calls [clientscript,shared_bank_init_timer] (CS2 5265) — the
    # server drives that timer or the layer stays empty.  It is the
    # access lease: how long you hold exclusive access before
    # another member can take it.  With one member there is no
    # second claimant, so never running 5265 is the correct
    # behaviour rather than a gap.
