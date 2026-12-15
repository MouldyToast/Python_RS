"""Inventory-backed learning primitive for authored recipe unlocks."""

from enum import Enum, auto


class LearnResult(Enum):
    INVALID_ITEM = auto()
    ALREADY_LEARNED = auto()
    LEARNED = auto()


def learn_from_item(inventory, slot, item_id, unlock_key, get_unlock, set_unlock):
    """Verify the actual inventory slot and consume one item on first learning.

    The caller owns busy checks, persistence, notifications and the mapping
    between an authored item and its unlock key.
    """
    if not isinstance(slot, int) or not 0 <= slot < len(inventory):
        return LearnResult.INVALID_ITEM
    item = inventory[slot]
    if item is None or item[0] != item_id or item[1] <= 0:
        return LearnResult.INVALID_ITEM
    if get_unlock(unlock_key):
        return LearnResult.ALREADY_LEARNED
    set_unlock(unlock_key, 1)
    inventory[slot] = (item_id, item[1] - 1) if item[1] > 1 else None
    return LearnResult.LEARNED
