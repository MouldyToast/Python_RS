# api/bosses/spec/odds.py — port of OpenRune api/bosses/spec/Odds.kt
# (verified against 2026-07-14 shallow clone)
"""Odds — a chance-in-out_of probability pair with construction-time validation.

Kotlin: `data class Odds(chance, outOf)` with `require` checks in init.
The `chancesIn` infix helper is not ported — construct Odds directly.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Odds:
    chance: int
    out_of: int  # Kotlin: outOf

    def __post_init__(self) -> None:
        if self.out_of <= 0:
            raise ValueError(f"out_of must be > 0, was {self.out_of}")
        if not (0 <= self.chance <= self.out_of):
            raise ValueError(
                f"chance must be in 0..{self.out_of}, was {self.chance}"
            )
