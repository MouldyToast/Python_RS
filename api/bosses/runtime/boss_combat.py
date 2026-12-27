# api/bosses/runtime/boss_combat.py - port of OpenRune
# api/bosses/runtime/BossCombat.kt + BossPluginScript.kt (verified against
# 2026-07-14 shallow clone). BossDeps.kt becomes the plain `server`
"""BossCombat - spec registration (startup) and the spec swing entry
(runtime), the two halves of the Kotlin object:

register(server, spec, source, npc_ids=None)
    Mirrors BossCombat.register: validate, resolve every RSCM name ONCE,
    hand the spec to the EncounterRegistry per npc type id. Kotlin's
    onAiOpPlayer2/onAiApPlayer2 event wiring becomes the registry-first
    check in combat_nvp._npc_swing (the v3.1 runtime hook); the
    onModifyNpcHit / onLethal hooks and the Respawn/Delete resets land
    with the sitting-6 boss work (death-time encounter removal is wired
    now, in combat_pvn._start_death).

npc_swing_spec(equipment, session, st, npc, defs, tick, entry)
    Mirrors runCombatTick, adapted to the legacy swing calling
    convention: the attack-rate gate already fired upstream
    (npc_combat_tick's `tick >= npc.action_delay`), so this resets
    npc.action_delay from spec.stats.attack_rate - exactly where the
    legacy swing resets it from defs.attackrate. Auto phase transitions
    and one-shot triggers run at swing time (OpenRune checks them every
    interaction tick; the rate-gated timing difference is a documented
    sitting-6 review item - no sitting-4/5 spec carries triggers or
    multi-phase timing that could observe it).

RSCM resolution (the port-compatibility rule, resolved ONCE here):
    seq.*       osrs-dumps seq.sym          (sym_resolve)
    spotanim.*  osrs-dumps graphic.sym      (spotanims are "graphics")
    synth.*     synth.sym
    npc.*       npc.sym
    obj.*       obj.sym
    stat.*      stat.sym
    projanim.*  boss_fx.PROJANIM_BY_NAME    (OpenRune projanim.rscm names
                                             -> PROJ_* flight tuples)
    Numeric suffixes pass through ("npc.512"); raw ints in spec fields
    pass through untouched - template-built specs carry verified ids
    from our own data tables (ELEMENTAL_SPELLS, SEQ_*/SPOT_*), and
    re-deriving names for them would only add failure modes. Hand-written
    ports keep the OpenRune string form.
    An unresolvable name raises ValueError naming the reference - the
    loader collects these into the startup-error list (deterministic:
    never a silent skip).
"""

__all__ = ["npc_swing_spec", "register"]

import logging

from api.bosses.runtime.boss_fx import resolve_projanim
from api.bosses.runtime.effect_interpreter import EffectInterpreter
from engine.world import current_world
from api.bosses.spec.boss_spec import BossSpec
from api.bosses.spec.effect import (
    Anim, Choose, Debris, Freeze, Hit, MapSpotanim, OnEach, Parallel,
    Poison, Projectile, Repeat, Run, Scripted, Sequence, Sound, Spotanim, StatDrain,
    Summon, Transmog, Wait, Whenever,
)

logger = logging.getLogger("rsprox.bosses")

# Interpreter-supported set - sitting 4 core (Anim/Sound/Spotanim/Hit/
# Projectile/Sequence + Delay/NoOp) plus the sitting-5 status effects
# (Freeze/Poison/StatDrain). Anything else in a registered spec is
# WARNed at registration (named file) and stubbed at runtime.
_CORE_EFFECTS = (Anim, Sound, Spotanim, Hit, Projectile, Sequence,
                 Freeze, Poison, Scripted, StatDrain)

_SYM_FILES = {
    "seq": "seq.sym",
    "spotanim": "spotanim.sym",     # rsmod .data/symbols drop-in - the
    #   rev-239 osrs-dumps sym set has NO spotanim names (its
    #   graphic.sym is interface sprites, correcting the design doc's
    #   table); install spotanim.sym into <osrs-dumps>/symbols/.
    "synth": "synth.sym",
    "npc": "npc.sym",
    "obj": "obj.sym",
    "stat": "stat.sym",
}


# ---------------------------------------------------------------------------
# reference walking + resolution
# ---------------------------------------------------------------------------

