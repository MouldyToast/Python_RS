# api/bosses/spec/condition.py — port of OpenRune api/bosses/spec/Condition.kt
# (verified against 2026-07-14 shallow clone)
"""Condition — declarative trigger/selector conditions, evaluated by the
runtime (sitting 4). Pure data; zero engine imports.

Kotlin's `infix fun and/or` become the `&` / `|` operators (plus `~` for Not).
Kotlin `data object` members (OnSpawn, OnDeath, Always, WithinMeleeRange)
become module-level singleton instances — pass them as values, as in
`weighted(("melee", 3, WithinMeleeRange), ...)`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Union

if TYPE_CHECKING:  # annotation-only; avoids a runtime effect<->condition cycle
    from api.bosses.spec.effect import HitType


class Condition:
    """Sealed-interface analog. All conditions subclass this."""

    __slots__ = ()

    def __and__(self, other: "Condition") -> "And":
        return And(self, other)

    def __or__(self, other: "Condition") -> "Or":
        return Or(self, other)

    def __invert__(self) -> "Not":
        return Not(self)


@dataclass(frozen=True)
class HpBelow(Condition):
    fraction: float


@dataclass(frozen=True)
class HpExact(Condition):
    hp: int


@dataclass(frozen=True)
class IncomingHitDamageAtLeast(Condition):
    damage: int


@dataclass(frozen=True)
class PlayerEnterRange(Condition):
    tiles: int


@dataclass(frozen=True)
class EveryNTicks(Condition):
    n: int


@dataclass(frozen=True)
class OnPhaseTick(Condition):
    n: int


@dataclass(frozen=True)
class TargetPraying(Condition):
    """Kotlin: TargetPraying(type: HitType). Accepts a HitType or its string
    value (e.g. "melee"); strings are coerced at construction."""

    type: Union["HitType", str]

    def __post_init__(self) -> None:
        if isinstance(self.type, str):
            from api.bosses.spec.effect import HitType as _HitType

            object.__setattr__(self, "type", _HitType(self.type))


@dataclass(frozen=True)
class InPhase(Condition):
    phase: str


# --- data object singletons ------------------------------------------------


@dataclass(frozen=True)
class _OnSpawn(Condition):
    def __repr__(self) -> str:
        return "OnSpawn"


@dataclass(frozen=True)
class _OnDeath(Condition):
    def __repr__(self) -> str:
        return "OnDeath"


@dataclass(frozen=True)
class _Always(Condition):
    def __repr__(self) -> str:
        return "Always"


@dataclass(frozen=True)
class _WithinMeleeRange(Condition):
    def __repr__(self) -> str:
        return "WithinMeleeRange"


OnSpawn: Condition = _OnSpawn()
OnDeath: Condition = _OnDeath()
Always: Condition = _Always()
WithinMeleeRange: Condition = _WithinMeleeRange()


# --- combinators -------------------------------------------------------------


@dataclass(frozen=True)
class Not(Condition):
    c: Condition


@dataclass(frozen=True)
class And(Condition):
    a: Condition
    b: Condition


@dataclass(frozen=True)
class Or(Condition):
    a: Condition
    b: Condition
