from dataclasses import dataclass

from api.bank import bank_item_forms
from api.bank.bank_storage import MAX_STACK_SIZE
from api.bank.bank_transactions import VARBIT_WITHDRAW_NOTES
from engine.game.inv import INV_GROUP_STORAGE, _get_inv, get_inv, inv_add
from engine.game.item import item_meta

# dump.inv declares inv_group_temp at 200 — the wiki's maximum — and
# %if3 gates how many of those cells the client draws.  Flat 200 here:
# the unlock tasks, their slot rewards and the five-week eligibility
# gate are all group-account state that does not exist on this server.
GROUP_STORAGE_SLOTS = 200


@dataclass(frozen=True)
class GroupTransferResult:
    messages: tuple[str, ...] = ()
    refresh: bool = False


def place(storage, banked_id, *, separate=False):
    for i in range(GROUP_STORAGE_SLOTS):
        entry = storage[i]
        if (not separate and entry is not None and entry[0] == banked_id
                and not item_meta(entry)):
            return i
    for i in range(GROUP_STORAGE_SLOTS):
        if storage[i] is None:
            return i
    return None


def withdraw(session, server, slot, count):
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not 0 <= slot < GROUP_STORAGE_SLOTS:
        return GroupTransferResult()
    entry = storage[slot]
    if entry is None:
        return GroupTransferResult(refresh=True)

    obj_id, held = entry
    count = min(count, held)
    if count < 1:
        return GroupTransferResult()

    want_notes = bool(session.varps.get_varbit(VARBIT_WITHDRAW_NOTES))
    give_id = obj_id
    if want_notes and not item_meta(entry):
        cert_id = bank_item_forms.cert(server, obj_id)
        if cert_id is not None:
            give_id = cert_id

    existing = sum(s[1] for s in backpack
                   if s is not None and s[0] == give_id)
    if existing + count > MAX_STACK_SIZE:
        return GroupTransferResult(("You don't have enough inventory space.",))

    moved = inv_add(backpack, server, give_id, count, meta=item_meta(entry))
    if moved < 1:
        return GroupTransferResult(("You don't have enough inventory space.",))

    rest = held - moved
    storage[slot] = (obj_id, rest) if rest > 0 else None

    messages = []
    if want_notes and give_id == obj_id:
        messages.append("This item cannot be withdrawn as a note.")
    if moved < count:
        messages.append("You don't have enough inventory space to "
                        "withdraw that many.")

    return GroupTransferResult(tuple(messages), refresh=True)


def deposit(session, server, slot, count):
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not 0 <= slot < backpack.size:
        return GroupTransferResult()
    entry = backpack[slot]
    if entry is None:
        return GroupTransferResult(refresh=True)

    obj_id = entry[0]
    total = sum(s[1] for s in backpack
                if s is not None and s[0] == obj_id)
    count = min(count, total)
    if count < 1:
        return GroupTransferResult()

    if any(s is not None and s[0] == obj_id and item_meta(s) for s in backpack):
        messages = ()
        order = [slot] + [i for i in range(backpack.size) if i != slot]
        for i in order:
            if count <= 0:
                break
            entry = backpack[i]
            if entry is None or entry[0] != obj_id:
                continue
            target = place(storage, obj_id, separate=bool(item_meta(entry)))
            if target is None:
                messages = ("You don't have enough space in your group storage.",)
                break
            if item_meta(entry) or storage[target] is None:
                storage[target] = entry
            else:
                storage[target] = (obj_id, storage[target][1] + entry[1])
            backpack[i] = None
            count -= entry[1]
        return GroupTransferResult(messages, refresh=True)

    banked_id = bank_item_forms.uncert(server, obj_id)
    target = place(storage, banked_id)
    if target is None:
        return GroupTransferResult(("You don't have enough space in your group storage.",))

    existing = storage[target]
    have = existing[1] if existing is not None else 0
    if have + count > MAX_STACK_SIZE:
        return GroupTransferResult(("You already have a full stack of that item in your group storage.",))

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
        return GroupTransferResult()
    storage[target] = (banked_id, have + moved)
    return GroupTransferResult(refresh=True)


def compress(storage):
    """Pack occupied slots in their original order; return whether changed."""
    packed = [storage[i] for i in range(GROUP_STORAGE_SLOTS)
              if storage[i] is not None]
    # Already packed exactly when the first len(packed) slots are all
    # occupied — no holes to shuffle out of, so no transmit.
    if all(storage[i] is not None for i in range(len(packed))):
        return False
    for i in range(GROUP_STORAGE_SLOTS):
        want = packed[i] if i < len(packed) else None
        if storage[i] != want:
            storage[i] = want
    return True
