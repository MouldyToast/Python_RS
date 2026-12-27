# api/bosses/dsl/boss_dsl.py — port of OpenRune api/bosses/dsl/BossDsl.kt
# (verified against 2026-07-14 shallow clone; validation logic inlined from
# api/bosses/validation/SpecValidator.kt — Appendix B maps no separate module)
"""The spec-authoring entry points: boss(), ability(), phase(), weighted(),
rotation(), conditional(), force_every(), force_every_attacks().

Kotlin's receiver-lambda builders become keyword-argument calls, per the
design doc's authoring form:

    spec = boss("npc.king_dragon",
        stats=dict(attack_rate=4, aggression_radius=8),
        abilities={
            "melee": ability(anim="seq.dragon_attack",
                             hit=Hit(Roll(0, 25), "melee")),
        },
        phases={"combat": phase(selector=weighted(
            ("melee", 3, WithinMeleeRange),
        ))},
    )

`boss()` validates the assembled spec (dangling ability/phase references,
empty ability/phase maps, ambiguous entry_hp values) and raises ValueError
listing every problem — mirroring BossSpecBuilder.build()'s SpecValidator
pass. Zero engine imports; name strings stay unresolved at this layer.
"""

from __future__ import annotations

import dataclasses
from typing import Dict, List, Mapping, Optional
from typing import Sequence as SequenceT
from typing import Tuple, Union

from api.bosses.spec.boss_spec import (
    BossSpec,
    BossStats,
    ForcedAbility,
    PhaseSpec,
    TriggerSpec,
)
from api.bosses.spec.condition import Always, Condition
from api.bosses.spec.effect import (
    Anim,
    Broadcast,
    Choose,
    Delay,
    Effect,
    Freeze,
    Hit,
    OnEach,
    Parallel,
    Poison,
    Projectile,
    Repeat,
    Run,
    Say,
    Sequence,
    Sound,
    Spotanim,
    StatDrain,
    StatDrainEntry,
    TransitionTo,
    Whenever,
)
from api.bosses.spec.selector import (
    AbilityRef,
    Conditional,
    PhaseRef,
    Rotation,
    Selector,
    WeightedRandom,
    WeightedRef,
)

# ---------------------------------------------------------------------------
# ability()
# ---------------------------------------------------------------------------

_ABILITY_ORDER_DOC = """Canonical assembly order (Kotlin uses call order; the
keyword form fixes one, chosen to match every DragonDsl/KBD usage pattern):
anim, say, sound, delay, broadcast, spotanim, *effects (raw positional,
in the order given), projectile, hit, poison, freeze, stat_drain, run,
transition_to."""


