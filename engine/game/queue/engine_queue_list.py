"""Pending engine events belonging to one player."""
from __future__ import annotations

from dataclasses import dataclass

from engine.game.queue.engine_queue_type import EngineQueueType


class EngineQueueList:
    @dataclass(frozen=True, slots=True)
    class Queue:
        type: int
        args: object
        label: int

    @dataclass(eq=False, slots=True)
    class _Node:
        queue: EngineQueueList.Queue
        prev: EngineQueueList._Node | None
        next: EngineQueueList._Node | None = None

    def __init__(self):
        self._size = 0
        self._first: EngineQueueList._Node | None = None
        self._last: EngineQueueList._Node | None = None
        self._iterator: EngineQueueList.QueueIterator | None = None

    @property
    def size(self) -> int:
        return self._size

    @property
    def is_empty(self) -> bool:
        return self._size == 0

    @property
    def is_not_empty(self) -> bool:
        return self._size > 0

    def add(self, queue_type: EngineQueueType, args: object, label: int) -> None:
        node = self._Node(self.Queue(queue_type.value, args, label), self._last)
        if self._last is None:
            self._first = node
        else:
            self._last.next = node
        self._last = node
        self._size += 1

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

    def clear(self) -> None:
        if self._iterator is not None:
            self._iterator.clean_up()
        self._first = self._last = None
        self._size = 0

    def iterator(self) -> QueueIterator | None:
        if self.is_empty:
            return None
        if self._iterator is None:
            self._iterator = self.QueueIterator(self)
        self._iterator.reset(self._first)
        return self._iterator

    class QueueIterator:
        def __init__(self, owner: EngineQueueList):
            self._owner = owner
            self.clean_up()

        def reset(self, first: EngineQueueList._Node | None) -> None:
            self._next = first
            self._current = None

        def clean_up(self) -> None:
            self.reset(None)

        def __iter__(self):
            return self

        def has_next(self) -> bool:
            return self._next is not None

        def __next__(self) -> EngineQueueList.Queue:
            node = self._next
            if node is None:
                raise StopIteration
            # Capture before dispatch. An append can be reached via an existing
            # successor, but cannot extend a pass that already reached the tail.
            self._current = node
            self._next = node.next
            return node.queue

        def remove(self) -> None:
            if self._current is None:
                raise RuntimeError("Call next before removing an engine queue")
            self._owner._remove(self._current)
            self._current = None
