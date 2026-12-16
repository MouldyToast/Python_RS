# api/bosses/runtime/effect_interpreter.py — port of OpenRune
# api/bosses/runtime/EffectInterpreter.kt (verified against 2026-07-14
# shallow clone)
"""EffectInterpreter — spec Effects -> our combat primitives.

Sitting-4 core set (the design doc's build-order list): Anim, Sound,
Spotanim, Hit, Projectile, Delay, Sequence (+ NoOp, trivially).
Sitting 5 adds Freeze, Poison, StatDrain — routed to
combat_commons.combat_effects (the dormant Phase 4f freeze state gains
its caller; poison stays that module's toxin-system stub, same as
OpenRune's own comment) — and dragonfire/wyvern-ice max-hit capping
through combat_commons.dragonfire_protection. EVERY
other variant is a WARN stub — logged once per effect class, skipped,
never a crash and never a silent fallback to legacy (the swing already
routed here; a stubbed effect inside it is a content-visible warning).

Engine adaptations (BossDeps -> canonical primitives, per the doc):
- access.anim / access.spotanim / soundArea -> api.player_output.output
  _play_npc_anim / _send_npc_spotanim / _synth_sound. Sound.radius is
  ignored: _synth_sound is session-targeted and this is a single-player
  server (documented simplification, same class as the legacy paths').
- access.delay(ticks) suspends a Kotlin coroutine; this server has no
  NPC coroutine — Delay instead accumulates a CLIENT-CYCLE offset
  (ticks * 30) applied to the delay field of every subsequent
  Anim/Sound/Spotanim packet in the same interpretation pass. Hit delays
  gain the same offset in whole ticks. A Delay before a Projectile only
  shifts the accompanying FX, not the projectile packet's own start
  cycle (cfg delay is part of the flight tuple) — WARNed when it occurs;
  no sitting-4/5 spec does it. Instance sequences can suspend on Wait,
  which leaves packet offsets to Delay and resumes on the instance queue.
- queueHit -> st.incoming_hits + the legacy swing's surrounding
  invariants, in the legacy order: setAttackVars (npc.last_attack,
  npc.attacking_player, st.last_combat, st.aggressive_npc_index), the
  player retaliate queue BEFORE the hit, then the IncomingHit, then the
  player defend anim (swing time for plain Hits, arrival time for
  projectile hits — combatPlayDefendAnim vs queueMagicHit clientDelay).
- Projectile carries the full legacy arrival choreography of
  _npc_swing_projectile: launch spotanim on the NPC at SPOT_CAST_HEIGHT,
  the PROJANIM packet (flight math from engine.game.proj_types), the hit
  queued at 1 + end_time // 30 ticks, defend anim + impact spotanim at
  SPOT_IMPACT_HEIGHT + hit_sound all at delay=end_time — and, for
  HitType.MAGIC hits that roll 0 damage, the universal magic splash
  (SPOT_FAILEDSPELL_IMPACT + SYNTH_SPELLFAIL) exactly as the legacy
  caster path sends it. Non-MAGIC spec types (dragonfire etc.) never
  splash.

Damage expressions:
- NpcRoll (defined HERE — an rsprox-py adaptation, not in OpenRune's
  spec) is the template layer's "same formulas" guarantee: the full
  legacy NPC roll for the enclosing Hit's style — npc_attack_roll vs the
  player's style defence roll through combat_formulas, then
  randint(0, npc_max_hit(...)), else 0. Identical computation AND
  identical RNG consumption order to _npc_swing/_npc_swing_projectile,
  which is what the sitting-4 seeded parity test pins.
- Accuracy(on, miss): OpenRune leaves the accuracy roll unimplemented
  (they evaluate `on` unconditionally); ours rolls engine accuracy for
  the Hit's style and picks on/miss — the principled reading of the
  variant, needed for "hit distribution through the same formulas".
- Fixed/Roll/Min/Max/PercentOfTargetHp port directly.

Name references arrive PRE-RESOLVED: the interpreter reads ids from the
RegisteredSpec.resolved table built at registration (never resolves in
the swing loop). Template-built specs may carry raw ints from our own
verified data tables (ELEMENTAL_SPELLS, SEQ_*); ints pass through.
"""

