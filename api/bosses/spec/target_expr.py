# api/bosses/spec/target_expr.py — port of OpenRune api/bosses/spec/TargetExpr.kt
# (verified against 2026-07-14 shallow clone)
"""TargetExpr — declarative target selection, resolved by the runtime (sitting 4).

Kotlin `data object` members (CurrentTarget, Self, ...) become module-level
singleton instances of private classes: use them as values (identity or
equality checks both work), exactly like the Kotlin usage sites.
"""

from dataclasses import dataclass


class TargetExpr:
    """Sealed-interface analog."""

    __slots__ = ()


class Single(TargetExpr):
    """Marker: expressions resolving to a single target."""

    __slots__ = ()


class Multi(TargetExpr):
    """Marker: expressions resolving to a set of targets."""

    __slots__ = ()


# --- data object singletons ------------------------------------------------


@dataclass(frozen=True)
class _CurrentTarget(Single):
    def __repr__(self) -> str:
        return "CurrentTarget"


@dataclass(frozen=True)
class _CurrentTargetTile(Single):
    def __repr__(self) -> str:
        return "CurrentTargetTile"


@dataclass(frozen=True)
class _Self(Single):
    def __repr__(self) -> str:
        return "Self"


@dataclass(frozen=True)
class _HighestDamageDealer(Single):
    def __repr__(self) -> str:
        return "HighestDamageDealer"


@dataclass(frozen=True)
class _LowestPrayer(Single):
    def __repr__(self) -> str:
        return "LowestPrayer"


@dataclass(frozen=True)
class _RandomNearby(Single):
    def __repr__(self) -> str:
        return "RandomNearby"


CurrentTarget: Single = _CurrentTarget()
CurrentTargetTile: Single = _CurrentTargetTile()
Self: Single = _Self()
HighestDamageDealer: Single = _HighestDamageDealer()
LowestPrayer: Single = _LowestPrayer()
RandomNearby: Single = _RandomNearby()


# --- multi-target expressions ----------------------------------------------


@dataclass(frozen=True)
class AllInRadius(Multi):
    radius: int
    of: Single = Self


@dataclass(frozen=True)
class TopN(Multi):
    n: int
    by: Single
