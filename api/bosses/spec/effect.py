# api/bosses/spec/effect.py — port of OpenRune api/bosses/spec/Effect.kt
# (verified against 2026-07-14 shallow clone)
"""Effect — the full declarative effect taxonomy, interpreted by the runtime
(sitting 4). Pure data; zero engine imports.

Full-port-costs-nothing rule: every OpenRune variant is ported, including
those whose interpreter support is pending (TileAoE, Debris, Summon — the
interpreter stubs WARN, per the design doc's non-goals).

Adaptations from Kotlin:
- Nested `Effect.X` classes become top-level classes in this module
  (`from api.bosses.spec.effect import Anim, Hit, Projectile`).
- `Hit(target, damage, type, delay)` reorders to `Hit(damage, type,
  target=CurrentTarget, delay=0)` — same field set, positional order matching
  the doc's authoring form `Hit(Roll(0, 25), "melee")`. HitType accepts the
  enum or its string value; strings are coerced at construction.
- `Debris.count: IntRange` becomes an inclusive `(min, max)` int tuple.
- `Summon.mode: NpcMode` becomes an unresolved name string (RSCM-layer rule:
  resolution is the loader/runtime's job).
- Kotlin `data object NoOp` becomes a module-level singleton instance.
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional, Tuple, Union
from typing import Sequence as SequenceT

from api.bosses.spec.damage_expr import DamageExpr
from api.bosses.spec.target_expr import CurrentTarget, Self, Single, TargetExpr

if TYPE_CHECKING:
    from api.bosses.runtime.effect_interpreter import EffectInterpreter
    from api.bosses.spec.boss_spec import ProjectileConfig, TelegraphSpec
    from api.bosses.spec.condition import Condition
    from api.bosses.spec.selector import Selector
    from api.combat.combat_commons.types import HitImpact, IncomingHit
    from engine.game.npc_world import Npc
    from net.player_session import PlayerSession


class HitType(enum.Enum):
    """Kotlin: enum class HitType. String values allow spec authors to write
    `Hit(Roll(0, 25), "melee")` — coerced by the carrying dataclass."""

    MELEE = "melee"
    RANGED = "ranged"
    MAGIC = "magic"
    DRAGONFIRE = "dragonfire"
    DRAGONFIRE_METAL = "dragonfire_metal"
    WYVERN_ICE = "wyvern_ice"
    TYPELESS = "typeless"


def _coerce_hit_type(obj: object, attr: str = "type") -> None:
    value = getattr(obj, attr)
    if isinstance(value, str):
        object.__setattr__(obj, attr, HitType(value))


@dataclass(frozen=True)
class StatDrainEntry:
    """Kotlin: StatDrainEntry(stat, amount, chance=1, outOf=1).
    `stat` is an unresolved RSCM name, e.g. "stat.attack"."""

    stat: str
    amount: int
    chance: int = 1
    out_of: int = 1  # Kotlin: outOf


class Effect:
    """Sealed-interface analog. All effects subclass this."""

    __slots__ = ()


@dataclass(frozen=True)
class Scripted(Effect):
    """An encounter callback. Timed callbacks may return a follow-up Effect."""

    run: Callable


# --- simple effects ----------------------------------------------------------


@dataclass(frozen=True)
class Anim(Effect):
    seq: str  # "seq.*"
    delay: int = 0


@dataclass(frozen=True)
class Say(Effect):
    text: str


@dataclass(frozen=True)
class Sound(Effect):
    synth: str  # "synth.*"
    radius: int = 10
    delay: int = 0  # client-cycles (same unit as Anim.delay / Spotanim.delay)


@dataclass(frozen=True)
class Spotanim(Effect):
    spot: str  # "spotanim.*"
    height: int = 0
    delay: int = 0
    target: Optional[str] = None  # None = NPC (default), "player" = target player
    slot: int = 0  # client spotanim slot (0-255); different slots render simultaneously


@dataclass(frozen=True)
class MapSpotanim(Effect):
    spot: str
    at: TargetExpr
    height: int = 0
    delay: int = 0


@dataclass(frozen=True)
class Broadcast(Effect):
    text: str
    radius: int = 15


@dataclass(frozen=True)
class Delay(Effect):
    ticks: int


@dataclass(frozen=True)
class Wait(Effect):
    """Suspend an instance-driven sequence for whole server ticks."""

    ticks: int

    def __post_init__(self) -> None:
        if type(self.ticks) is not int or self.ticks < 1:
            raise ValueError("Wait requires a positive number of whole ticks.")


@dataclass(frozen=True)
class _NoOp(Effect):
    def __repr__(self) -> str:
        return "NoOp"


NoOp: Effect = _NoOp()  # Kotlin: data object NoOp


# --- damage-dealing effects ---------------------------------------------------


@dataclass(frozen=True)
class Hit(Effect):
    """Kotlin: Hit(target=CurrentTarget, damage, type, delay=0).
    Python positional order is (damage, type) per the doc's authoring form."""

    damage: DamageExpr
    type: Union[HitType, str]
    target: TargetExpr = CurrentTarget
    delay: int = 0
    impact: HitImpact | None = None
    immediate: bool = False

    def __post_init__(self) -> None:
        _coerce_hit_type(self)

