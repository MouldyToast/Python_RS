from abc import ABC, abstractmethod
from collections.abc import Collection, Sequence
from itertools import islice
from typing import TypeVar

from engine.map.coord_grid import CoordGrid

T = TypeVar("T")


class GameRandom(ABC):
    def of(self, first: int | range | CoordGrid, second: int | None = None) -> int | CoordGrid:
        """One integer bound is exclusive. Two integer bounds are inclusive."""
        if isinstance(first, CoordGrid):
            if second is None:
                raise TypeError("A coordinate requires a radius")
            return first.translate(self.of(-second, second), self.of(-second, second))
        if isinstance(first, range):
            if second is not None or first.step != 1:
                raise ValueError("Expected a single ascending unit-step range")
            return self.of(first.start, first.stop - 1)
        return self._next_int(0, first) if second is None else self._next_int(first, second + 1)

    @abstractmethod
    def _next_int(self, start: int, stop: int) -> int:
        """Draw from [start, stop)."""

    @abstractmethod
    def random_double(self) -> float:
        """Draw from [0, 1)."""

    def random_boolean(self, max_exclusive: int = 2) -> bool:
        return self.of(max_exclusive) == 0

    def pick_or_null(self, elements: Collection[T]) -> T | None:
        if not elements:
            return None
        index = self.of(len(elements))
        if isinstance(elements, Sequence):
            return elements[index]
        return next(islice(elements, index, None))

    def pick(self, first, *others):
        if others:
            values = (first, *others)
            if len(values) > 5:
                raise TypeError("Pass more than five values as a collection")
            # The pinned five-argument overload uses the same exclusive bound as four.
            return values[self.of(min(len(values), 4))]
        choice = self.pick_or_null(first)
        if choice is None:
            raise IndexError("Collection is empty")
        return choice
