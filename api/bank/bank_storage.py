"""Bank capacity, packed tab layout, slot placement and direct item mutations.

The bank interface owns prompts and packet sends. These operations update only
the existing inventory and tab varbits, so services can use them without
loading an interface plugin.
"""

from api.bank.bank_item_forms import is_placeholder, placeholder_for
from api.config import refs
from engine.game.item import item_meta, item_stack

# Maximum signed 32-bit item stack; also the interface's "All" quantity.
MAX_STACK_SIZE = 0x7FFFFFFF

# rsmod bank_constants.default_capacity.  Capacity is server-only
# state — rsmod hides it behind a varbit on a SYNTHETIC varp
# (inv_capacity_65530), absent from the cache, so nothing is sent.
BANK_DEFAULT_CAPACITY = 800
# rsmod bank_constants.purchasable_capacity — tooltip text only; no
# banker dialogue sells it yet.
BANK_PURCHASABLE_CAPACITY = 400

# ── tabs ──────────────────────────────────────────────────────────
# Tab NUMBERS, as opposed to the interface tab-button comsubs:
#   0     "view all items" — slots [sum(tab_1..tab_9), bank.size)
#   1..9  a block of `bank_tab_N` slots, laid end to end from 0
#   15    potion storage — a separate container, not handled here
# [clientscript,bankmain_switchtab] accepts 0..9 and 15 only.
TAB_ALL = 0
TAB_POTIONSTORE = 15
TAB_LAST = 9

# symbols/varbit.sym.  All nine are 13-bit (startbit..endbit spans 13),
# so a tab can hold far more than the 800 cap.
VARBIT_TAB_SIZE = {
    1: refs.varbits.bank_tab_1,   # bank_tab_1   prayer23      bits 0-12
    2: refs.varbits.bank_tab_2,   # bank_tab_2   prayer23      bits 13-25
    3: refs.varbits.bank_tab_3,   # bank_tab_3   prayer25      bits 0-12
    4: refs.varbits.bank_tab_4,   # bank_tab_4   prayer25      bits 13-25
    5: refs.varbits.bank_tab_5,   # bank_tab_5   prayer26      bits 0-12
    6: refs.varbits.bank_tab_6,   # bank_tab_6   prayer26      bits 13-25
    7: refs.varbits.bank_tab_7,   # bank_tab_7   bankdeposit   bits 0-12
    8: refs.varbits.bank_tab_8,   # bank_tab_8   bankdeposit   bits 13-25
    9: refs.varbits.bank_tab_9,   # bank_tab_9   bank_extratab bits 0-12
}

# rsmod bank_varbits.selected_tab.  Lives on `bankcert` bits 4-7,
# alongside bank_withdrawnotes — which is why mirroring it here also
# fixes the note toggle resetting the open tab (see
# bank_settings_toggles_v1.md's shared-varp note).
VARBIT_CURRENT_TAB = refs.varbits.bank_currenttab

# rsmod tracks a bank_tab_main size varbit as well.  It does NOT exist
# in rev-239 dump.varbit — find("bank_tab_main") carries no cache hash
# — and [proc,bank_gettabrange] derives the main tab's end as 1410
# rather than from a count.  Nothing here stores a main-tab size.


def bank_capacity(session):
    return getattr(session, "bank_capacity", None) or BANK_DEFAULT_CAPACITY


def tab_size(session, tab):
    """Item count held by tab 1..9.  0 for the main tab."""
    varbit = VARBIT_TAB_SIZE.get(tab)
    return 0 if varbit is None else session.varps.get_varbit(varbit)


def set_tab_size(session, tab, size):
    varbit = VARBIT_TAB_SIZE.get(tab)
    if varbit is not None:
        session.varps.set_varbit(varbit, max(0, size))


def tab_range(session, bank, tab):
    """(start, end) for a tab — END-EXCLUSIVE.
    [proc,bank_gettabrange], verbatim:

        tab 1      -> (0, %bank_tab_1)
        tab 2..9   -> (sum of the lower tabs, that + %bank_tab_N)
        otherwise  -> (sum of all nine, 1410)

    [proc,bankmain_build] draws a slot when
    `$int25 >= $int38 & $int25 < $int39`, which is what makes the
    upper bound exclusive.  rsmod's slotRange is the same range as an
    inclusive IntRange.
    """
    start = 0
    for n in range(1, TAB_LAST + 1):
        size = tab_size(session, n)
        if n == tab:
            return start, start + size
        start += size
    return start, bank.size


def tab_of_slot(session, bank, slot):
    """Which tab owns `slot`.  [rsmod BankTab.forSlot]

    Returns TAB_ALL for anything at or past the numbered tabs, which
    is the main tab by definition — unlike rsmod's forSlot, this
    cannot return null, because the main tab runs to the container
    end rather than to a tracked size.
    """
    start = 0
    for n in range(1, TAB_LAST + 1):
        size = tab_size(session, n)
        if start <= slot < start + size:
            return n
        start += size
    return TAB_ALL


