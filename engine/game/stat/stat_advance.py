from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StatAdvance:
    stat: int
    previous_level: int
