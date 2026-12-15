"""Personal bank drag routing and shared backpack reordering.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
Bank.ts handleDrag -> dragBankWidget -> moveToTab / moveItem, with
storage-only tab relocation delegated to api.bank.bank_storage.
Retain Python_RS's packed tab rotation, same-tab grid reorder rule,
slot-only validation and existing resync packets rather than TSPS's
different cross-tab moves, tab swaps, search or prompt handling.
Revision 243 CS2 285, 298, 506, 511/512 and extended targets from
bankmain_build_rangewithfiltering (509) define the input paths.
"""

import logging

from api.bank import bank_storage
from api.bank.bank_storage import TAB_ALL, TAB_LAST
from api.script.script_dsl import on_if_drag
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_send
from .bank_controls import VARBIT_INSERT_MODE
from .bank_tabs import TAB_MAIN, EXT_TAB_OFFSET_FIRST, EXT_TAB_OFFSET_LAST

logger = logging.getLogger("rsprox.content.bank")


def _on_drag_to_tab(session, server, sel_sub, tgt_sub, sel_obj):
    """[rsmod BankInvScript.dragIntoTab -> dragMainInvExtendedSlot]

    The only way to create a tab.  [proc,bankmain_tabicon] binds
    cc_setondragcomplete on every icon including the "New tab" slot,
    whose op1 is a bare opsound — so a click cannot do this.

    rsmod (BankInvScript.kt:608-657):

        intoSlots  = intoTab.slotRange
        emptySlot  = first gap in intoSlots            (normally none)
        intoSlot   = emptySlot ?: intoSlots.last
        offset     = 1 if emptySlot is null and fromSlot > intoSlot
        targetSlot = intoSlot + offset
        ... move ...
        fromTab.decreaseSize()
        if emptySlot is null: intoTab.increaseSize()

    An empty tab has an empty range, so intoSlots.last is one BELOW
    its start — with the offset that resolves to the tab's first slot,
    which is exactly where a new tab begins.
    """
    bank = get_inv(session, INV_BANK)
    if not 0 <= sel_sub < bank.size:
        return
    entry = bank[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] tab drop rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, bank)          # rsmod resendSlot — resync
        return

    into_tab = tgt_sub - TAB_MAIN
    if not TAB_ALL <= into_tab <= TAB_LAST:
        return
    if not _move_slot_to_tab(session, bank, sel_sub, into_tab):
        inv_send(session, bank)
        return
    inv_send(session, bank)
    logger.info(f"[{session.username}] bank drag: slot {sel_sub} "
                f"-> tab {into_tab}")


def _move_slot_to_tab(session, bank, sel_sub, into_tab):
    """Move through the bank storage API, preserving the original resync."""
    result = bank_storage.move_slot_to_tab(session, bank, sel_sub, into_tab)
    if result is None:
        # The caller also resends when a move is refused. Keep both
        # original packets for an invalid computed target.
        inv_send(session, bank)
    return result


def _on_drag_tab(session, server, sel_sub, tgt_sub):
    """Reorder tabs by dragging one icon onto another.
    [rsmod BankInvScript.dragTab]

    Both ends are on 12:10, whose DragTarget grant already exists.
    [clientscript,bankmain_dragtab_graphic] and its _text twin only
    flash the icon; the move is ours.  Their guards are reproduced
    below — the client refuses the drag when either end resolves to
    tab 0 or is absent from the used-tab bitmask, so the server that
    accepted it anyway would disagree with what the player saw:

        $int6 = calc($int1 - (9 + 1));
        $int7 = calc($int3 - (9 + 1));
        if ($int6 = 0 | $int7 = 0 | testbit($int4, $int6) = ^false
                                  | testbit($int4, $int7) = ^false) {
            return;
        }

    `testbit(bitmask, n)` is the client's "tab n holds something",
    which is bank_storage.tab_size(n) > 0 here.
    """
    from_tab = sel_sub - TAB_MAIN
    into_tab = tgt_sub - TAB_MAIN
    if not (1 <= from_tab <= TAB_LAST and 1 <= into_tab <= TAB_LAST):
        return                        # main icon, or off the row
    if from_tab == into_tab:
        return
    if bank_storage.tab_size(session, from_tab) == 0 or bank_storage.tab_size(session, into_tab) == 0:
        return

    bank = get_inv(session, INV_BANK)
    bank_storage.reorder_tabs(session, bank, from_tab, into_tab)
    inv_send(session, bank)
    logger.info(f"[{session.username}] bank: tab {from_tab} moved to "
                f"position {into_tab}")