def current_tab(session):
    tab = session.varps.get_varbit(VARBIT_CURRENT_TAB)
    # 15 is potion storage, a separate container.  Treat it as the
    # main tab for placement rather than indexing off the end.
    return tab if 0 <= tab <= TAB_LAST else TAB_ALL


def compact_empty_tabs(session, from_tab):
    """Pull every tab size down one place from `from_tab`.
    [rsmod BankInvScript.compactEmptyTabs]

    An emptied tab does not linger: tab 3 going empty makes the old
    tab 4 the new tab 3, and tab 9 becomes 0.  The slots themselves
    do not move — the ranges are derived, so re-labelling the sizes
    is the whole operation.
    """
    for n in range(from_tab, TAB_LAST + 1):
        set_tab_size(session, n, tab_size(session, n + 1)
                      if n < TAB_LAST else 0)
    if current_tab(session) > last_used_tab(session):
        session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)


def last_used_tab(session):
    """Highest numbered tab that still holds anything."""
    last = 0
    for n in range(1, TAB_LAST + 1):
        if tab_size(session, n) > 0:
            last = n
    return last


def insert_gap(bank, index):
    """Open `index` by pushing [index, first_free) down one slot.
    [rsmod's rightShift(startSlot = tabSlots.last + 1, shiftCount = 1)]

    Relies on the packing invariant: the free space is one contiguous
    run at the tail, so first_free() is both the lowest empty slot and
    the end of the occupied region.  False if the bank is full.
    """
    free = bank.first_free()
    if free is None or free < index:
        return False
    for i in range(free, index, -1):
        bank[i] = bank[i - 1]
    bank[index] = None
    return True


def trim_tab(session, bank, tab):
    """Compact one tab's range and close the gap it leaves behind.
    [rsmod trimGapsAndReturnTrailingGaps(tab)]

    rsmod runs BankSlots.shiftLeadingGapsToTail over the tab's range,
    counts the trailing gaps that opened, decreases the tab by that
    many, then leftShifts the whole remainder of the bank down by the
    same amount.  Against a dense Python list that is one pass:
    rewrite the range from its own non-empty entries, then pull
    everything above the range down over the shortfall.

    Correct for any number of gaps anywhere in the range — which the
    3A version was not, and which clearing a tab's placeholders needs.

    Returns the number of gaps closed.
    """
    start, end = tab_range(session, bank, tab)
    items = [bank[i] for i in range(start, end) if bank[i] is not None]
    gaps = (end - start) - len(items)
    if gaps <= 0:
        return 0

    write = start
    for entry in items:
        bank[write] = entry
        write += 1
    for i in range(end, bank.size):
        bank[write] = bank[i]
        write += 1
    for i in range(write, bank.size):
        bank[i] = None

    if tab != TAB_ALL:
        set_tab_size(session, tab, tab_size(session, tab) - gaps)
        if tab_size(session, tab) == 0:
            compact_empty_tabs(session, tab)
    return gaps


def bank_slot_freed(session, bank, slot):
    """A slot went empty — close the gap and shrink its tab.
    [rsmod notifySlotUpdate(slot)]

    Called only when the slot really is None.  Leaving a placeholder
    keeps the slot occupied, so neither the tab size nor the packing
    changes — which is why withdraw calls this on the else branch
    only.
    """
    trim_tab(session, bank, tab_of_slot(session, bank, slot))


def collapse_tab(session, bank, tab):
    """Empty a tab into the main tab.  [rsmod BankInvScript.collapseTab]

    rsmod first fills any gaps the main tab has, then bulkShifts the
    remainder to targetTabSlots.last.  Under the packing invariant the
    main tab has no interior gaps, so targetEmptySlots is always empty
    and every item takes the bulkShift path — which makes the whole
    operation "move this block to the end of the occupied region".
    The tabs above it slide down by the block's length; their SIZES
    are unchanged, because a size describes a block, not a position.

    rsmod's closing bookkeeping — trim, two decreaseSize calls,
    compactEmptyTabs — reduces to setting the tab to 0 and relabelling.
    """
    start, end = tab_range(session, bank, tab)
    if end <= start:
        return
    block = [bank[i] for i in range(start, end)]
    rest = [bank[i] for i in range(end, bank.size) if bank[i] is not None]

    write = start
    for entry in rest:
        bank[write] = entry
        write += 1
    for entry in block:
        bank[write] = entry
        write += 1
    for i in range(write, bank.size):
        bank[i] = None

    set_tab_size(session, tab, 0)
    compact_empty_tabs(session, tab)


