"""One player's current levels, base levels and XP in Python_RS save units."""
from collections.abc import Iterator, MutableMapping


class PlayerStatMap(MutableMapping[int, list[int]]):
    MAX_XP = 200_000_000
    XP_FINE_PRECISION = 100
    MAX_FINE_XP = MAX_XP * XP_FINE_PRECISION

    def __init__(self):
        self._rows: dict[int, list[int]] = {}
        self._base_levels: dict[int, int] = {}

    def get_xp(self, stat: int) -> int:
        return self.normalize_fine_xp(self.get_fine_xp(stat))

    def set_xp(self, stat: int, xp: int) -> None:
        self.set_fine_xp(stat, xp * self.XP_FINE_PRECISION)

    def get_fine_xp(self, stat: int) -> int:
        row = self._rows.get(stat)
        return 0 if row is None else row[1]

    def set_fine_xp(self, stat: int, xp: int) -> None:
        if not 0 <= xp <= self.MAX_FINE_XP:
            raise ValueError(f"Invalid fine XP for stat {stat}: {xp}")
        self._rows.setdefault(stat, [1, 0])[1] = xp

    def get_base_level(self, stat: int) -> int:
        return self._base_levels.get(stat, 1)

    def set_base_level(self, stat: int, level: int) -> None:
        self._rows.setdefault(stat, [1, 0])
        self._base_levels[stat] = level

    def get_current_level(self, stat: int) -> int:
        row = self._rows.get(stat)
        return 1 if row is None else row[0]

    def set_current_level(self, stat: int, level: int) -> None:
        self._rows.setdefault(stat, [1, 0])[0] = level

    def clear(self) -> None:
        self._rows.clear()
        self._base_levels.clear()

    @classmethod
    def to_fine_xp(cls, xp: float) -> float:
        return xp * cls.XP_FINE_PRECISION

    @classmethod
    def normalize_fine_xp(cls, xp: int) -> int:
        return xp // cls.XP_FINE_PRECISION

    # Existing gameplay reads and writes [visible level, centi-XP] pairs.
    # Boosts and drains through that mapping must leave base levels intact.
    def __getitem__(self, stat: int) -> list[int]:
        return self._rows[stat]

    def __setitem__(self, stat: int, row) -> None:
        level, xp = row
        if xp != self.get_fine_xp(stat):
            self.set_fine_xp(stat, xp)
        self.set_current_level(stat, level)

    def __delitem__(self, stat: int) -> None:
        del self._rows[stat]
        self._base_levels.pop(stat, None)

    def __iter__(self) -> Iterator[int]:
        return iter(self._rows)

    def __len__(self) -> int:
        return len(self._rows)
