# api/bosses/runtime/boss_encounter.py — port of OpenRune
# api/bosses/runtime/BossEncounter.kt (verified against 2026-07-14
# shallow clone)
"""BossEncounter — per-NPC live combat state: current phase, ability
cooldowns, rotation cursor, forced-ability counters, fired triggers.

Adaptations from the Kotlin:
- npc.hitpoints/baseHitpointsLvl -> npc.hp / max(1, npc.max_hp)
  (_ensure_npc_hp populates both at engage).
- transitionTo's engine calls (setIdleAnim / movementLocked /
  clearFacingLock) have no rsprox equivalents yet — our NPCs only move
  through the legacy chase/escape steps and carry no idle-anim override.
  Stubbed with comments; they gain bodies with the sitting-6 boss work.
- isWithinDistance(target, 1) -> chebyshev distance from the nearest
  footprint tile <= 1 (the same bounds distance the legacy swing uses).
- Kotlin Random -> the module-level `random` (seedable in tests).
- select_weighted_random returns a single available entry WITHOUT
  consuming randomness (OpenRune rolls Random.nextInt(totalWeight) even
  for one entry). This keeps the RNG stream of a single-ability template
  spec identical to the legacy swing path — the sitting-4 parity gate
  compares the two under one seed.
- Conditions the Kotlin evaluates to false pending engine support
  (EveryNTicks, OnPhaseTick, IncomingHitDamageAtLeast, PlayerEnterRange,
  TargetPraying) do the same here, ported verbatim.
"""

__all__ = ["BossEncounter"]

import random

from api.bosses.spec.condition import (
    Always, And, Condition, EveryNTicks, HpBelow, HpExact,
    IncomingHitDamageAtLeast, InPhase, Not, OnDeath, OnPhaseTick, OnSpawn,
    Or, PlayerEnterRange, TargetPraying, WithinMeleeRange,
)
from api.bosses.spec.selector import Conditional, Rotation, WeightedRandom


def _bounds_distance(npc, px, pz):
    """Chebyshev distance from the player tile to the nearest tile of the
    NPC's size x size footprint — the legacy swing's dist computation."""
    size = npc.size
    nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
    return max(abs(px - nx), abs(pz - nz))


class BossEncounter:
    def __init__(self, npc, spec):
        self.npc = npc
        self.spec = spec
        self.current_phase_name = next(iter(spec.phases), "")
        self.phase_entered_tick = 0
        self.last_ability_tick = 0
        self.last_ability_name = None
        self.invulnerable = False
        self.damage_scale = 1.0
        self.lethal_handled = False
        self.instance_run = None

        self.fired_triggers = set()
        self.fired_phase_entries = set()
        self._cooldowns = {}
        self._rotation_cursor = 0
        self._basic_attack_count = 0
        self._force_attack_threshold = -1
        # Kotlin init: npc.movementLocked = currentPhase?.lockMovement —
        # no movement-lock exists on our Npc yet (sitting 6).

    @property
    def current_phase(self):
        return self.spec.phases.get(self.current_phase_name)

    def transition_to(self, phase_name, tick):
        self.current_phase_name = phase_name
        self.phase_entered_tick = tick
        self._rotation_cursor = 0
        self._cooldowns.clear()
        self._basic_attack_count = 0
        self._force_attack_threshold = -1
        # Kotlin: setIdleAnim/clearIdleAnim, movementLocked,
        # clearFacingLock — engine support pending (sitting 6).

    # -- ability selection --------------------------------------------------

    def select_ability(self, selector, tick, session=None):
        phase = self.current_phase
        if phase is None:
            return None

        for forced in phase.force_abilities:
            if forced.attack_min is not None:
                continue
            elapsed = tick - self.phase_entered_tick
            if elapsed > 0 and forced.period > 0 and elapsed % forced.period == 0:
                return forced.ability

        attack_forced = next(
            (f for f in phase.force_abilities if f.attack_min is not None),
            None)
        if attack_forced is not None:
            if self._force_attack_threshold < 0:
                self._force_attack_threshold = self._random_threshold(
                    attack_forced)
            if self._basic_attack_count >= self._force_attack_threshold:
                self._basic_attack_count = 0
                self._force_attack_threshold = self._random_threshold(
                    attack_forced)
                return attack_forced.ability

        if isinstance(selector, WeightedRandom):
            selected = self._select_weighted_random(selector, tick, session)
        elif isinstance(selector, Rotation):
            selected = self._select_rotation(selector)
        elif isinstance(selector, Conditional):
            selected = None     # Kotlin: is Selector.Conditional -> null
        else:
            selected = None
        if selected is not None and attack_forced is not None:
            self._basic_attack_count += 1
        return selected

    @staticmethod
    def _random_threshold(forced):
        if forced.attack_min is None:
            return 2 ** 31 - 1
        lo = forced.attack_min
        hi = max(forced.attack_max if forced.attack_max is not None else lo,
                 lo)
        return lo if hi == lo else random.randint(lo, hi)

    def _select_weighted_random(self, selector, tick, session):
        available = []
        for ref in selector.entries:
            last = self._cooldowns.get(ref.ability)
            on_cooldown = last is not None and tick - last < ref.cooldown
            if not on_cooldown and self.evaluate(ref.requires, session):
                available.append(ref)
        if not available:
            return None
        if len(available) == 1:         # RNG-parity adaptation (see header)
            ref = available[0]
            self._cooldowns[ref.ability] = tick
            self.last_ability_name = ref.ability
            return ref.ability
        total = sum(r.weight for r in available)
        if total <= 0:
            return None
        roll = random.randrange(total)
        for ref in available:
            roll -= ref.weight
            if roll < 0:
                self._cooldowns[ref.ability] = tick
                self.last_ability_name = ref.ability
                return ref.ability
        return available[-1].ability

    def _select_rotation(self, selector):
        if not selector.sequence:
            return None
        ability = selector.sequence[
            self._rotation_cursor % len(selector.sequence)]
        self._rotation_cursor += 1
        return ability

    # -- condition evaluation ------------------------------------------------

    def evaluate(self, condition, session=None):
        npc = self.npc
        if condition is Always or isinstance(condition, type(Always)):
            return True
        if condition is OnSpawn or condition is OnDeath:
            return False
        if condition is WithinMeleeRange or isinstance(
                condition, type(WithinMeleeRange)):
            return (session is not None and _bounds_distance(
                npc, session.cur_x, session.cur_z) <= 1)
        if isinstance(condition, HpBelow):
            fraction = npc.hp / max(1, npc.max_hp)
            return fraction < condition.fraction
        if isinstance(condition, HpExact):
            return npc.hp == condition.hp
        if isinstance(condition, InPhase):
            return self.current_phase_name == condition.phase
        if isinstance(condition, Not):
            return not self.evaluate(condition.c, session)
        if isinstance(condition, And):
            return (self.evaluate(condition.a, session)
                    and self.evaluate(condition.b, session))
        if isinstance(condition, Or):
            return (self.evaluate(condition.a, session)
                    or self.evaluate(condition.b, session))
        if isinstance(condition, (EveryNTicks, OnPhaseTick,
                                  IncomingHitDamageAtLeast,
                                  PlayerEnterRange, TargetPraying)):
            return False        # Kotlin: false pending engine support
        return False
