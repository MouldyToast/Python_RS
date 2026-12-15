"""Bank deposit and withdrawal transactions; no interface or network output.

The caller replays the returned feedback in the original order. In particular,
a failed metadata deposit can still refresh both containers, an empty clicked
slot resyncs only its source, and bulk callers decide when to send inventories.
"""

from dataclasses import dataclass

from api.bank import bank_item_forms, bank_storage
from api.bank.bank_storage import MAX_STACK_SIZE
from api.config import refs
from engine.game.inv import INV_BANK, INV_INVENTORY, Inv, _get_inv, get_inv, inv_add
from engine.game.item import item_meta

# Shared bank settings, used by both transaction checks and interface toggles.
# bank_locked_slots: bits 0-27 per backpack slot; bit 30 ignores locks.
VARP_BANK_LOCKED_SLOTS = refs.varps.bank_locked_slots
VARBIT_LOCKS_IGNORE = refs.varbits.bank_side_slot_ignoreinvlocks
BANK_LOCK_SLOTS = 28
# bankcert bit 0 (alongside the current tab); prayer26 bit 29.
VARBIT_WITHDRAW_NOTES = refs.varbits.bank_withdrawnotes
VARBIT_LEAVE_PLACEHOLDERS = refs.varbits.bank_leaveplaceholders


@dataclass(frozen=True)
class TransferResult:
    """Feedback for a clicked-slot transaction, including the original containers."""

    backpack: Inv
    bank: Inv
    messages: tuple[str, ...] = ()
    refresh_both: bool = False
    resync_source: bool = False


def slot_locked(session, inv, slot):
    """Whether bulk deposit should skip this slot.
    [proc,bank_side_locked_slot] + [proc,script7794]

    script7794 returns false for any inv but 93, so locking is a
    backpack-only rule — the worn deposit and the bank grid are
    untouched by it.
    """
    if inv.inv_id != INV_INVENTORY:
        return False
    if session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0:
        return False
    locked = session.varps.get_varp(VARP_BANK_LOCKED_SLOTS)
    return bool(locked & (1 << slot)) if 0 <= slot < BANK_LOCK_SLOTS \
        else False


def deposit_one(session, server, from_inv, slot):
    """Move one slot of an arbitrary container into the bank.

    deposit() reads the backpack by name and caps by the backpack's
    total of that obj, neither of which suits a worn slot.  This is
    deposit_all's inner body for a single slot, so it goes through
    bank_storage.bank_place and lands in the selected tab like everything else.

    Return (whether moved, optional failure message).
    """
    entry = from_inv[slot] if 0 <= slot < from_inv.size else None
    if entry is None:
        return False, None
    obj_id, count = entry
    banked_id = bank_item_forms.uncert(server, obj_id)
    bank = get_inv(session, INV_BANK)
    target = bank_storage.bank_place(session, server, bank, banked_id,
                         bank_storage.bank_capacity(session), separate=bool(item_meta(entry)))
    if target is None:
        return False, "You don't have enough space in your bank account."
    existing = bank[target]
    have = existing[1] if existing is not None else 0
    if have + count > MAX_STACK_SIZE:
        return False, "You already have a full stack of that item in the bank."
    bank[target] = entry if item_meta(entry) else (banked_id, have + count)
    from_inv[slot] = None
    return True, None


def deposit(session, server, slot, count):
    """Move up to `count` of the obj in backpack `slot` into the bank.
    [rsmod BankInvScript.invDeposit]

    `count` is a REQUEST, capped by how many of that obj the backpack
    holds in total — not by the clicked slot
    (objtx Transaction.kt:434, `min(from.totalCount(obj.id), count)`).
    Deposit-5 on a non-stackable therefore takes five, spread across
    slots.
    """
    backpack = _get_inv(session)
    bank = get_inv(session, INV_BANK)

    if not 0 <= slot < backpack.size:
        return TransferResult(backpack, bank)
    entry = backpack[slot]
    if entry is None:
        return TransferResult(backpack, bank, resync_source=True)

    obj_id = entry[0]
    total = sum(s[1] for s in backpack if s is not None and s[0] == obj_id)
    count = min(count, total)
    if count < 1:
        return TransferResult(backpack, bank)

    if any(s is not None and s[0] == obj_id and item_meta(s) for s in backpack):
        error = None
        order = [slot] + [i for i in range(backpack.size) if i != slot]
        for i in order:
            if count <= 0:
                break
            entry = backpack[i]
            if entry is not None and entry[0] == obj_id:
                moved, error = deposit_one(session, server, backpack, i)
                if not moved:
                    break
                count -= entry[1]
        messages = (error,) if error is not None else ()
        return TransferResult(backpack, bank, messages, refresh_both=True)

    banked_id = bank_item_forms.uncert(server, obj_id)
    capacity = bank_storage.bank_capacity(session)
    target = bank_storage.bank_place(session, server, bank, banked_id, capacity)
    if target is None:
        return TransferResult(backpack, bank, ("You don't have enough space in your bank account.",))

    existing = bank[target]
    have = existing[1] if existing is not None else 0
    if have + count > MAX_STACK_SIZE:
        return TransferResult(backpack, bank, ("You already have a full stack of that item in the bank.",))

    # Drain the clicked slot first, then ascending.  ASSUMPTION: rsmod
    # passes preferredSlot=fromSlot into simpleTransfer but the order
    # of the remainder was not traced.  Only observable on
    # non-stackables.
    left = count
    order = [slot] + [i for i in range(backpack.size) if i != slot]
    for i in order:
        if left <= 0:
            break
        s = backpack[i]
        if s is None or s[0] != obj_id:
            continue
        take = min(s[1], left)
        rest = s[1] - take
        backpack[i] = (obj_id, rest) if rest > 0 else None
        left -= take

    moved = count - left
    if moved < 1:
        return TransferResult(backpack, bank)
    bank[target] = (banked_id, have + moved)

    return TransferResult(backpack, bank, refresh_both=True)