def ability(
    *effects: Effect,
    anim: Union[str, Anim, None] = None,
    say: Union[str, Say, None] = None,
    sound: Union[str, Sound, None] = None,
    delay: Union[int, Delay, None] = None,
    broadcast: Union[str, Broadcast, None] = None,
    spotanim: Union[Spotanim, None] = None,
    projectile: Optional[Projectile] = None,
    hit: Optional[Hit] = None,
    poison: Union[int, Poison, None] = None,
    freeze: Union[int, Freeze, None] = None,
    stat_drain: Union[StatDrain, SequenceT[StatDrainEntry], None] = None,
    run: Union[str, AbilityRef, Run, None] = None,
    transition_to: Union[str, PhaseRef, TransitionTo, None] = None,
) -> Effect:
    """Assemble an ability Effect. Mirrors AbilityBuilder.build(): a single
    effect is returned directly, multiple effects wrap in Sequence.

    Raw Effect instances may be passed positionally (Kotlin `include(...)`)
    for anything the keywords don't cover or for custom ordering.
    """
    out: List[Effect] = []
    if anim is not None:
        out.append(Anim(anim) if isinstance(anim, (str, int)) else anim)
    if say is not None:
        out.append(Say(say) if isinstance(say, str) else say)
    if sound is not None:
        out.append(Sound(sound) if isinstance(sound, str) else sound)
    if delay is not None:
        out.append(Delay(delay) if isinstance(delay, int) else delay)
    if broadcast is not None:
        out.append(Broadcast(broadcast) if isinstance(broadcast, str) else broadcast)
    if spotanim is not None:
        out.append(Spotanim(spotanim) if isinstance(spotanim, str) else spotanim)
    out.extend(effects)
    if projectile is not None:
        out.append(projectile)
    if hit is not None:
        out.append(hit)
    if poison is not None:
        out.append(Poison(poison) if isinstance(poison, int) else poison)
    if freeze is not None:
        out.append(Freeze(freeze) if isinstance(freeze, int) else freeze)
    if stat_drain is not None:
        if isinstance(stat_drain, StatDrain):
            out.append(stat_drain)
        else:  # sequence of StatDrainEntry
            out.append(StatDrain(list(stat_drain)))
    if run is not None:
        if isinstance(run, Run):
            out.append(run)
        elif isinstance(run, AbilityRef):
            out.append(Run(run.name))
        else:
            out.append(Run(run))
    if transition_to is not None:
        if isinstance(transition_to, TransitionTo):
            out.append(transition_to)
        elif isinstance(transition_to, PhaseRef):
            out.append(TransitionTo(transition_to.name))
        else:
            out.append(TransitionTo(transition_to))
    if not out:
        raise ValueError("ability() requires at least one effect.")
    return out[0] if len(out) == 1 else Sequence(out)


# ---------------------------------------------------------------------------
# phase() + forced-ability helpers
# ---------------------------------------------------------------------------


def phase(
    name: Optional[str] = None,
    entry_hp: Optional[float] = None,
    transmog: Optional[str] = None,
    lock_movement: bool = False,
    exit_after: Optional[int] = None,
    next_phase: Optional[str] = None,
    idle_anim: Optional[str] = None,
    entry: Optional[str] = None,
    exit: Optional[str] = None,
    selector: Optional[Selector] = None,
    force_abilities: SequenceT[ForcedAbility] = (),
) -> PhaseSpec:
    """Build a PhaseSpec. `name` may be omitted — boss() fills it from the
    phases dict key (and errors if a given name mismatches the key)."""
    return PhaseSpec(
        name=name,
        entry_hp=entry_hp,
        transmog=transmog,
        lock_movement=lock_movement,
        exit_after=exit_after,
        next_phase=next_phase,
        idle_anim=idle_anim,
        entry=entry,
        exit=exit,
        selector=selector if selector is not None else WeightedRandom(),
        force_abilities=tuple(force_abilities),
    )


def force_every(period: int, ability: Union[str, AbilityRef]) -> ForcedAbility:
    """Kotlin: PhaseBuilder.forceEvery(period, ability)."""
    name = ability.name if isinstance(ability, AbilityRef) else ability
    return ForcedAbility(period=period, ability=name)


def force_every_attacks(
    min: int, max: int, ability: Union[str, AbilityRef]
) -> ForcedAbility:
    """Kotlin: PhaseBuilder.forceEveryAttacks(min, max, ability)."""
    name = ability.name if isinstance(ability, AbilityRef) else ability
    return ForcedAbility(period=0, ability=name, attack_min=min, attack_max=max)


# ---------------------------------------------------------------------------
# selector builders
# ---------------------------------------------------------------------------

_WeightedEntry = Union[str, AbilityRef, WeightedRef, tuple]


def _weighted_ref(entry: _WeightedEntry) -> WeightedRef:
    if isinstance(entry, WeightedRef):
        return entry
    if isinstance(entry, AbilityRef):
        return WeightedRef(entry.name)
    if isinstance(entry, str):
        return WeightedRef(entry)
    if isinstance(entry, tuple):
        if not 1 <= len(entry) <= 4:
            raise ValueError(
                "weighted() tuple must be (ability[, weight[, requires"
                f"[, cooldown]]]), got {entry!r}"
            )
        ability = entry[0].name if isinstance(entry[0], AbilityRef) else entry[0]
        weight = entry[1] if len(entry) > 1 else 1
        requires = entry[2] if len(entry) > 2 else Always
        cooldown = entry[3] if len(entry) > 3 else 0
        return WeightedRef(ability, weight=weight, cooldown=cooldown, requires=requires)
    raise TypeError(f"weighted() entry not understood: {entry!r}")