def _on_drag_main_grid(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder inside the bank grid.
    [rsmod dragMainInv; rev243 [clientscript,bankmain_reorder]]

    The client's rules, in its order:

      * a drop on an extended tab slot is a tab move, not a reorder
      * both slots must be in the SAME tab, or the drag is refused —
        the client will not draw a cross-tab reorder, so neither will
        we.  rsmod does allow it; preserve the rev243 client rule.
      * swap when insert mode is off, when the slots are adjacent, or
        when the target is empty and in the main tab
      * otherwise an insert onto an empty slot is refused
      * otherwise shift the range and land on the target

    _on_group_drag_grid is NOT this function with the tabs removed.
    [clientscript,shared_bank_reorder] puts target-empty inside its
    swap condition unconditionally, so 724 has no "insert onto empty is
    refused" branch — the qualifier bankmain applies is `in the main
    tab`, and 724 has no tabs to apply it with.
    """
    bank = get_inv(session, INV_BANK)

    ext_first = bank.size - 1 + EXT_TAB_OFFSET_FIRST
    ext_last = bank.size - 1 + EXT_TAB_OFFSET_LAST
    if ext_first <= tgt_sub <= ext_last:
        into_tab = tgt_sub - ext_first
        if not 0 <= sel_sub < bank.size or bank[sel_sub] is None:
            inv_send(session, bank)
            return
        if not _move_slot_to_tab(session, bank, sel_sub, into_tab):
            inv_send(session, bank)      # rsmod resendSlot
            return
        inv_send(session, bank)
        logger.info(f"[{session.username}] bank drag: slot {sel_sub} "
                    f"-> tab {into_tab} (extended slot {tgt_sub})")
        return

    if not (0 <= sel_sub < bank.size and 0 <= tgt_sub < bank.size):
        return
    if sel_sub == tgt_sub:
        return
    # NO obj verification.  _handle_if_buttond skips it for this
    # packet by design — the server re-reads the slot below and never
    # acts on the client's claim, so the only thing the check can do
    # is reject a drag that was fine.
    entry = bank[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] bank drag rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, bank)
        return

    into_tab = bank_storage.tab_of_slot(session, bank, tgt_sub)
    from_tab = bank_storage.tab_of_slot(session, bank, sel_sub)
    if from_tab != into_tab:
        # [clientscript,bankmain_reorder] refuses this too.
        logger.info(f"[{session.username}] bank drag rejected: "
                    f"slot {sel_sub} is tab {from_tab}, slot "
                    f"{tgt_sub} is tab {into_tab}")
        inv_send(session, bank)
        return

    target = bank[tgt_sub]
    insert = bool(session.varps.get_varbit(VARBIT_INSERT_MODE))
    adjacent = abs(tgt_sub - sel_sub) == 1

    if not insert or adjacent or (target is None
                                  and into_tab == TAB_ALL):
        bank[sel_sub], bank[tgt_sub] = bank[tgt_sub], bank[sel_sub]
    elif target is None:
        # An insert has nothing to shift against.
        logger.info(f"[{session.username}] bank drag rejected: insert "
                    f"onto empty slot {tgt_sub}")
        inv_send(session, bank)
        return
    else:
        moved = bank[sel_sub]
        if sel_sub < tgt_sub:
            for i in range(sel_sub, tgt_sub):
                bank[i] = bank[i + 1]
        else:
            for i in range(sel_sub, tgt_sub, -1):
                bank[i] = bank[i - 1]
        bank[tgt_sub] = moved

    inv_send(session, bank)


def on_drag_side_grid(session, server, sel_sub, tgt_sub, sel_obj, *, refresh_side_ops):
    """Reorder the backpack inside the bank.
    [rsmod dragSideInv -> invMoveToSlot, which is invSwap]

    A plain swap — [clientscript,bankside_reorder] draws the two slots
    exchanged and has no %bank_insertmode branch anywhere in it, so
    the toggle does not reach this grid.

    rsmod re-runs setBanksideExtraOps afterwards; the per-slot masks
    are indexed by slot, so a swap invalidates them.
    """
    backpack = _get_inv(session)
    if not (0 <= sel_sub < backpack.size
            and 0 <= tgt_sub < backpack.size):
        return
    if sel_sub == tgt_sub:
        return
    entry = backpack[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] bankside drag rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, backpack)
        return

    backpack[sel_sub], backpack[tgt_sub] = (backpack[tgt_sub],
                                            backpack[sel_sub])
    inv_send(session, backpack)
    refresh_side_ops(session, server)


def register_handlers(bus, server, refresh_side_ops):
    """Register the four original grid and tab drag pairs in order."""
    # Drag an item from the grid onto a tab icon.  rsmod:
    # onIfModalDrag(main_inventory, tabs).  DragTarget is already
    # in bank_tabs' icon grants, so no new grant.
    on_if_drag(bus, "bankmain:items", "bankmain:tabs",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   _on_drag_to_tab(session, _s, sel_sub, tgt_sub,
                                   sel_obj))

    # Tab icon onto tab icon — reorder.  rsmod:
    # onIfModalDrag(bank_components.tabs).  Same component both
    # ends, so the composed key is tabs/tabs.
    on_if_drag(bus, "bankmain:tabs", "bankmain:tabs",
               lambda session, sel_sub=-1, tgt_sub=-1, _s=server,
               **_:
                   _on_drag_tab(session, _s, sel_sub, tgt_sub))

    # Grid reorder.  DragTarget on 12:12 and 15:3 has been granted
    # since the first bank patch — these drags were already being
    # sent and falling through to a decode log.
    on_if_drag(bus, "bankmain:items", "bankmain:items",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   _on_drag_main_grid(session, _s, sel_sub,
                                      tgt_sub, sel_obj))
    on_if_drag(bus, "bankside:items", "bankside:items",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   on_drag_side_grid(session, _s, sel_sub, tgt_sub, sel_obj,
                                     refresh_side_ops=refresh_side_ops))


def register_worn_handler(bus, server, refresh_side_ops):
    """Register the worn-view backpack pair at its existing position."""
    on_if_drag(bus, "bankside:wornops", "bankside:wornops",
               lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
               _s=server, **_:
                   on_drag_side_grid(session, _s, sel_sub, tgt_sub, sel_obj,
                                     refresh_side_ops=refresh_side_ops))
