# api/bosses/dsl/stat_drain_builder.py — port of OpenRune api/bosses/dsl/StatDrainBuilder.kt
# (verified against 2026-07-14 shallow clone)
"""StatDrainBuilder — per-stat-override StatDrain assembly.

Kotlin's receiver-lambda + unaryPlus commit becomes method chaining; the
per-stat scope block collapses into keyword overrides on .stat(). Block-level
defaults are resolved at build() time regardless of call order — exactly like
Kotlin, where KBD's shock_breath sets amount(2)/odds(1, 3) AFTER its stat
lines and the defaults still apply:

    StatDrainBuilder()
        .stat("stat.attack", amount=1, odds=Odds(1, 3))
        .stat("stat.strength")
        .stat("stat.defence")
        .stat("stat.ranged")
        .stat("stat.magic")
        .amount(2)
        .odds(1, 3)
        .build()
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Union

from api.bosses.spec.effect import StatDrain, StatDrainEntry
from api.bosses.spec.odds import Odds


@dataclass(frozen=True)
class _Line:
    stat: str
    amount: Optional[int]
    chance: Optional[int]
    out_of: Optional[int]


class StatDrainBuilder:
    def __init__(self) -> None:
        self._lines: List[_Line] = []
        self._default_amount: Optional[int] = None
        self._default_chance: int = 1
        self._default_out_of: int = 1

    def amount(self, n: int) -> "StatDrainBuilder":
        """Block-level default amount for lines without their own."""
        self._default_amount = n
        return self

    def odds(self, chance: Union[int, Odds], out_of: Optional[int] = None) -> "StatDrainBuilder":
        """Block-level default odds: .odds(1, 3) or .odds(Odds(1, 3))."""
        chance, out_of = self._normalize_odds(chance, out_of)
        self._default_chance = chance
        self._default_out_of = out_of
        return self

    def stat(
        self,
        stat: str,
        amount: Optional[int] = None,
        chance: Optional[int] = None,
        out_of: Optional[int] = None,
        odds: Optional[Odds] = None,
    ) -> "StatDrainBuilder":
        """Commit one "stat.*" line, with optional per-line overrides.
        Kotlin's `+stat("…")` / `+"stat.…"` / per-stat scope block all
        collapse to this call."""
        if odds is not None:
            if chance is not None or out_of is not None:
                raise ValueError("Pass either odds= or chance=/out_of=, not both.")
            chance, out_of = odds.chance, odds.out_of
        self._lines.append(_Line(stat, amount, chance, out_of))
        return self

    def build(self) -> StatDrain:
        if not self._lines:
            raise ValueError(
                'StatDrainBuilder must list at least one stat '
                '(e.g. .stat("stat.attack")).'
            )
        entries = []
        for line in self._lines:
            if line.amount is not None:
                amount = line.amount
            elif self._default_amount is not None:
                amount = self._default_amount
            else:
                raise ValueError(
                    "StatDrainBuilder requires .amount(…) on the builder or "
                    "an amount on each stat line."
                )
            entries.append(
                StatDrainEntry(
                    stat=line.stat,
                    amount=amount,
                    chance=line.chance if line.chance is not None else self._default_chance,
                    out_of=line.out_of if line.out_of is not None else self._default_out_of,
                )
            )
        return StatDrain(entries)

    @staticmethod
    def _normalize_odds(chance: Union[int, Odds], out_of: Optional[int]) -> tuple:
        if isinstance(chance, Odds):
            if out_of is not None:
                raise ValueError("Pass Odds alone or (chance, out_of), not both.")
            return chance.chance, chance.out_of
        if out_of is None:
            raise ValueError(".odds(chance, out_of) requires both values.")
        # mirror Kotlin's require checks by round-tripping through Odds
        validated = Odds(chance, out_of)
        return validated.chance, validated.out_of
