"""Reusable build validation, independent of a particular content registry."""

from dataclasses import dataclass
from enum import Enum, auto


class BuildRefusal(Enum):
    LOCKED = auto()
    LEVEL = auto()
    MATERIALS = auto()


@dataclass(frozen=True)
class BuildRequirements:
    levels: tuple[tuple[int, int], ...] = ()
    materials: tuple[tuple[int, int], ...] = ()
    required_unlocks: tuple[int, ...] = ()

    def material_totals(self):
        """Aggregate repeated rows before validating or charging inventory."""
        totals = {}
        for item_id, count in self.materials:
            if count < 0:
                raise ValueError(f"Negative material count for item {item_id}")
            if count:
                totals[item_id] = totals.get(item_id, 0) + count
        return tuple(totals.items())

    def refusal(self, level_of, unlock_value, material_count):
        if any(not unlock_value(key) for key in self.required_unlocks):
            return BuildRefusal.LOCKED
        if any(level_of(skill) < minimum for skill, minimum in self.levels):
            return BuildRefusal.LEVEL
        if any(material_count(item) < count for item, count in self.material_totals()):
            return BuildRefusal.MATERIALS
        return None
