# api/bosses/spec/selector.py — port of OpenRune api/bosses/spec/Selector.kt
# (verified against 2026-07-14 shallow clone)
"""Selector — declarative ability selection for phases and Choose effects.

Kotlin's infix `weight`/`cooldown`/`requires` helpers are not ported —
construct WeightedRef directly, or use the dsl's `weighted()` tuple form.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence as SequenceT
from typing import Tuple

from api.bosses.spec.condition import Always, Condition


class Selector:
    """Sealed-interface analog."""

    __slots__ = ()


@dataclass(frozen=True)
class WeightedRef:
    ability: str
    weight: int = 1
    cooldown: int = 0
    requires: Condition = Always


@dataclass(frozen=True)
class WeightedRandom(Selector):
    entries: SequenceT[WeightedRef] = ()
    no_repeat_bias: float = 0.5  # Kotlin: noRepeatBias


@dataclass(frozen=True)
class Rotation(Selector):
    sequence: SequenceT[str]


@dataclass(frozen=True)
class Conditional(Selector):
    branches: SequenceT[Tuple[Condition, str]]
    fallback: str


@dataclass(frozen=True)
class AbilityRef:
    name: str


@dataclass(frozen=True)
class PhaseRef:
    name: str