__all__ = ["EffectInterpreter", "NpcRoll"]

import logging
import random
from dataclasses import dataclass

from api.bosses.spec.damage_expr import (
    Accuracy, DamageExpr, Fixed, Max, Min, PercentOfTargetHp, Roll,
)
from api.bosses.spec.effect import (
    Anim, Delay, Freeze, Hit, HitType, NoOp, Poison, Projectile, Run, Scripted,
    Sequence, Sound, Spotanim, StatDrain, Wait,
)
from api.bosses.spec.boss_spec import ProjectileConfig
from api.combat.combat_commons import combat_effects, dragonfire_protection
from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND,
    HitType as EngineHitType, IncomingHit, SYNTH_SPELLFAIL,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_attack_roll, npc_max_hit, player_defence_roll,
    player_magic_defence_roll,
)
from api.combat.combat_formulas.prayer_bonuses import (
    defence_prayer_pct, magic_attack_prayer_pct,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_DEFENCE_CRUSH, PARAM_DEFENCE_MAGIC, PARAM_DEFENCE_RANGED,
    PARAM_DEFENCE_SLASH, PARAM_DEFENCE_STAB, WEARPOS_RIGHTHAND,
    worn_bonuses,
)
from api.player_output.output import (
    _play_npc_anim, _play_player_anim, _send_npc_spotanim,
    _send_player_spotanim, _synth_sound,
)
from api.stats.stats import STAT_DEFENCE, STAT_MAGIC
from engine.game.proj_types import (
    SPOT_CAST_HEIGHT, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT,
    proj_hit_delay,
)
from api.bosses.runtime.boss_fx import send_npc_projectile

logger = logging.getLogger("rsprox.bosses")

_ENGINE_HIT_TYPE = {
    HitType.MELEE: EngineHitType.MELEE,
    HitType.RANGED: EngineHitType.RANGED,
    HitType.MAGIC: EngineHitType.MAGIC,
    HitType.DRAGONFIRE: EngineHitType.MAGIC,
    HitType.DRAGONFIRE_METAL: EngineHitType.MAGIC,
    HitType.WYVERN_ICE: EngineHitType.MAGIC,
    HitType.TYPELESS: EngineHitType.TYPELESS,
}

# Kotlin: EffectInterpreter.dragonfireType(t) — spec HitType ->
# DragonfireProtection type; None for everything else.
_DRAGONFIRE_TYPE = {
    HitType.DRAGONFIRE: dragonfire_protection.CHROMATIC,
    HitType.DRAGONFIRE_METAL: dragonfire_protection.METAL,
    HitType.WYVERN_ICE: dragonfire_protection.WYVERN_ICE,
}

# WARN-once guard for stubbed effect variants (per effect class name).
_warned_stubs = set()


@dataclass(frozen=True)
class NpcRoll(DamageExpr):
    """rsprox-py adaptation (see module header): the full legacy NPC
    formula roll for the enclosing Hit's style. No fields — the style
    and all levels/bonuses come from the NPC's NpcCombatDef and the
    player's stance at swing time, exactly as in _npc_swing /
    _npc_swing_projectile."""