def remove_all_placeholders(server, bank):
    """Clear placeholder slots without trimming any tab or moving any item.

    Whole-bank release intentionally leaves the gaps and tab sizes in
    place until compress_bank runs on bank reopen. Return the number
    removed; the interface owns the confirmation and inventory send.
    """
    removed = 0
    for i in range(bank.size):
        entry = bank[i]
        if entry is not None and is_placeholder(server, entry[0]):
            bank[i] = None
            removed += 1
    return removed


def remove_tab_placeholders(session, server, bank, tab):
    """Clear every placeholder inside one tab.
    [rsmod BankInvScript.removePlaceholders(tab)]

    Distinct from remove_all_placeholders, which covers the whole bank
    behind a confirmation and leaves gaps until reopen. This one trims
    immediately and has no prompt or sound —
    only rsmod's whole-bank overload plays synths.paper_turn.

    Returns False when the tab held none, so the caller can send
    rsmod's message.
    """
    start, end = tab_range(session, bank, tab)
    if end <= start:
        return False
    removed = 0
    for i in range(start, end):
        entry = bank[i]
        if entry is not None and is_placeholder(server, entry[0]):
            bank[i] = None
            removed += 1
    if removed == 0:
        return False
    trim_tab(session, bank, tab)
    return True


def _drop_index(bank, from_slot, target, target_empty):
    """Where the dragged obj ends up, as a post-removal index.
    [rsmod dragMainInvExtendedSlot's intoSlotOffset + the empty-target
    swap/leftShift branch]

    rsmod runs two branches — shiftInsert when the target holds
    something, swap plus leftShift when it does not.  Against a dense
    list both are pop-then-insert; they differ only in that removing
    a lower slot first shifts an empty higher target down by one.
    """
    if target_empty and from_slot < target:
        return target - 1
    return target


def move_slot_to_tab(session, bank, sel_sub, into_tab):
    """Move one slot into another tab.
    [rsmod BankInvScript.dragMainInvExtendedSlot]

    Reached two ways — a drop on a tab icon (12:10) and a drop on a
    tab's extended slot (12:12, subs lastIndex+19..+28).  rsmod routes
    both here for the same reason.

    True on a move, False for a same-tab drop, None for an out-of-range
    computed destination. The interface preserves the original resync
    for each result; the storage API does not send packets.
    """
    from_tab = tab_of_slot(session, bank, sel_sub)
    if from_tab == into_tab:
        return False

    start, end = tab_range(session, bank, into_tab)
    empty_slot = next((i for i in range(start, end)
                       if bank[i] is None), None)
    into_slot = empty_slot if empty_slot is not None else end - 1
    offset = 1 if (empty_slot is None and sel_sub > into_slot) else 0
    target = into_slot + offset
    if not 0 <= target < bank.size:
        return None

    dest = _drop_index(bank, sel_sub, target, bank[target] is None)
    moved = bank[sel_sub]
    if sel_sub < dest:
        for i in range(sel_sub, dest):
            bank[i] = bank[i + 1]
    else:
        for i in range(sel_sub, dest, -1):
            bank[i] = bank[i - 1]
    bank[dest] = moved

    if from_tab != TAB_ALL:
        set_tab_size(session, from_tab, tab_size(session, from_tab) - 1)
    if empty_slot is None and into_tab != TAB_ALL:
        set_tab_size(session, into_tab, tab_size(session, into_tab) + 1)

    if from_tab != TAB_ALL and tab_size(session, from_tab) == 0:
        compact_empty_tabs(session, from_tab)
    return True


def reorder_tabs(session, bank, from_tab, into_tab):
    """Move tab `from_tab` to `into_tab`'s position.
    [rsmod BankInvScript.dragTab]

    rsmod bulkShifts the block to intoSlots.first when moving a higher
    tab down and to intoSlots.last when moving a lower tab up, then
    rotates the size varbits through the intervening tabs and writes
    the moved tab's size into the destination.

    Both halves are one list move: the occupied prefix is the tab
    blocks laid end to end, so relocating a block and applying the
    same rotation to the size list keeps them in step.  Doing it that
    way makes the two directions one branch instead of two.
    """
    start, end = tab_range(session, bank, from_tab)
    size = end - start
    if size <= 0:
        return
    block = [bank[i] for i in range(start, end)]
    others = [bank[i] for i in range(bank.size)
              if not (start <= i < end)]

    sizes = [tab_size(session, n) for n in range(1, TAB_LAST + 1)]
    del sizes[from_tab - 1]
    sizes.insert(into_tab - 1, size)

    insert_at = sum(sizes[:into_tab - 1])
    merged = others[:insert_at] + block + others[insert_at:]
    for i in range(bank.size):
        bank[i] = merged[i]
    for n, value in enumerate(sizes, start=1):
        set_tab_size(session, n, value)


