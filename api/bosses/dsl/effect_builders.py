# api/bosses/dsl/effect_builders.py — port of OpenRune api/bosses/dsl/EffectBuilders.kt
# (verified against 2026-07-14 shallow clone)
"""Functional effect constructors, snake_case ports of the Kotlin top-level
builder functions. Kotlin's typealias/val re-export block at the bottom of
EffectBuilders.kt is intentionally NOT ported (no re-export facades — import
Roll/Hit/conditions from their spec modules directly).

Kotlin's `IntRange.roll()` extension is not ported — construct
`Roll(low, high)` from api.bosses.spec.damage_expr directly.
"""

from __future__ import annotations

from typing import Any, Optional
from typing import Sequence as SequenceT
from typing import Tuple, Union

from api.bosses.spec.boss_spec import ProjectileConfig, TelegraphSpec
from api.bosses.spec.condition import Condition
from api.bosses.spec.damage_expr import DamageExpr
from api.bosses.spec.effect import (
    Anim,
    Debris,
    Delay,
    Effect,
    External,
    Freeze,
    Hit,
    HitType,
    NoOp,
    OnEach,
    Parallel,
    Poison,
    Projectile,
    Repeat,
    Run,
    Say,
    Sequence,
    Sound,
    StatDrain,
    StatDrainEntry,
    Summon,
    TileAoE,
    TransitionTo,
    Transmog,
    Whenever,
)
from api.bosses.spec.odds import Odds
from api.combat.combat_commons.types import HitImpact
from api.bosses.spec.selector import AbilityRef, PhaseRef
from api.bosses.spec.target_expr import CurrentTarget, Self, TargetExpr


def anim(seq: str, delay: int = 0) -> Effect:
    return Anim(seq, delay)


def say(text: str) -> Effect:
    return Say(text)


def sound(synth: str, radius: int = 10) -> Effect:
    return Sound(synth, radius)


def delay(ticks: int) -> Effect:
    return Delay(ticks)


def sequence(*effects: Effect) -> Effect:
    return Sequence(list(effects))


def parallel(*effects: Effect) -> Effect:
    return Parallel(list(effects))


def repeat(times: int, effect: Effect, gap: int = 0) -> Effect:
    return Repeat(times, effect, gap)


def whenever(condition: Condition, then: Effect, otherwise: Effect = NoOp) -> Effect:
    return Whenever(condition, then, otherwise)


def on_each(targets: TargetExpr, effect: Effect) -> Effect:
    return OnEach(targets, effect)


def run(ability: Union[str, AbilityRef]) -> Effect:
    return Run(ability.name if isinstance(ability, AbilityRef) else ability)


def transition_to(phase: Union[str, PhaseRef]) -> Effect:
    return TransitionTo(phase.name if isinstance(phase, PhaseRef) else phase)


def external(handler: str, params: Any = None) -> Effect:
    return External(handler, params)


def hit(
    damage: DamageExpr,
    type: Union[HitType, str],
    target: TargetExpr = CurrentTarget,
    delay: int = 0,
    *, impact: HitImpact | None = None,
) -> Hit:
    return Hit(damage, type, target, delay, impact)


def projectile(
    spotanim: str,
    travel: Optional[str] = None,
    config: Optional[ProjectileConfig] = None,
    target: TargetExpr = CurrentTarget,
    launch: Optional[str] = None,
    impact: Optional[str] = None,
    hit: Optional[Hit] = None,
) -> Effect:
    return Projectile(spotanim, travel, config, target, launch, impact, hit)


def tile_aoe(
    center: TargetExpr,
    radius: int,
    damage: DamageExpr,
    type: Union[HitType, str],
    telegraph: Optional[TelegraphSpec] = None,
) -> Effect:
    return TileAoE(center, radius, damage, type, telegraph)


def debris(
    telegraph: str,
    damage: DamageExpr,
    type: Union[HitType, str] = HitType.TYPELESS,
    impact: Optional[str] = None,
    windup: int = 3,
    target_radius: int = 15,
    scatter_radius: int = 5,
    count: Tuple[int, int] = (1, 1),
    center: TargetExpr = Self,
) -> Effect:
    return Debris(
        telegraph,
        damage,
        type,
        impact,
        windup,
        target_radius,
        scatter_radius,
        count,
        center,
    )


def summon(
    npc: str,
    count: int = 1,
    radius: int = 3,
    centered_on: TargetExpr = Self,
    mode: Optional[str] = None,
) -> Effect:
    return Summon(npc, count, radius, centered_on, mode)


def transmog(to: str, duration_ticks: int) -> Effect:
    return Transmog(to, duration_ticks)


def poison(damage: int, odds: Optional[Odds] = None, chance: int = 1, out_of: int = 1) -> Effect:
    """poison(8), poison(8, chance=1, out_of=3), or poison(8, Odds(1, 3))."""
    if odds is not None:
        return Poison(damage, odds.chance, odds.out_of)
    return Poison(damage, chance, out_of)


def freeze(ticks: int, odds: Optional[Odds] = None, chance: int = 1, out_of: int = 1) -> Effect:
    """freeze(10), freeze(10, chance=1, out_of=3), or freeze(10, Odds(1, 3))."""
    if odds is not None:
        return Freeze(ticks, odds.chance, odds.out_of)
    return Freeze(ticks, chance, out_of)


def stat_drain(
    *stats: str,
    amount: int,
    odds: Optional[Odds] = None,
    chance: int = 1,
    out_of: int = 1,
) -> Effect:
    """Uniform drain across the given "stat.*" names. Kotlin vararg overloads
    collapse to this one signature; for per-stat overrides use
    StatDrainBuilder (api.bosses.dsl.stat_drain_builder)."""
    if odds is not None:
        chance, out_of = odds.chance, odds.out_of
    return StatDrain([StatDrainEntry(s, amount, chance, out_of) for s in stats])


def telegraph(spotanim: str, windup: int) -> TelegraphSpec:
    return TelegraphSpec(spotanim, windup)
