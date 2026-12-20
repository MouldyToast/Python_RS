# api/bosses/spec/damage_expr.py — port of OpenRune api/bosses/spec/DamageExpr.kt
# (verified against 2026-07-14 shallow clone)
"""DamageExpr — declarative damage expressions, resolved by the runtime
interpreter (sitting 4). Pure data; zero engine imports.

Kotlin `Roll(range: IntRange)` becomes `Roll(low, high)` — an inclusive
two-int range, matching the doc's `Roll(0, 25)` spec-authoring form.
"""

from collections.abc import Callable
from dataclasses import dataclass


class DamageExpr:
    """Sealed-interface analog. All damage expressions subclass this."""

    __slots__ = ()


@dataclass(frozen=True)
class Custom(DamageExpr):
    """Evaluate live actor and room state when the attack rolls."""

    roll: Callable[[object, object, int], int]


@dataclass(frozen=True)
class Fixed(DamageExpr):
    value: int


@dataclass(frozen=True)
class Roll(DamageExpr):
    """Inclusive random roll in [low, high]. Kotlin: Roll(range: IntRange)."""

    low: int
    high: int

    def __post_init__(self) -> None:
        if self.high < self.low:
            raise ValueError(f"Roll high < low: Roll({self.low}, {self.high})")


@dataclass(frozen=True)
class Accuracy(DamageExpr):
    on: DamageExpr
    miss: DamageExpr = Fixed(0)


@dataclass(frozen=True)
class PercentOfTargetHp(DamageExpr):
    fraction: float


@dataclass(frozen=True)
class Min(DamageExpr):
    a: DamageExpr
    b: DamageExpr


@dataclass(frozen=True)
class Max(DamageExpr):
    a: DamageExpr
    b: DamageExpr
