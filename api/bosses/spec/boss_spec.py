# api/bosses/spec/boss_spec.py — port of OpenRune api/bosses/spec/BossSpec.kt
# (verified against 2026-07-14 shallow clone)
"""BossSpec and its component dataclasses: BossStats, PhaseSpec, ForcedAbility,
TriggerSpec, TelegraphSpec, ProjectileConfig.

All asset references are unresolved RSCM name strings ("npc.*", "seq.*",
"spotanim.*", ...) at this layer — resolution through sym_resolve is the
loader/runtime's job (sitting 4). Full field sets are ported even where
initially unused, so ported specs never need trimming.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Mapping, Optional
from typing import Sequence as SequenceT

from api.bosses.spec.selector import Selector, WeightedRandom

if TYPE_CHECKING:  # annotation-only; avoids runtime import cycles
    from api.bosses.spec.condition import Condition
    from api.bosses.spec.effect import Effect


@dataclass(frozen=True)
class BossStats:
    attack_rate: int = 4  # Kotlin: attackRate
    aggression_radius: int = 8  # Kotlin: aggressionRadius
    retaliate_on_hit: bool = True  # Kotlin: retaliateOnHit
    hit_floor: Optional[int] = None  # Kotlin: hitFloor
    attack_range: Optional[int] = None  # Explicit standoff for scripted attacks.


@dataclass(frozen=True)
class ForcedAbility:
    period: int
    ability: str
    attack_min: Optional[int] = None  # Kotlin: attackMin
    attack_max: Optional[int] = None  # Kotlin: attackMax


@dataclass(frozen=True)
class PhaseSpec:
    """Kotlin requires `name` first; in Python it defaults to None because the
    dsl carries phase names as dict keys — `boss()` fills it from the key."""

    name: Optional[str] = None
    entry_hp: Optional[float] = None  # Kotlin: entryHp
    transmog: Optional[str] = None  # "npc.*"
    lock_movement: bool = False  # Kotlin: lockMovement
    exit_after: Optional[int] = None  # Kotlin: exitAfter
    next_phase: Optional[str] = None  # Kotlin: nextPhase
    idle_anim: Optional[str] = None  # "seq.*"; Kotlin: idleAnim
    entry: Optional[str] = None  # ability name
    exit: Optional[str] = None  # ability name
    selector: Selector = WeightedRandom()
    force_abilities: SequenceT[ForcedAbility] = ()  # Kotlin: forceAbilities


@dataclass(frozen=True)
class TriggerSpec:
    condition: "Condition"
    effect: "Effect"


@dataclass(frozen=True)
class TelegraphSpec:
    spotanim: str  # "spotanim.*"
    windup: int


@dataclass(frozen=True)
class ProjectileConfig:
    start_height: int = 43  # Kotlin: startHeight
    end_height: int = 31  # Kotlin: endHeight
    start_delay: int = 51  # Kotlin: startDelay
    travel_time: int = 56  # Kotlin: travelTime
    angle: int = 10
    progress: int = 15
    step_multiplier: int = 5  # Kotlin: stepMultiplier


@dataclass(frozen=True)
class BossSpec:
    npc_types: SequenceT[str]  # "npc.*"; Kotlin: npcTypes
    stats: BossStats
    abilities: Mapping[str, "Effect"]
    phases: Mapping[str, PhaseSpec]
    triggers: SequenceT[TriggerSpec]
    instance_driven: bool = False
