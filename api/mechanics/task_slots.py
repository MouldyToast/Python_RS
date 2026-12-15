"""Small persistence-safe operations for fixed slots with progress fields."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TaskSlot:
    task_id: int
    taken: int
    delivered: int
    count: int

    @classmethod
    def read(cls, varps, fields):
        return cls(*(varps.get_varbit(fields[key]) for key in
                     ("id", "taken", "delivered", "count")))

    @staticmethod
    def reset(varps, fields, task_id=0):
        """Reset all progress before publishing the new identity."""
        for field in ("taken", "delivered", "count"):
            varps.set_varbit(fields[field], 0)
        varps.set_varbit(fields["id"], task_id)
