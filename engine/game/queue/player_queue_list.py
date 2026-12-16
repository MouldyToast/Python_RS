# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/queue/PlayerQueueList.kt
"""One player's normal or weak queue, using resolved server queue IDs."""
from __future__ import annotations

from dataclasses import dataclass

from engine.game.queue.queue_category import QueueCategory


class PlayerQueueList:
    @dataclass(slots=True)
    class Queue:
        id: int
        category: int
        remaining_cycles: int
        args: object
        processed_cycle: int = -1

    @dataclass(eq=False, slots=True)
    class _Node:
        queue: PlayerQueueList.Queue
        prev: PlayerQueueList._Node | None
        next: PlayerQueueList._Node | None = None

    def __init__(self):
        self._first: PlayerQueueList._Node | None = None
        self._last: PlayerQueueList._Node | None = None
        self._iterator: PlayerQueueList.QueueIterator | None = None
        self._size = self._strong_queues = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def strong_queues(self) -> int:
        return self._strong_queues

    @property
    def is_empty(self) -> bool:
        return self._size == 0

    @property
    def is_not_empty(self) -> bool:
        return self._size > 0

    def add(self, queue_id: int, category: QueueCategory, remaining_cycles: int, args=None) -> None:
        node = self._Node(self.Queue(queue_id, category.id, remaining_cycles, args), self._last)
        if self._last is None:
            self._first = node
        else:
            self._last.next = node
        self._last = node
        self._size += 1
        if category is QueueCategory.Strong:
            self._strong_queues += 1

    def _remove(self, node: _Node) -> None:
        if node.prev is None:
            self._first = node.next
        else:
            node.prev.next = node.next
        if node.next is None:
            self._last = node.prev
        else:
            node.next.prev = node.prev
        self._size -= 1
        if node.queue.category == QueueCategory.Strong.id:
            self._strong_queues -= 1

    def _nodes(self):
        node = self._first
        while node is not None:
            yield node
            node = node.next

    def remove_all(self, queue_id: int) -> int:
        before = self.size
        for node in self._nodes():
            if node.queue.id == queue_id:
                self._remove(node)
        return before - self.size

    def count(self, queue_id: int) -> int:
        return sum(node.queue.id == queue_id for node in self._nodes())

    def __contains__(self, key: int | QueueCategory) -> bool:
        if isinstance(key, QueueCategory):
            return any(node.queue.category == key.id for node in self._nodes())
        return any(node.queue.id == key for node in self._nodes())

    def clear(self) -> None:
        if self._iterator is not None:
            self._iterator.clean_up()
        self._first = self._last = None
        self._size = self._strong_queues = 0

    def iterator(self) -> QueueIterator | None:
        if self.is_empty:
            return None
        if self._iterator is None:
            self._iterator = self.QueueIterator(self)
        self._iterator.reset(self._first)
        return self._iterator

    class QueueIterator:
        def __init__(self, owner: PlayerQueueList):
            self._owner = owner
            self.clean_up()

        def reset(self, first: PlayerQueueList._Node | None) -> None:
            self._next = first
            self._current = None

        def clean_up(self) -> None:
            self.reset(None)

        def __iter__(self):
            return self

        def has_next(self) -> bool:
            return self._next is not None

        def __next__(self) -> PlayerQueueList.Queue:
            node = self._next
            if node is None:
                raise StopIteration
            # A script appending at the tail cannot extend an already finished pass.
            self._current, self._next = node, node.next
            return node.queue

        def remove(self) -> None:
            if self._current is None:
                raise RuntimeError("Call next before removing a player queue")
            self._owner._remove(self._current)
            self._current = None