def deposit_all(session, server, from_inv):
    """Every occupied slot of `from_inv` into the bank.
    [rsmod BankInvScript.depositInventory]

    Moves each slot's exact contents rather than looping deposit(),
    whose count is capped by the source TOTAL of that obj — correct
    for a single click, but it would rescan the container per slot
    here and imply the per-slot counts matter.  rsmod uses a
    whole-container invMoveInv for the same reason.

    Stops at the first item that won't fit, leaving the rest in place.
    Return (whether anything moved, optional failure message).
    """
    bank = get_inv(session, INV_BANK)
    if from_inv.is_empty():
        return False, "You have nothing to deposit."

    capacity = bank_storage.bank_capacity(session)
    moved_any = False
    no_space = False

    # "the bank's standard Deposit options will avoid depositing items
    # from the locked slots" — [clientscript,bank_side_locks_init].
    # Every bulk-deposit entry point routes through here, the deposit
    # box included, so the rule lands once.
    if all(from_inv[s] is None or slot_locked(session, from_inv, s)
           for s in range(from_inv.size)):
        return False, "You have nothing to deposit."

    for slot in range(from_inv.size):
        entry = from_inv[slot]
        if entry is None:
            continue
        if slot_locked(session, from_inv, slot):
            continue
        obj_id, count = entry
        banked_id = bank_item_forms.uncert(server, obj_id)
        target = bank_storage.bank_place(session, server, bank, banked_id, capacity,
                             separate=bool(item_meta(entry)))
        if target is None:
            no_space = True
            break
        existing = bank[target]
        have = existing[1] if existing is not None else 0
        if have + count > MAX_STACK_SIZE:
            no_space = True
            break
        bank[target] = entry if item_meta(entry) else (banked_id, have + count)
        from_inv[slot] = None
        moved_any = True

    error = "You don't have enough space in your bank account." if no_space else None
    return moved_any, error


def withdraw(session, server, slot, count, placehold=False):
    """Move up to `count` out of bank `slot` into the backpack.
    [rsmod BankInvScript.mainInvWithdraw]

    `count` is capped by the CLICKED SLOT's count, not a bank-wide
    total — rsmod uses `obj.count`.  The bank always-stacks, so an obj
    occupies exactly one slot and the two are the same number; the
    asymmetry with deposit (which caps by the backpack total) is real
    and comes from the backpack NOT always-stacking.

    `placehold` is rsmod's transaction flag
    (BankInvScript.kt:163, `alwaysPlacehold || op == Op9`).  Op 9 there
    is op 10 here — rev 239 inserted Configure-Charges at 9.  The
    varbit half is read below rather than by the caller, so every
    entry point honours "Always set placeholders" without repeating
    the check.

    Neither the isPlaceholder nor the bank-filler branch is here:
    rsmod tests both before the op switch, so they live in
    bank_item_ops.on_main_op where a click is intercepted for every op.
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)

    if not 0 <= slot < bank.size:
        return TransferResult(backpack, bank)
    entry = bank[slot]
    if entry is None:
        return TransferResult(backpack, bank, resync_source=True)

    obj_id, held = entry
    count = min(count, held)
    if count < 1:
        return TransferResult(backpack, bank)

    # Withdraw-as-note.  The BANK always stores unnoted, so only what
    # lands in the backpack changes — the slot below is decremented by
    # obj_id either way, keeping this symmetric with deposit's
    # bank_item_forms.uncert.  Notes are stackable, so a noted withdrawal either
    # fits whole or not at all.
    want_notes = bool(session.varps.get_varbit(VARBIT_WITHDRAW_NOTES))
    give_id = obj_id
    if want_notes and not item_meta(entry):
        cert_id = bank_item_forms.cert(server, obj_id)
        if cert_id is not None:
            give_id = cert_id

    # Backpack stack overflow — rsmod's transfer guards this; inv_add
    # would silently wrap.
    existing = sum(s[1] for s in backpack
                   if s is not None and s[0] == give_id)
    if existing + count > MAX_STACK_SIZE:
        return TransferResult(backpack, bank, ("You don't have enough inventory space.",))

    # inv_add already implements "take what fits": stackables merge or
    # claim one free slot, non-stackables fill one slot each and stop.
    moved = inv_add(backpack, server, give_id, count, meta=item_meta(entry))

    if moved < 1:
        return TransferResult(backpack, bank, ("You don't have enough inventory space.",))

    rest = held - moved
    if rest > 0:
        bank[slot] = (obj_id, rest)
    else:
        # Only an emptied slot can take a placeholder, and only if the
        # obj has one — dump.obj gives placeholderlink to 19304 objs,
        # so plenty do not.  A partial withdrawal (moved < count for
        # want of backpack space) leaves rest > 0 and no placeholder,
        # which is right: the stack is still there.
        leave = placehold or bool(
            session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS))
        ph_id = bank_item_forms.placeholder_for(server, obj_id) if leave else None
        if ph_id is not None:
            bank[slot] = (ph_id, 0)     # slot stays occupied
        else:
            bank[slot] = None
            bank_storage.bank_slot_freed(session, bank, slot)

    # rsmod messages AFTER a successful transfer — the item still
    # comes out, unnoted, and the player is told why.
    messages = []
    if want_notes and give_id == obj_id:
        messages.append("This item cannot be withdrawn as a note.")

    if moved < count:
        messages.append("You don't have enough inventory space to "
                        "withdraw that many.")

    return TransferResult(backpack, bank, tuple(messages), refresh_both=True)