def weighted(*entries: _WeightedEntry, no_repeat_bias: float = 0.5) -> WeightedRandom:
    """Build a WeightedRandom selector. Entry forms:
    "ability" | AbilityRef | WeightedRef |
    (ability,) | (ability, weight) | (ability, weight, requires) |
    (ability, weight, requires, cooldown)."""
    return WeightedRandom(
        entries=tuple(_weighted_ref(e) for e in entries),
        no_repeat_bias=no_repeat_bias,
    )


def rotation(*abilities: Union[str, AbilityRef]) -> Rotation:
    """Build a Rotation selector from ability names in cast order."""
    return Rotation(
        sequence=tuple(a.name if isinstance(a, AbilityRef) else a for a in abilities)
    )


def conditional(
    *branches: Tuple[Condition, Union[str, AbilityRef]],
    fallback: Union[str, AbilityRef],
) -> Conditional:
    """Build a Conditional selector from (condition, ability) pairs."""
    return Conditional(
        branches=tuple(
            (c, a.name if isinstance(a, AbilityRef) else a) for c, a in branches
        ),
        fallback=fallback.name if isinstance(fallback, AbilityRef) else fallback,
    )


# ---------------------------------------------------------------------------
# boss()
# ---------------------------------------------------------------------------

_TriggerLike = Union[TriggerSpec, Tuple[Condition, Effect]]


def boss(
    *npc_types: str,
    stats: Union[BossStats, Mapping[str, object], None] = None,
    abilities: Optional[Mapping[str, Effect]] = None,
    phases: Optional[Mapping[str, PhaseSpec]] = None,
    triggers: SequenceT[_TriggerLike] = (),
    instance_driven: bool = False,
) -> BossSpec:
    """Assemble and validate a BossSpec. Mirrors BossSpecBuilder.build().

    `stats` accepts a BossStats or a plain dict of its fields. `triggers`
    entries may be TriggerSpec or (Condition, Effect) tuples. Phase names are
    filled from the phases dict keys. Raises ValueError listing every
    validation problem found.
    """
    if not npc_types:
        raise ValueError("A boss spec must declare at least one npc type.")

    if stats is None:
        boss_stats = BossStats()
    elif isinstance(stats, BossStats):
        boss_stats = stats
    else:
        boss_stats = BossStats(**dict(stats))

    named_phases: Dict[str, PhaseSpec] = {}
    for key, p in (phases or {}).items():
        if p.name is None:
            p = dataclasses.replace(p, name=key)
        elif p.name != key:
            raise ValueError(
                f"Phase name {p.name!r} does not match its dict key {key!r}."
            )
        named_phases[key] = p

    trigger_specs: List[TriggerSpec] = []
    for t in triggers:
        if isinstance(t, TriggerSpec):
            trigger_specs.append(t)
        else:
            condition, effect = t
            trigger_specs.append(TriggerSpec(condition, effect))

    spec = BossSpec(
        npc_types=tuple(npc_types),
        stats=boss_stats,
        abilities=dict(abilities or {}),
        phases=named_phases,
        triggers=tuple(trigger_specs),
        instance_driven=instance_driven,
    )
    errors = _validate(spec)
    if errors:
        raise ValueError(
            f"Boss spec invalid for '{', '.join(spec.npc_types)}':\n"
            + "\n".join(f" - {e}" for e in errors)
        )
    return spec


# ---------------------------------------------------------------------------
# validation — port of api/bosses/validation/SpecValidator.kt
# ---------------------------------------------------------------------------