def compress_bank(session, bank):
    """Repair pass over every tab.  [rsmod BankInvScript.compressBank,
    queued from BankOpenScript.kt:82 as queue(bank_compress, 1)]

    A no-op while the packing invariant holds; it exists so a bank
    saved before tabs existed, or left inconsistent by a bug, is
    corrected on the next open rather than compounding.

    The index is only advanced when a tab came back unchanged: a tab
    that shrinks to nothing makes compact_empty_tabs pull the next
    one into its place, so that index has to be re-examined.  Total
    tab size strictly decreases whenever the index holds, which is
    what terminates the loop.
    """
    n = 1
    while n <= TAB_LAST:
        before = tab_size(session, n)
        trim_tab(session, bank, n)
        if tab_size(session, n) == before:
            n += 1
    trim_tab(session, bank, TAB_ALL)


def bank_slot_for(bank, banked_id, capacity, placeholder_id=None):
    """Existing stack of banked_id, else its placeholder, else the
    lowest free slot inside capacity, else None.  [rsmod invDeposit's
    containedObjSlot / prioritySlot, with the tab branches collapsed —
    tab 0 spans the whole bank and we have no tabs.]

    rsmod BankInvScript.kt:234-235:

        val placeholder = objTypes.placeholder(objType)
        bank.indexOfFirst { it?.id == obj.id || it?.id == placeholder.id }

    — one scan matching EITHER id, so whichever comes first in slot
    order wins.  The caller resolves placeholder_id; this stays a pure
    function of the container.

    Depositing onto a placeholder slot replaces it: the caller writes
    (banked_id, have + moved) and `have` is the placeholder's count,
    which is 0.
    """
    for i in range(bank.size):
        slot = bank[i]
        if slot is None:
            continue
        if slot[0] == banked_id:
            return i
        if placeholder_id is not None and slot[0] == placeholder_id:
            return i
    free = bank.first_free()
    if free is None or free >= capacity:
        return None
    return free


def bank_place(session, server, bank, banked_id, capacity, *, separate=False):
    """Slot for a deposit of banked_id, opening one if the selected
    tab has no room.  [rsmod invDeposit's prioritySlot + rightShift]

    rsmod's order (BankInvScript.kt:232-268):

      1. containedObjSlot — the obj or its placeholder ANYWHERE in the
         bank, tab irrelevant.  An existing stack always wins.
      2. else the first empty slot inside the selected tab's range.
         With the packing invariant there is never one for a numbered
         tab, so this only fires for the main tab.
      3. else, for a numbered tab, rightShift from `tabSlots.last + 1`
         and land there, growing the tab by one.

    The gap in step 3 is opened before the deposit is known to
    succeed, matching rsmod's transaction.  It cannot strand one: the
    only later failure is the stack-overflow check, and that branch is
    unreachable here — a step-3 target is empty, so `have` is 0 and
    `have + count` cannot exceed a 32-bit stack.

    The capacity test is rsmod's `bank.occupiedSpace() >= bankCapacity`
    rather than the positional `free >= capacity` this replaces.  Under
    the packing invariant first_free() equals occupied_space(), so the
    two agree; rsmod's reads correctly if the invariant is ever broken.
    """
    ph_id = placeholder_for(server, banked_id)
    for i in range(bank.size):
        entry = bank[i]
        if entry is not None and (entry[0] == ph_id or (
                not separate and entry[0] == banked_id and not item_meta(entry))):
            return i

    if bank.occupied_space() >= capacity:
        return None

    tab = current_tab(session)
    start, end = tab_range(session, bank, tab)
    for i in range(start, end):
        if bank[i] is None:
            return i

    if tab == TAB_ALL:
        return None          # the main tab already runs to the end
    if not insert_gap(bank, end):
        return None
    set_tab_size(session, tab, tab_size(session, tab) + 1)
    return end


def add_banked_item(session, server, bank, obj_id, amount):
    """Add a stackable refund to its existing stack or the selected bank tab."""
    slot = bank_place(session, server, bank, obj_id, bank_capacity(session))
    if slot is None:
        return False
    entry = bank[slot]
    held = entry[1] if entry is not None else 0
    if held + amount > MAX_STACK_SIZE:
        return False
    bank[slot] = (obj_id, held + amount)
    return True


def remove_banked_item(session, bank, obj_id, amount):
    """Remove from matching stacks, keeping bank tab counts and slots packed."""
    changes = []
    for slot, entry in enumerate(bank):
        if not amount:
            break
        if entry is None or entry[0] != obj_id:
            continue
        used = min(entry[1], amount)
        amount -= used
        left = entry[1] - used
        changes.append((slot, item_stack(obj_id, left, item_meta(entry)) if left else None))
    for slot, item in reversed(changes):
        bank[slot] = item
        if item is None:
            bank_slot_freed(session, bank, slot)