def _iter_effect_refs(effect):
    """Yield (kind, ref) for every RSCM reference field in an effect
    tree. Kinds match the resolution table above. Refs may be str or int
    (ints pass through resolution)."""
    if isinstance(effect, Sequence) or isinstance(effect, Parallel):
        for e in effect.effects:
            yield from _iter_effect_refs(e)
    elif isinstance(effect, Anim):
        yield ("seq", effect.seq)
    elif isinstance(effect, Sound):
        yield ("synth", effect.synth)
    elif isinstance(effect, (Spotanim, MapSpotanim)):
        yield ("spotanim", effect.spot)
    elif isinstance(effect, Projectile):
        yield ("spotanim", effect.spotanim)
        if effect.travel is not None and not isinstance(effect.travel, tuple):
            yield ("projanim", effect.travel)
        if effect.launch is not None:
            yield ("spotanim", effect.launch)
        if effect.impact is not None:
            yield ("spotanim", effect.impact)
        if effect.hit_sound is not None:
            yield ("synth", effect.hit_sound)
        if effect.hit is not None:
            yield from _iter_effect_refs(effect.hit)
    elif isinstance(effect, Debris):
        yield ("spotanim", effect.telegraph)
        if effect.impact is not None:
            yield ("spotanim", effect.impact)
    elif isinstance(effect, Summon):
        yield ("npc", effect.npc)
    elif isinstance(effect, Transmog):
        yield ("npc", effect.to)
    elif isinstance(effect, StatDrain):
        for entry in effect.entries:
            yield ("stat", entry.stat)
    elif isinstance(effect, Repeat):
        yield from _iter_effect_refs(effect.effect)
    elif isinstance(effect, Whenever):
        yield from _iter_effect_refs(effect.then)
        yield from _iter_effect_refs(effect.otherwise)
    elif isinstance(effect, OnEach):
        yield from _iter_effect_refs(effect.effect)
    elif isinstance(effect, Choose):
        for e in effect.branches.values():
            yield from _iter_effect_refs(e)
    # Hit / Delay / Say / Broadcast / Poison / Freeze / Run /
    # TransitionTo / External / TileAoE / NoOp carry no asset refs.


def _iter_spec_refs(spec):
    for effect in spec.abilities.values():
        yield from _iter_effect_refs(effect)
    for trigger in spec.triggers:
        yield from _iter_effect_refs(trigger.effect)
    for phase in spec.phases.values():
        if phase.transmog is not None:
            yield ("npc", phase.transmog)
        if phase.idle_anim is not None:
            yield ("seq", phase.idle_anim)


def _resolve_ref(server, kind, ref):
    """One RSCM reference -> id (or PROJ_* tuple for projanim). Raises
    ValueError naming the reference on failure."""
    if isinstance(ref, int):
        if kind == "projanim":
            try:
                return resolve_projanim(ref)
            except KeyError as e:
                raise ValueError(str(e))
        return ref
    if kind == "projanim":
        try:
            return resolve_projanim(ref)
        except KeyError as e:
            raise ValueError(str(e))
    prefix, _, name = ref.partition(".")
    if prefix != kind or not name:
        raise ValueError(
            f"reference {ref!r} is not of the expected kind "
            f"'{kind}.*' (RSCM prefix mismatch)")
    if name.isdigit():
        return int(name)                    # numeric passthrough
    if server is None:
        raise ValueError(
            f"cannot resolve {ref!r}: no server (sym files unavailable "
            f"in this context)")
    from api.parsers.sym_resolve import _sym
    by_name, _by_id = _sym(server, _SYM_FILES[kind])
    if name not in by_name:
        raise ValueError(
            f"{ref!r} not found in osrs-dumps {_SYM_FILES[kind]}")
    return by_name[name]


def _prescan_stubs(spec, source):
    """Startup WARN for effect variants outside the sitting-4 core set -
    the file is named so the content author sees it before the swing."""
    stubbed = set()

    def scan(effect):
        if isinstance(effect, (Sequence, Parallel)):
            for e in effect.effects:
                scan(e)
            return
        if spec.instance_driven and isinstance(effect, (Run, Wait)):
            return
        if not isinstance(effect, _CORE_EFFECTS):
            from api.bosses.spec.effect import Delay, _NoOp
            if not isinstance(effect, (Delay, _NoOp)):
                stubbed.add(type(effect).__name__)
        if isinstance(effect, Projectile) and effect.hit is not None:
            scan(effect.hit)

    for effect in spec.abilities.values():
        scan(effect)
    for trigger in spec.triggers:
        scan(trigger.effect)
    if stubbed:
        logger.warning(
            f"bosses: {source} uses stubbed effect(s) "
            f"{sorted(stubbed)} - interpreted as no-ops until their "
            f"sitting lands")