def _validate(spec: BossSpec) -> List[str]:
    errors: List[str] = []
    phase_names = set(spec.phases.keys())
    ability_names = set(spec.abilities.keys())
    boss_name = ", ".join(spec.npc_types)

    if not spec.abilities:
        errors.append(f"Boss '{boss_name}' has no abilities defined.")
    if not spec.phases:
        errors.append(f"Boss '{boss_name}' has no phases defined.")

    for phase_name, p in spec.phases.items():
        if spec.instance_driven and p.entry is None:
            errors.append(f"Instance phase '{phase_name}' requires an entry ability.")
        if p.entry is not None and p.entry not in ability_names:
            errors.append(
                f"Phase '{phase_name}' entry ability '{p.entry}' does not exist."
            )
        if p.exit is not None and p.exit not in ability_names:
            errors.append(
                f"Phase '{phase_name}' exit ability '{p.exit}' does not exist."
            )
        for forced in p.force_abilities:
            if forced.ability not in ability_names:
                errors.append(
                    f"Phase '{phase_name}' forced ability '{forced.ability}' "
                    "does not exist."
                )
        _validate_selector(p.selector, phase_name, ability_names, errors)

    for trigger in spec.triggers:
        _validate_effect(trigger.effect, ability_names, phase_names, errors)

    for ability_name, effect in spec.abilities.items():
        _validate_effect(
            effect, ability_names, phase_names, errors, context=f"ability '{ability_name}'"
        )

    hp_values = [p.entry_hp for p in spec.phases.values() if p.entry_hp is not None]
    if len(hp_values) != len(set(hp_values)):
        errors.append(
            "Multiple phases share the same entry_hp value — ambiguous "
            "transition order."
        )
    return errors


def _validate_selector(
    selector: Selector,
    context: str,
    ability_names: set,
    errors: List[str],
) -> None:
    if isinstance(selector, WeightedRandom):
        for ref in selector.entries:
            if ref.ability not in ability_names:
                errors.append(
                    f"Selector in '{context}' references ability "
                    f"'{ref.ability}' which does not exist."
                )
    elif isinstance(selector, Rotation):
        for name in selector.sequence:
            if name not in ability_names:
                errors.append(
                    f"Rotation in '{context}' references ability '{name}' "
                    "which does not exist."
                )
    elif isinstance(selector, Conditional):
        for _, name in selector.branches:
            if name not in ability_names:
                errors.append(
                    f"Conditional in '{context}' references ability '{name}' "
                    "which does not exist."
                )
        if selector.fallback not in ability_names:
            errors.append(
                f"Conditional fallback in '{context}' references ability "
                f"'{selector.fallback}' which does not exist."
            )


def _validate_effect(
    effect: Effect,
    ability_names: set,
    phase_names: set,
    errors: List[str],
    context: str = "",
) -> None:
    prefix = f"{context}: " if context else ""
    if isinstance(effect, Run):
        if effect.ability not in ability_names:
            errors.append(
                f"{prefix}Run references ability '{effect.ability}' which "
                "does not exist."
            )
    elif isinstance(effect, TransitionTo):
        if effect.phase not in phase_names:
            errors.append(
                f"{prefix}TransitionTo references phase '{effect.phase}' "
                "which does not exist."
            )
    elif isinstance(effect, (Sequence, Parallel)):
        for e in effect.effects:
            _validate_effect(e, ability_names, phase_names, errors, context)
    elif isinstance(effect, Repeat):
        _validate_effect(effect.effect, ability_names, phase_names, errors, context)
    elif isinstance(effect, Whenever):
        _validate_effect(effect.then, ability_names, phase_names, errors, context)
        _validate_effect(effect.otherwise, ability_names, phase_names, errors, context)
    elif isinstance(effect, OnEach):
        _validate_effect(effect.effect, ability_names, phase_names, errors, context)
    elif isinstance(effect, Choose):
        _validate_selector(effect.selector, context, ability_names, errors)
        for e in effect.branches.values():
            _validate_effect(e, ability_names, phase_names, errors, context)
