"""Capacity planning for purchases into a fixed collection of owned slots."""

from enum import Enum, auto


class SlotRefusal(Enum):
    FULL = auto()
    LIMIT = auto()


def plan_owned_slot(occupied, limit):
    """Return a zero-based free slot, or a refusal, without mutating ownership."""
    occupied = tuple(bool(value) for value in occupied)
    if all(occupied):
        return SlotRefusal.FULL
    if sum(occupied) >= limit:
        return SlotRefusal.LIMIT
    return occupied.index(False)