# start height, end height, delay, angle, base duration, progress, step multiplier
ProjectileTravel = tuple[int, int, int, int, int, int, int]

@dataclass(frozen=True)
class Projectile(Effect):
    spotanim: str  # "spotanim.*" — the travel graphic
    travel: str | int | ProjectileTravel | None = None
    config: Optional["ProjectileConfig"] = None
    target: TargetExpr = CurrentTarget
    launch: Optional[str] = None  # "spotanim.*"
    impact: Optional[str] = None  # "spotanim.*"
    hit: Optional[Hit] = None
    hit_sound: Optional[str] = None  # "synth.*" — played at projectile
    #   arrival when the hit deals damage. rsprox-py adaptation (sitting
    #   4): OpenRune's arrival sounds ride the cache spotanim data; our
    #   engine sends synths explicitly, so the legacy caster path's
    #   per-spell hit synth needs a spec slot. Defaults None — OpenRune
    #   specs port unchanged.
    # Optional resolver called with (source NPC, target session).
    source_tile: Callable[[Npc, PlayerSession], tuple[int, int]] | None = None
    from_centre: bool = False  # Actor lock-on with flight time measured from its centre.
    hit_delay: int | Callable[[int], int] | None = None  # Server ticks, independent of client travel cycles.
    on_hit_queued: Callable[[EffectInterpreter, IncomingHit], None] | None = None

    def __post_init__(self) -> None:
        if isinstance(self.travel, tuple):
            if len(self.travel) != 7 or any(
                type(value) is not int for value in self.travel
            ):
                raise ValueError("Projectile.travel must contain seven integers")



@dataclass(frozen=True)
class TileAoE(Effect):
    """Kotlin field order (center, radius, telegraph=null, damage, type);
    Python moves the defaulted `telegraph` after the required fields."""

    center: TargetExpr
    radius: int
    damage: DamageExpr
    type: Union[HitType, str]
    telegraph: Optional["TelegraphSpec"] = None

    def __post_init__(self) -> None:
        _coerce_hit_type(self)


@dataclass(frozen=True)
class Debris(Effect):
    """A telegraphed, dodgeable area attack (e.g. Scurrius' falling rocks):
    a `telegraph` spotanim is shown on a set of tiles, then after `windup`
    ticks any player standing on one of those tiles takes `damage`. Tiles are
    every player within `target_radius` of the boss (so each is targeted)
    plus random scatter within `scatter_radius` of the boss, up to a total
    drawn from `count` (inclusive (min, max) tuple)."""

    telegraph: str  # "spotanim.*"
    damage: DamageExpr
    type: Union[HitType, str] = HitType.TYPELESS
    impact: Optional[str] = None
    windup: int = 3
    target_radius: int = 15  # Kotlin: targetRadius
    scatter_radius: int = 5  # Kotlin: scatterRadius
    count: Tuple[int, int] = (1, 1)  # Kotlin: IntRange = 1..1
    center: TargetExpr = Self

    def __post_init__(self) -> None:
        _coerce_hit_type(self)


@dataclass(frozen=True)
class Summon(Effect):
    npc: str  # "npc.*"
    count: int = 1
    radius: int = 3
    centered_on: TargetExpr = Self  # Kotlin: centeredOn
    mode: Optional[str] = None  # Kotlin: NpcMode? — unresolved name string


@dataclass(frozen=True)
class Transmog(Effect):
    to: str  # "npc.*"
    duration_ticks: int  # Kotlin: durationTicks


# --- status effects -----------------------------------------------------------


@dataclass(frozen=True)
class Poison(Effect):
    damage: int
    chance: int = 1
    out_of: int = 1  # Kotlin: outOf


@dataclass(frozen=True)
class Freeze(Effect):
    ticks: int
    chance: int = 1
    out_of: int = 1  # Kotlin: outOf


@dataclass(frozen=True)
class StatDrain(Effect):
    entries: SequenceT[StatDrainEntry]

    def __post_init__(self) -> None:
        if not self.entries:
            raise ValueError("StatDrain requires at least one entry.")


# --- control-flow effects -------------------------------------------------------


@dataclass(frozen=True)
class Run(Effect):
    ability: str


@dataclass(frozen=True)
class TransitionTo(Effect):
    phase: str


@dataclass(frozen=True)
class External(Effect):
    handler: str
    params: Any = None


@dataclass(frozen=True)
class Sequence(Effect):
    effects: SequenceT[Effect]


@dataclass(frozen=True)
class Parallel(Effect):
    effects: SequenceT[Effect]


@dataclass(frozen=True)
class Choose(Effect):
    selector: "Selector"
    branches: Mapping[str, Effect]


@dataclass(frozen=True)
class Repeat(Effect):
    times: int
    effect: Effect
    gap: int = 0


@dataclass(frozen=True)
class Whenever(Effect):
    condition: "Condition"
    then: Effect
    otherwise: Effect = NoOp


@dataclass(frozen=True)
class OnEach(Effect):
    targets: TargetExpr
    effect: Effect