def _contains_projectile(effect):
    """True when the effect tree fires a Projectile."""
    if isinstance(effect, Projectile):
        return True
    if isinstance(effect, (Sequence, Parallel)):
        return any(_contains_projectile(e) for e in effect.effects)
    if isinstance(effect, Repeat):
        return _contains_projectile(effect.effect)
    if isinstance(effect, Whenever):
        return (_contains_projectile(effect.then)
                or _contains_projectile(effect.otherwise))
    if isinstance(effect, OnEach):
        return _contains_projectile(effect.effect)
    if isinstance(effect, Choose):
        return any(_contains_projectile(e)
                   for e in effect.branches.values())
    return False


def _spec_fights_at_range(spec):
    """The standoff rule (one rule for every registered spec, generated
    or hand-written): the NPC fights at range when any phase-selectable
    ability fires a Projectile and its selection is not gated on
    WithinMeleeRange. Chromatic dragons (every entry melee-gated)
    derive melee; metal dragons, wyverns and casters derive
    standoff."""
    from api.bosses.spec.condition import WithinMeleeRange
    from api.bosses.spec.selector import (
        Conditional, Rotation, WeightedRandom)
    for phase in spec.phases.values():
        candidates = []
        selector = phase.selector
        if isinstance(selector, WeightedRandom):
            candidates += [ref.ability for ref in selector.entries
                           if ref.requires is not WithinMeleeRange]
        elif isinstance(selector, Rotation):
            candidates += list(selector.sequence)
        elif isinstance(selector, Conditional):
            candidates += [name for _, name in selector.branches]
            candidates.append(selector.fallback)
        candidates += [f.ability for f in phase.force_abilities]
        for name in candidates:
            effect = spec.abilities.get(name)
            if effect is not None and _contains_projectile(effect):
                return True
    return False


def _apply_standoff_overlay(spec, npc_ids, npc_combat, source):
    """Positioning is data-driven through the existing injection
    pattern: the legacy chase/standoff machinery reads
    defs.attack_style / defs.attack_range (casters already stand off
    through that untouched code). Specs that fight at range overlay
    the injected defs the same way - melee-classified ids become
    ranged with the spell standoff distance. combat_nvp is untouched;
    attack_style has no other effect for registered NPCs (the legacy
    swing body never runs for them)."""
    attack_range = spec.stats.attack_range
    if npc_combat is None or (attack_range is None and not _spec_fights_at_range(spec)):
        return
    from api.npc.combat_npc_defs import NPC_SPELL_ATTACK_RANGE
    overlaid = []
    for npc_id in npc_ids:
        defs = npc_combat.get(npc_id)
        if attack_range is not None or defs.attack_style == "melee":
            defs.attack_style = "ranged"
            defs.attack_range = attack_range or NPC_SPELL_ATTACK_RANGE
            overlaid.append(npc_id)
    if overlaid:
        logger.debug(f"bosses: {source} fights at range - standoff "
                     f"overlay (attack_style=ranged, range="
                     f"{attack_range or NPC_SPELL_ATTACK_RANGE}) on ids {overlaid}")


# ---------------------------------------------------------------------------
# registration - Kotlin BossCombat.register
# ---------------------------------------------------------------------------

def register(server, spec, source, npc_ids=None, npc_combat=None):
    """Register a BossSpec. npc_ids overrides spec.npc_types resolution
    (the template-built path passes ids directly; hand-written specs
    resolve their "npc.*" names). npc_combat enables the standoff
    overlay (positioning derives from the spec - see
    _apply_standoff_overlay). Returns the list of registered ids.
    Raises ValueError on any resolution/duplication problem - the loader
    collects it into the startup-error list."""
    if not isinstance(spec, BossSpec):
        raise ValueError(
            f"{source}: spec must be a BossSpec, got "
            f"{type(spec).__name__}")

    if npc_ids is None:
        npc_ids = [_resolve_ref(server, "npc", name)
                   for name in spec.npc_types]
    if not npc_ids:
        raise ValueError(f"{source}: spec resolves to no npc ids")

    resolved = {}
    problems = []
    for kind, ref in _iter_spec_refs(spec):
        if isinstance(ref, int) and kind != "projanim":
            continue                        # ints pass through _rid
        key = ref
        if key in resolved:
            continue
        try:
            resolved[key] = _resolve_ref(server, kind, ref)
        except ValueError as e:
            problems.append(str(e))
    if problems:
        raise ValueError(
            f"{source}: {len(problems)} unresolvable reference(s): "
            + "; ".join(problems))

    _prescan_stubs(spec, source)
    _apply_standoff_overlay(spec, npc_ids, npc_combat, source)

    for npc_id in npc_ids:
        current_world().encounters.register(npc_id, spec, resolved, source)
    logger.debug(f"bosses: registered spec from {source} for npc ids "
                 f"{sorted(npc_ids)} ({len(resolved)} names resolved)")
    return list(npc_ids)


