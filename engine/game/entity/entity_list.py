"""Fixed-size world slots with independent reservations and live iteration."""
from collections.abc import Iterator
from typing import Generic, TypeVar

T = TypeVar("T")


class EntityList(Generic[T]):
    def __init__(self, capacity: int, slot_padding: int = 0, initial_last_slot_used: int = 0):
        self.capacity = capacity
        self.slot_padding = slot_padding
        self._entries: list[T | None] = [None] * capacity
        self._reserved = bytearray(capacity)
        self._last_used_slot = initial_last_slot_used

    def next_free_slot(self) -> int | None:
        start = self._last_used_slot + 1
        for slots in (range(start, self.capacity), range(self.slot_padding, start)):
            for slot in slots:
                if self._is_free(slot):
                    return slot
        return None

    def reserve_highest_free(self) -> int | None:
        for slot in range(self.capacity - 1, self.slot_padding - 1, -1):
            if self._is_free(slot):
                self._reserved[slot] = 1
                return slot
        return None

    def unreserve(self, slot: int) -> None:
        self._assert_slot(slot)
        self._reserved[slot] = 0

    def is_reserved(self, slot: int) -> bool:
        return 0 <= slot < self.capacity and bool(self._reserved[slot])

    def _is_free(self, slot: int) -> bool:
        return self._entries[slot] is None and not self._reserved[slot]

    def remove(self, slot: int) -> None:
        self._assert_slot(slot)
        self._entries[slot] = None

    def __setitem__(self, slot: int, entity: T) -> None:
        self._assert_slot(slot)
        if self._reserved[slot]:
            raise ValueError(f"Slot {slot} is reserved.")
        self._last_used_slot = slot
        self._entries[slot] = entity

    def get_value(self, slot: int) -> T:
        self._assert_slot(slot)
        entry = self._entries[slot]
        if entry is None:
            raise KeyError(f"Slot {slot} is missing in the list.")
        return entry

    def __getitem__(self, slot: int) -> T | None:
        if 0 <= slot < self.capacity:
            return self._entries[slot]
        return None

    def _assert_slot(self, slot: int) -> None:
        if not 0 <= slot < self.capacity:
            raise IndexError(f"Slot out of bounds (slot={slot}, capacity={self.capacity})")

    def __iter__(self) -> Iterator[T]:
        return (entry for entry in self._entries if entry is not None)