class EffectInterpreter:
    """One instance per swing (mirrors OpenRune constructing it inside
    runCombatTick). `entry` is the RegisteredSpec; `defs` the NPC's
    NpcCombatDef (the same object the legacy path reads)."""

    def __init__(self, equipment, session, st, npc, defs, entry,
                 encounter, tick):
        self.equipment = equipment
        self.session = session
        self.st = st
        self.npc = npc
        self.defs = defs
        self.entry = entry
        self.encounter = encounter
        self.tick = tick
        self._cdelay = 0            # accumulated client-cycle offset (Delay)

    # -- resolution table access ------------------------------------------

    def _rid(self, ref):
        """Pre-resolved lookup: ints pass through; name strings must be
        in the registration-time table (never resolved here)."""
        if isinstance(ref, int):
            return ref
        resolved = self.entry.resolved.get(ref)
        if resolved is None:
            raise KeyError(
                f"unresolved reference {ref!r} in spec from "
                f"{self.entry.source} — registration must resolve every "
                f"name (boss_combat.register bug)")
        return resolved

    # -- entry point ---------------------------------------------------------

    def run_timed(self, effect):
        """Interpret an instance ability, yielding server ticks at Wait effects."""
        if isinstance(effect, Sequence):
            for child in effect.effects:
                yield from self.run_timed(child)
        elif isinstance(effect, Wait):
            yield effect.ticks
        elif isinstance(effect, Run):
            self.encounter.last_ability_name = effect.ability
            self.encounter.last_ability_tick = self.tick
            yield from self.run_timed(self.entry.spec.abilities[effect.ability])
        elif isinstance(effect, Scripted):
            next_effect = effect.run(self)
            if next_effect is not None:
                yield from self.run_timed(next_effect)
        else:
            self.run(effect)

    def run(self, effect):
        if isinstance(effect, Sequence):
            for e in effect.effects:
                self.run(e)
        elif isinstance(effect, Scripted):
            effect.run(self)
        elif isinstance(effect, Anim):
            _play_npc_anim(self.st, self.npc, self._rid(effect.seq),
                           ANIM_PRIO_ATTACK,
                           delay=effect.delay + self._cdelay)
        elif isinstance(effect, Sound):
            # radius ignored — session-targeted synth (single-player).
            _synth_sound(self.session, self._rid(effect.synth),
                         delay=effect.delay + self._cdelay)
        elif isinstance(effect, Spotanim):
            if effect.target == "player":
                _send_player_spotanim(self.session,
                                      self._rid(effect.spot),
                                      height=effect.height,
                                      delay=effect.delay + self._cdelay,
                                      slot=effect.slot)
            else:
                _send_npc_spotanim(self.session, self.npc.slot_id,
                                   self._rid(effect.spot),
                                   height=effect.height,
                                   delay=effect.delay + self._cdelay,
                                   slot=effect.slot)
        elif isinstance(effect, Delay):
            self._cdelay += effect.ticks * 30
        elif isinstance(effect, Freeze):
            # Kotlin applyFreeze: if (random.of(outOf) < chance)
            # CombatEffects.freeze — the dormant Phase 4f state gains
            # its caller (sitting 5).
            if random.randrange(effect.out_of) < effect.chance:
                combat_effects.freeze(self.session, effect.ticks,
                                      self.tick)
        elif isinstance(effect, Poison):
            # Kotlin applyPoison -> CombatEffects.poison -> the real
            # toxin system (api/mechanics/toxins/player_poison).
            if random.randrange(effect.out_of) < effect.chance:
                combat_effects.poison(self.session, effect.damage,
                                      self.tick)
        elif isinstance(effect, StatDrain):
            # Kotlin applyStatDrain: per-entry odds roll -> statDrain.
            for entry in effect.entries:
                if random.randrange(entry.out_of) < entry.chance:
                    combat_effects.stat_drain(
                        self.session, [self._rid(entry.stat)],
                        entry.amount)
        elif isinstance(effect, Hit):
            self._apply_hit(effect)
        elif isinstance(effect, Projectile):
            self._fire_projectile(effect)
        elif effect is NoOp or isinstance(effect, type(NoOp)):
            pass
        else:
            name = type(effect).__name__
            if name not in _warned_stubs:
                _warned_stubs.add(name)
                logger.warning(
                    f"bosses: Effect.{name} interpreter support is a "
                    f"sitting-5/6 stub — skipped (spec from "
                    f"{self.entry.source})")

    # -- hits -----------------------------------------------------------------

    def _apply_hit(self, hit):
        """Plain (non-projectile) Hit — the melee-shaped path: defend
        anim at swing time, hit queued at max(1, delay) ticks."""
        damage, log = self._evaluate_damage(hit.damage, hit.type)
        damage, log = self._dragonfire_cap(damage, log, hit)
        delay = max(1, hit.delay + self._cdelay // 30)
        self._queue_hit(damage, delay, hit.type, defend_delay=self._cdelay)
        self._log_swing(hit.type, damage, log, f"hits (delay {delay}t)")

    def _fire_projectile(self, proj):
        session, npc = self.session, self.npc
        if self._cdelay:
            logger.warning(
                "bosses: Delay before Projectile shifts FX but not the "
                f"projectile start cycle (spec from {self.entry.source})")
        if isinstance(proj.travel, tuple):
            cfg = proj.travel
        elif proj.travel is not None:
            cfg = self._rid(proj.travel)
        else:
            c = proj.config or ProjectileConfig()
            cfg = (c.start_height, c.end_height, c.start_delay, c.angle,
                   c.travel_time, c.progress, c.step_multiplier)
        if proj.launch is not None:
            _send_npc_spotanim(session, npc.slot_id, self._rid(proj.launch),
                               height=SPOT_CAST_HEIGHT, delay=self._cdelay)
        source_tile = proj.source_tile(npc, session) if proj.source_tile else None
        end_time = send_npc_projectile(
            session, npc, self._rid(proj.spotanim), cfg, source_tile=source_tile,
        )
        if proj.hit is None:
            return
        hit = proj.hit
        damage, log = self._evaluate_damage(hit.damage, hit.type)
        damage, log = self._dragonfire_cap(damage, log, hit)
        hit_delay = proj.hit_delay
        if hit_delay is None:
            hit_delay = proj_hit_delay(end_time)
        # Arrival choreography: defend anim at clientDelay (= end_time),
        # then impact-or-splash FX at the same delay (legacy order).
        queued_hit = self._queue_hit(damage, hit_delay, hit.type, defend_delay=end_time)
        if proj.on_hit_queued is not None:
            proj.on_hit_queued(self, queued_hit)
        if damage > 0:
            if proj.impact is not None:
                _send_player_spotanim(session, self._rid(proj.impact),
                                      height=SPOT_IMPACT_HEIGHT,
                                      delay=end_time)
            if proj.hit_sound is not None:
                _synth_sound(session, self._rid(proj.hit_sound),
                             delay=end_time)
        elif hit.type is HitType.MAGIC:
            # Universal magic splash — legacy caster-path parity.
            _send_player_spotanim(session, SPOT_FAILEDSPELL_IMPACT,
                                  height=SPOT_IMPACT_HEIGHT,
                                  delay=end_time)
            _synth_sound(session, SYNTH_SPELLFAIL, delay=end_time)
        self._log_swing(
            hit.type, damage, log,
            f"casts/shoots endTime={end_time}cc hitDelay={hit_delay}t")

    def _dragonfire_cap(self, damage, log, hit):
        """Kotlin: dragonfireType(hit.type)?.let { cap =
        DragonfireProtection.resolveMaxHit(t, dfType, damageMax(damage));
        damage = if (cap <= 0) 0 else random.of(cap + 1) } — verbatim,
        including the re-roll (the initial evaluation is discarded for
        dragonfire types, same RNG consumption as OpenRune)."""
        df_type = _DRAGONFIRE_TYPE.get(hit.type)
        if df_type is None:
            return damage, log
        cap = dragonfire_protection.resolve_max_hit(
            self.session, df_type, self._damage_max(hit.damage))
        damage = 0 if cap <= 0 else random.randrange(cap + 1)
        return damage, f"{log} dfcap={cap}"

    def _damage_max(self, expr):
        """Kotlin: damageMax(expr) — Roll -> high, Fixed -> value,
        else a full evaluation (consumes RNG, per the Kotlin)."""
        if isinstance(expr, Roll):
            return expr.high
        if isinstance(expr, Fixed):
            return expr.value
        damage, _ = self._evaluate_damage(expr, HitType.TYPELESS)
        return damage

    def _queue_hit(self, damage, hit_delay, spec_type, defend_delay):
        """setAttackVars + retaliate BEFORE the hit + the hit + the
        player defend anim — verbatim the legacy swing invariants."""
        from api.combat.combat_scripts.combat_nvp import _player_block_anim
        session, st, npc = self.session, self.st, self.npc
        npc.last_attack = self.tick
        npc.attacking_player = session.slot_id
        st.last_combat = self.tick
        st.aggressive_npc_index = npc.slot_id
        st.player_retaliate_queue.append([npc.slot_id, self.tick + 1])
        hit = IncomingHit(
            source_index=npc.slot_id, damage=damage, land_tick=self.tick + hit_delay,
            hit_type=_ENGINE_HIT_TYPE[spec_type])
        st.incoming_hits.append(hit)
        _play_player_anim(session, st,
                          _player_block_anim(self.equipment, session),
                          ANIM_PRIO_DEFEND, delay=defend_delay)
        return hit

    # -- damage evaluation ------------------------------------------------------

    def _style_rolls(self, spec_type):
        """(atk_roll, def_roll, max_hit) through combat_formulas for the
        Hit's style — verbatim the legacy per-style blocks."""
        session, defs, equipment = self.session, self.defs, self.equipment
        weapon = session.worn[WEARPOS_RIGHTHAND]
        wid = weapon[0] if weapon is not None else None
        com_mode = session.varps.get_varp(43)
        _, style = equipment.stance_type_style(wid, com_mode)
        bonuses = worn_bonuses(equipment, session)
        engine_type = _ENGINE_HIT_TYPE[spec_type]
        if engine_type == EngineHitType.MAGIC:
            atk = npc_attack_roll(defs.magic, defs.attack_magic)
            deff = player_magic_defence_roll(
                session.stats[STAT_MAGIC][0],
                session.stats[STAT_DEFENCE][0], style,
                bonuses[PARAM_DEFENCE_MAGIC],
                defence_prayer_pct(session),
                magic_attack_prayer_pct(session))
            mx = npc_max_hit(defs.magic, defs.magic_strength)
        elif engine_type == EngineHitType.RANGED:
            atk = npc_attack_roll(defs.ranged, defs.attack_ranged)
            deff = player_defence_roll(
                session.stats[STAT_DEFENCE][0], style,
                bonuses[PARAM_DEFENCE_RANGED],
                defence_prayer_pct(session))
            mx = npc_max_hit(defs.ranged, defs.ranged_strength)
        else:                       # melee (typeless hits never roll)
            atype = defs.attack_type
            if atype not in ("stab", "slash", "crush"):
                atype = "crush"
            atk = npc_attack_roll(defs.attack, defs.attack_melee)
            deff = player_defence_roll(
                session.stats[STAT_DEFENCE][0], style,
                {"stab": bonuses[PARAM_DEFENCE_STAB],
                 "slash": bonuses[PARAM_DEFENCE_SLASH],
                 "crush": bonuses[PARAM_DEFENCE_CRUSH]}[atype],
                defence_prayer_pct(session))
            mx = npc_max_hit(defs.strength, defs.melee_strength)
        return atk, deff, mx

    def _evaluate_damage(self, expr, spec_type):
        """-> (damage, log_detail). RNG consumption order matches the
        legacy swing: random.random() for accuracy, then randint for the
        damage roll."""
        if isinstance(expr, NpcRoll):
            atk, deff, mx = self._style_rolls(spec_type)
            p = hit_chance(atk, deff)
            damage = random.randint(0, mx) if random.random() < p else 0
            return damage, f"atk={atk} def={deff} p={p:.3f} max={mx}"
        if isinstance(expr, Fixed):
            return expr.value, "fixed"
        if isinstance(expr, Roll):
            return random.randint(expr.low, expr.high), \
                f"roll({expr.low},{expr.high})"
        if isinstance(expr, Accuracy):
            atk, deff, _ = self._style_rolls(spec_type)
            p = hit_chance(atk, deff)
            branch = expr.on if random.random() < p else expr.miss
            damage, sub = self._evaluate_damage(branch, spec_type)
            return damage, f"acc(p={p:.3f}) {sub}"
        if isinstance(expr, PercentOfTargetHp):
            return int(self.session.hp * expr.fraction), "pct_hp"
        if isinstance(expr, Min):
            a, _ = self._evaluate_damage(expr.a, spec_type)
            b, _ = self._evaluate_damage(expr.b, spec_type)
            return min(a, b), "min"
        if isinstance(expr, Max):
            a, _ = self._evaluate_damage(expr.a, spec_type)
            b, _ = self._evaluate_damage(expr.b, spec_type)
            return max(a, b), "max"
        raise TypeError(f"DamageExpr not understood: {expr!r}")

    def _log_swing(self, spec_type, damage, detail, what):
        logger.info(
            f"[{self.session.username}] {self.npc.name} "
            f"[spec:{self.encounter.last_ability_name}] {what} "
            f"({spec_type.value}): {detail} dmg={damage}")