# ---------------------------------------------------------------------------
# swing entry - Kotlin BossCombat.runCombatTick
# ---------------------------------------------------------------------------

def npc_swing_spec(equipment, session, st, npc, defs, tick, entry):
    """The spec-routed swing. Called from _npc_swing's registry-first
    check with the legacy argument tuple; the reach/chase/engage
    machinery upstream is untouched (one data source, two behavior
    paths - v3.1 invariant 1)."""
    spec = entry.spec
    if spec.instance_driven:
        # The instance timeline owns all cadence, even when the NPC is engaged.
        return
    encounter = current_world().encounters.of(npc, entry)
    if encounter.current_phase is None:
        return

    _check_auto_transitions(equipment, session, st, npc, defs, tick,
                            entry, encounter)
    _check_triggers(equipment, session, st, npc, defs, tick, entry,
                    encounter)

    # Rate reset - the legacy swing's `npc.action_delay = tick +
    # defs.attackrate`, with the spec's attack_rate as the source.
    npc.action_delay = tick + spec.stats.attack_rate
    encounter.last_ability_tick = tick

    phase = encounter.current_phase
    if phase is None:
        return
    ability_name = encounter.select_ability(phase.selector, tick, session)
    if ability_name is None:
        return
    effect = npc.attack_effect or spec.abilities.get(ability_name)
    if effect is None:
        return
    encounter.last_ability_name = ability_name
    EffectInterpreter(equipment, session, st, npc, defs, entry,
                      encounter, tick).run(effect)


def _check_triggers(equipment, session, st, npc, defs, tick, entry,
                    encounter):
    """Kotlin checkTriggers - one-shot per trigger index."""
    spec = entry.spec
    if not spec.triggers:
        return
    for index, trigger in enumerate(spec.triggers):
        if index in encounter.fired_triggers:
            continue
        if encounter.evaluate(trigger.condition, session):
            encounter.fired_triggers.add(index)
            EffectInterpreter(equipment, session, st, npc, defs, entry,
                              encounter, tick).run(trigger.effect)


def _check_auto_transitions(equipment, session, st, npc, defs, tick,
                            entry, encounter):
    """Kotlin checkAutoTransitions - entry_hp thresholds (fired once
    per phase) then exit_after/next_phase timers."""
    spec = entry.spec
    for name, phase in spec.phases.items():
        if name == encounter.current_phase_name:
            continue
        if phase.entry_hp is None:
            continue
        if name in encounter.fired_phase_entries:
            continue
        hp_fraction = npc.hp / max(1, npc.max_hp)
        if hp_fraction <= phase.entry_hp:
            encounter.fired_phase_entries.add(name)
            encounter.transition_to(name, tick)
            if phase.entry is not None:
                _run_entry(equipment, session, st, npc, defs, tick,
                           entry, encounter, phase.entry)
            return

    phase = spec.phases.get(encounter.current_phase_name)
    if phase is None or phase.exit_after is None \
            or phase.next_phase is None:
        return
    if tick - encounter.phase_entered_tick >= phase.exit_after:
        nxt = spec.phases.get(phase.next_phase)
        if nxt is None:
            return
        encounter.transition_to(phase.next_phase, tick)
        if nxt.entry is not None:
            _run_entry(equipment, session, st, npc, defs, tick, entry,
                       encounter, nxt.entry)


def _run_entry(equipment, session, st, npc, defs, tick, entry, encounter,
               ability_name):
    effect = entry.spec.abilities.get(ability_name)
    if effect is None:
        return
    EffectInterpreter(equipment, session, st, npc, defs, entry,
                      encounter, tick).run(effect)
