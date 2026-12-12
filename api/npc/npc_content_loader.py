"""
npc_content_loader.py — loader-lite for generated NPC content files
(sitting 2 of npc_content_system_design_v3_1).

Scans content/npcs/*.py at startup and performs LAYER-1 PARAM/FIELD
INJECTION ONLY — duty (a) of the loader contract:

  attributes            → EntityDef.params overlay param ids
                          (undead=65434, demon=65432, revenant=65433,
                           amascutnpc=65392) so Phase 6's
                          CombatNpcAttributeCollector fires with zero
                          formula changes
  elemental_weakness    → (65404 type, 65405 percent), type names per
                          OpenRune Constants.kt (wind=0 water=1
                          earth=2 fire=3); absent stays absent —
                          param-or-None discipline
  stats                 → NpcCombatDefs.file_stats (native dump.npc
                          fields → per-NPC file → 1)
  combat card           → NpcCombatDefs.file_cards (sitting D
                          file-first: attack_style/attack_rate/
                          respawn/bonuses/anims/sounds consumed by
                          _build; aggressive/slayer/immunities/
                          poisonous/max_hit/xp_bonus/extra_anims ride
                          inert for later sittings)

Duty (b) — behavior/spec registration (sitting 4). After the injection
scan (so NpcCombatDefs already sees file stats), modules route:
  * `spec` is a BossSpec       → boss_combat.register directly
                                 (npc ids from spec.npc_types resolution)
  * `spec = None` (boss stub)  → legacy, startup INFO (counted, listed)
  * template == "spell_caster" → spec built through the dsl per npc_id
                                 (per-id cast anim, the legacy rule) and
                                 registered — this tier ALWAYS routes
                                 spec from now on
  * template dragon / wyvern   → spec built through dragon_dsl
                                 (sitting 5; `metal = True` selects the
                                 metal variant) — ALWAYS routes spec
  * any other template         → legacy this sitting (counted per tier);
                                 unknown template strings are a startup
                                 ERROR (closed vocabulary)
Registration failures (unknown spell, unresolvable RSCM name, duplicate
npc_type_id, boss() validation) join the same startup-error list —
malformed = startup ERROR naming the file, never a silent fallback.

Error contract (design doc Layer 1):
  * unknown attribute string        → startup ERROR naming the file
  * malformed elemental_weakness    → startup ERROR naming the file
  * unknown stats key / bad value   → startup ERROR naming the file
  * missing/empty npc_ids           → startup ERROR naming the file
  * module import failure           → startup ERROR naming the file
  * neither `spec` nor `template`   → startup WARNING naming the file
  * npc_id absent from dump.npc     → WARNING (cache drift, counted)
All errors are collected across the full scan, each logged at ERROR,
then a single RuntimeError fails startup — never a silent skip.

Wired in game_server after CombatSystem construction:
    from api.npc.npc_content_loader import load_npc_content
    load_npc_content(self.entity_defs, self.combat_system.npc_combat,
                     server=self)
"""

__all__ = ["load_npc_content", "ATTRIBUTE_PARAM_IDS",
           "WEAKNESS_TYPE_IDS"]

import importlib
import logging
import pkgutil

logger = logging.getLogger("rsprox.npc_content")

# ---------------------------------------------------------------------------
# spell_caster template — the dsl-built spec for generated caster files
# ---------------------------------------------------------------------------

def _spell_fx_by_name():
    """{spell name: ELEMENTAL_SPELLS entry}, names normalized to the
    generated-file form ("Wind Strike" -> "wind_strike")."""
    from api.combat.combat_scripts.spells_fx_data import ELEMENTAL_SPELLS
    return {s["name"].lower().replace(" ", "_"): s
            for s in ELEMENTAL_SPELLS.values()}


def _build_spell_caster_specs(modname, mod, npc_ids, npc_combat):
    """template="spell_caster" -> [(npc_id, BossSpec)], one spec per id
    (the cast anim is per-id: hand-verified toml anims win, otherwise
    human_caststrike — verbatim the legacy _npc_swing_projectile rule).
    The hit is Hit(NpcRoll(), "magic"): the interpreter routes it
    through the same combat_formulas rolls as the legacy swing. Raises
    ValueError naming the file on an unknown spell."""
    from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
    from api.bosses.runtime.effect_interpreter import NpcRoll
    from api.bosses.spec.effect import Anim, Hit, Projectile, Sound
    from api.combat.combat_scripts.spells_fx_data import (
        SEQ_HUMAN_CASTSTRIKE)
    spell = getattr(mod, "spell", None)
    fx = _spell_fx_by_name().get(spell) if isinstance(spell, str) else None
    if fx is None:
        raise ValueError(
            f"{modname}: spell_caster template needs a known `spell` "
            f"name, got {spell!r} (vocabulary: ELEMENTAL_SPELLS)")
    file_rate = getattr(mod, "attack_rate", None)
    out = []
    for npc_id in npc_ids:
        defs = npc_combat.get(npc_id)
        cast_anim = defs.attack_anim
        if defs.anim_source not in ("rsmod-toml", "npcs.toml"):
            cast_anim = SEQ_HUMAN_CASTSTRIKE
        rate = file_rate if isinstance(file_rate, int) else defs.attackrate
        spec = boss(
            f"npc.{npc_id}",
            stats=dict(attack_rate=rate),
            abilities={"cast": ability(
                anim=Anim(cast_anim),
                sound=Sound(fx["cast_synth"]),
                projectile=Projectile(
                    spotanim=fx["travel"],
                    travel="projanim.magic_spell",
                    launch=fx["launch"],
                    impact=fx["impact"],
                    hit=Hit(NpcRoll(), "magic"),
                    hit_sound=fx["hit_synth"]))},
            phases={"combat": phase(selector=weighted(("cast", 1)))},
        )
        out.append((npc_id, spec))
    return out


# Closed template vocabulary — the generator v3 GENERATORS keys as
# emitted into files ("dragon_metal" emits template="dragon" with a
# `metal = True` field). An unknown template string is a malformed file
# (startup ERROR), never a silent legacy tier.
KNOWN_TEMPLATES = frozenset(
    ("melee", "spell_caster", "ranged", "dragon", "wyvern", "boss"))


def _dragon_melee_max(modname, mod, npc_ids, npc_combat, template):
    """melee_max resolution for the dragon family (hotfix after the
    sitting-5 live gate): the generator only emits melee_max when the
    wiki carried it, so a missing field is a DATA GAP, not a malformed
    file — per the v3.1 coverage philosophy the file must still route
    spec. Absent, it derives per id from the same legacy formula the
    melee swing would use, npc_max_hit(defs.strength,
    defs.melee_strength) — the value legacy melee combat would cap at,
    so the inference is parity-exact and auditable (logged per file).

    Returns [(ids, melee_max)] groups: one group when the file carries
    the value, one group per id when derived (defs differ per id)."""
    melee_max = getattr(mod, "melee_max", None)
    if isinstance(melee_max, int):
        return [(list(npc_ids), melee_max)]
    if melee_max is not None:
        raise ValueError(
            f"{modname}: {template} template `melee_max` must be an "
            f"int when present, got {melee_max!r}")
    if npc_combat is None:
        raise ValueError(
            f"{modname}: {template} template has no `melee_max` and "
            f"npc_combat is unavailable to derive it")
    from api.combat.combat_formulas.combat_formulas import npc_max_hit
    derived = {}
    for npc_id in npc_ids:
        defs = npc_combat.get(npc_id)
        derived[npc_id] = npc_max_hit(defs.strength, defs.melee_strength)
    logger.info(
        f"npc_content: {modname} has no melee_max (wiki gap) — derived "
        f"from combat formulas per id: {derived}")
    return [([npc_id], mx) for npc_id, mx in derived.items()]


def _build_dragon_specs(modname, mod, npc_ids, npc_combat):
    """template="dragon" -> [(ids, BossSpec)] via dragon_dsl.dragon() —
    OpenRune DragonDsl verbatim (raw Roll damage, weighted melee/fire).
    File fields: melee_max (wiki; derived per id from the legacy melee
    formula when absent), and the dsl's optional knobs (metal, ranged,
    dragonfire_max, freeze_ticks, attack_rate) read straight through
    when present."""
    from api.bosses.dsl.dragon_dsl import dragon
    return [
        (ids, dragon(
            f"npc.{ids[0]}",
            melee_max,
            dragonfire_max=getattr(mod, "dragonfire_max", 50),
            ranged=bool(getattr(mod, "ranged", False)),
            metal=bool(getattr(mod, "metal", False)),
            freeze_ticks=getattr(mod, "freeze_ticks", 0),
            attack_rate=getattr(mod, "attack_rate", 4),
        ))
        for ids, melee_max in _dragon_melee_max(
            modname, mod, npc_ids, npc_combat, "dragon")
    ]


def _build_wyvern_specs(modname, mod, npc_ids, npc_combat):
    """template="wyvern" -> [(ids, BossSpec)] via dragon_dsl.wyvern();
    melee_max derives like the dragon builder's when absent."""
    from api.bosses.dsl.dragon_dsl import wyvern
    return [
        (ids, wyvern(
            f"npc.{ids[0]}",
            melee_max,
            ice_max=getattr(mod, "ice_max", 50),
            freeze_ticks=getattr(mod, "freeze_ticks", 11),
            attack_rate=getattr(mod, "attack_rate", 4),
        ))
        for ids, melee_max in _dragon_melee_max(
            modname, mod, npc_ids, npc_combat, "wyvern")
    ]


def _build_melee_specs(modname, mod, npc_ids, npc_combat):
    """template="melee" -> [(npc_id, BossSpec)], one spec per id (the
    attack anim is per-id: toml anims win, otherwise DB scoring — same
    source as the legacy _npc_swing). Hit is Hit(NpcRoll(), "melee"):
    the interpreter routes it through the same combat_formulas rolls as
    the legacy swing. Raises ValueError naming the file when
    npc_combat is unavailable."""
    from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
    from api.bosses.runtime.effect_interpreter import NpcRoll
    from api.bosses.spec.effect import Anim, Hit, Sound
    if npc_combat is None:
        raise ValueError(
            f"{modname}: melee template requires npc_combat for "
            f"per-id defs (offline harness)")
    file_rate = getattr(mod, "attack_rate", None)
    out = []
    for npc_id in npc_ids:
        defs = npc_combat.get(npc_id)
        rate = file_rate if isinstance(file_rate, int) else defs.attackrate
        spec = boss(
            f"npc.{npc_id}",
            stats=dict(attack_rate=rate),
            abilities={"melee": ability(
                anim=Anim(defs.attack_anim),
                sound=(Sound(defs.attack_sound)
                       if defs.attack_sound is not None else None),
                hit=Hit(NpcRoll(), "melee"))},
            phases={"combat": phase(selector=weighted(("melee", 1)))},
        )
        out.append((npc_id, spec))
    return out


def _build_ranged_specs(modname, mod, npc_ids, npc_combat):
    """template="ranged" -> [(npc_id, BossSpec)], one spec per id.
    Projectile uses the same bronze-arrow travel + PROJ_ARROW flight
    as the legacy _npc_swing_projectile ranged branch. The `ammo`
    field is a seed ("bronze_arrow") — when real per-NPC ammo data
    arrives, this builder reads it and resolves the right spotanim.
    Raises ValueError naming the file when npc_combat is unavailable."""
    from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
    from api.bosses.runtime.effect_interpreter import NpcRoll
    from api.bosses.spec.effect import Anim, Hit, Projectile, Sound
    from engine.game.proj_types import SPOT_BRONZE_ARROW_TRAVEL
    if npc_combat is None:
        raise ValueError(
            f"{modname}: ranged template requires npc_combat for "
            f"per-id defs (offline harness)")
    file_rate = getattr(mod, "attack_rate", None)
    out = []
    for npc_id in npc_ids:
        defs = npc_combat.get(npc_id)
        rate = file_rate if isinstance(file_rate, int) else defs.attackrate
        spec = boss(
            f"npc.{npc_id}",
            stats=dict(attack_rate=rate),
            abilities={"shoot": ability(
                anim=Anim(defs.attack_anim),
                sound=(Sound(defs.attack_sound)
                       if defs.attack_sound is not None else None),
                projectile=Projectile(
                    spotanim=SPOT_BRONZE_ARROW_TRAVEL,
                    travel="projanim.arrow",
                    hit=Hit(NpcRoll(), "ranged")))},
            phases={"combat": phase(selector=weighted(("shoot", 1)))},
        )
        out.append((npc_id, spec))
    return out


# Closed attribute vocabulary → OpenRune overlay param ids (mirrors
# combat_npc_attributes.PARAM_* — kept literal here so the loader has
# no import-order coupling; the collector module asserts the same ids).
ATTRIBUTE_PARAM_IDS = {
    "undead": 65434,
    "demon": 65432,
    "revenant": 65433,
    "amascutnpc": 65392,
}

PARAM_ELEMENTAL_WEAKNESS_TYPE = 65404
PARAM_ELEMENTAL_WEAKNESS_PERCENT = 65405

# OpenRune Constants.kt weakness ids
WEAKNESS_TYPE_IDS = {"wind": 0, "water": 1, "earth": 2, "fire": 3}

# Closed stats vocabulary (per-NPC file keys → NpcCombatDef fields;
# validated here, consumed by NpcCombatDefs._build via file_stats)
STATS_KEYS = frozenset(
    ("attack", "strength", "defence", "hitpoints", "magic", "ranged"))

# Combat-card keys collected onto NpcCombatDefs.file_cards (sitting D
# file-first). Raw getattr, no validation vocabulary — _build
# type-checks on read (mirroring the old JSON-db discipline).
# `aggressive` is consumed from file_cards by process_aggression
# (api/combat/combat.py) — the ambient aggro scan. Fields the
# generator emits that _build doesn't consume yet (slayer,
# immunities, poisonous, max_hit, xp_bonus, death_anim_ticks,
# extra_anims) ride along inert for later sittings.
CARD_KEYS = (
    "attack_style", "attack_rate", "respawn", "aggressive", "max_hit",
    "bonuses", "slayer", "immunities", "poisonous", "xp_bonus",
    "attack_anim", "block_anim", "death_anim", "death_anim_ticks",
    "attack_sounds", "block_sounds", "death_sounds", "extra_anims",
)


def _validate(modname, mod, errors):
    """Validate one content/npcs module. Returns (npc_ids, attributes,
    weakness, stats, kind) or None when the module is not a per-NPC
    content file (neither spec nor template — warned)."""
    has_spec = hasattr(mod, "spec")
    has_template = hasattr(mod, "template")
    if not has_spec and not has_template:
        # Boss packages also contain mechanics and instance plugins.
        if not modname.startswith("content.bosses.") or modname.endswith(".spec"):
            logger.warning(f"npc_content: {modname} has neither `spec` nor "
                           f"`template` — not a per-NPC content module")
        return None

    npc_ids = getattr(mod, "npc_ids", None)
    if (not isinstance(npc_ids, list) or not npc_ids
            or not all(isinstance(i, int) for i in npc_ids)):
        errors.append(f"{modname}: npc_ids missing/empty/non-int")
        return None

    attributes = getattr(mod, "attributes", [])
    if not isinstance(attributes, list):
        errors.append(f"{modname}: attributes must be a list, got "
                      f"{type(attributes).__name__}")
        attributes = []
    for a in attributes:
        if a not in ATTRIBUTE_PARAM_IDS:
            errors.append(
                f"{modname}: unknown attribute {a!r} — vocabulary is "
                f"closed ({sorted(ATTRIBUTE_PARAM_IDS)}); cache-sourced "
                f"attributes (draconic/golem/kalphite) must not appear "
                f"in files")

    weakness = getattr(mod, "elemental_weakness", None)
    if weakness is not None:
        ok = (isinstance(weakness, (tuple, list)) and len(weakness) == 2
              and weakness[0] in WEAKNESS_TYPE_IDS
              and isinstance(weakness[1], int))
        if not ok:
            errors.append(
                f"{modname}: elemental_weakness must be None or "
                f"(<wind|water|earth|fire>, percent:int), got "
                f"{weakness!r}")
            weakness = None

    stats = getattr(mod, "stats", {})
    if not isinstance(stats, dict):
        errors.append(f"{modname}: stats must be a dict, got "
                      f"{type(stats).__name__}")
        stats = {}
    else:
        for k, v in stats.items():
            if k not in STATS_KEYS:
                errors.append(f"{modname}: unknown stats key {k!r} — "
                              f"vocabulary is closed ({sorted(STATS_KEYS)})")
            elif not isinstance(v, int):
                errors.append(f"{modname}: stats[{k!r}] must be int, "
                              f"got {v!r}")

    kind = "spec" if (has_spec and getattr(mod, "spec") is not None) \
        else ("boss_stub" if has_spec else "template")
    return npc_ids, attributes, weakness, stats, kind


def load_npc_content(entity_defs, npc_combat=None,
                     package=("content.npcs", "content.bosses"),
                     server=None):
    """Scan the content packages: inject Layer-1 data (duty a),
    register behavior specs (duty b), then resolve + register drop
    tables (duty c, drops_master_plan_v1 §5 — obj.* names to ids via
    obj.sym, shared refs against content/drops/shared_tables, counts
    parsed; unresolvable names are startup ERRORs like spec RSCM).
    `package` accepts one dotted
    package or a tuple — the default scans the generated per-NPC files
    AND the hand-written boss specs (sitting 6); an absent package
    contributes zero files.

    entity_defs — api.parsers.entity_defs.EntityDefs (params injected
                  onto .npcs[id].params)
    npc_combat  — api.npc.combat_npc_defs.NpcCombatDefs or None
                  (stats injected onto .file_stats; cache cleared;
                  required for template spec building — without it
                  registration is skipped with a WARNING)
    server      — the GameServer, for RSCM sym resolution at
                  registration (hand-written specs; template specs
                  carry table ids and register server-less)
    """
    packages = [package] if isinstance(package, str) else list(package)
    pkgs = []
    for name in packages:
        try:
            pkgs.append(importlib.import_module(name))
        except ImportError:
            logger.info(f"npc_content: package {name!r} not found — "
                        f"contributes no files")
    if not pkgs:
        return {"files": 0}

    errors = []
    files = injected_npcs = param_writes = stats_writes = 0
    card_writes = 0
    unknown_ids = []
    boss_stubs = []
    spec_jobs = []          # [(modname, spec)] — hand-written spec form
    template_jobs = []      # [(modname, mod, npc_ids)] — spell_caster
    dragon_jobs = []        # [(modname, mod, npc_ids, template)] —
                            # dragon / wyvern (sitting 5)
    melee_jobs = []         # [(modname, mod, npc_ids)] — melee (6b)
    ranged_jobs = []        # [(modname, mod, npc_ids)] — ranged (6b)
    drops_jobs = []         # [(modname, drops, npc_ids)] — duty (c)

    file_stats_ok = npc_combat is not None and hasattr(
        npc_combat, "file_stats")
    if npc_combat is not None and not file_stats_ok:
        logger.error(
            "npc_content: NpcCombatDefs has no file_stats attribute — "
            "the combat_npc_defs dual-source patch is not installed; "
            "stats injection SKIPPED (attributes/weakness still "
            "injected)")
    file_cards_ok = npc_combat is not None and hasattr(
        npc_combat, "file_cards")
    if npc_combat is not None and not file_cards_ok:
        logger.error(
            "npc_content: NpcCombatDefs has no file_cards attribute — "
            "the sitting-D file-first combat_npc_defs patch is not "
            "installed; combat-card injection SKIPPED")

    for _imp, modname, _ispkg in (
            entry for pkg in pkgs
            for entry in pkgutil.walk_packages(
                pkg.__path__, prefix=pkg.__name__ + ".")):
        if _ispkg:
            continue
        try:
            mod = importlib.import_module(modname)
        except Exception as e:
            errors.append(f"{modname}: import failed: {e}")
            continue

        parsed = _validate(modname, mod, errors)
        if parsed is None:
            continue
        files += 1
        npc_ids, attributes, weakness, stats, kind = parsed

        if kind == "boss_stub":
            boss_stubs.append((modname, list(npc_ids)))
        elif kind == "spec":
            spec_jobs.append((modname, getattr(mod, "spec")))
        elif kind == "template":
            template = getattr(mod, "template")
            if template not in KNOWN_TEMPLATES:
                errors.append(
                    f"{modname}: unknown template {template!r} — "
                    f"vocabulary is closed ({sorted(KNOWN_TEMPLATES)})")
            elif template == "boss":
                errors.append(
                    f"{modname}: template 'boss' without a `spec` "
                    f"attribute — boss stubs must carry spec = None")
            elif template == "spell_caster":
                template_jobs.append((modname, mod, list(npc_ids)))
            elif template in ("dragon", "wyvern"):
                dragon_jobs.append((modname, mod, list(npc_ids),
                                    template))
            elif template == "melee":
                melee_jobs.append((modname, mod, list(npc_ids)))
            elif template == "ranged":
                ranged_jobs.append((modname, mod, list(npc_ids)))

        drops = getattr(mod, "drops", None)
        if drops is not None:
            drops_jobs.append((modname, drops, list(npc_ids)))

        card = {k: getattr(mod, k) for k in CARD_KEYS
                if getattr(mod, k, None) is not None}

        for npc_id in npc_ids:
            defn = entity_defs.npcs.get(npc_id)
            if defn is None:
                unknown_ids.append((modname, npc_id))
                continue
            injected_npcs += 1
            for a in attributes:
                pid = ATTRIBUTE_PARAM_IDS.get(a)
                if pid is not None:
                    defn.params[f"param_{pid}"] = "1"
                    param_writes += 1
            if weakness is not None:
                type_id = WEAKNESS_TYPE_IDS[weakness[0]]
                defn.params[
                    f"param_{PARAM_ELEMENTAL_WEAKNESS_TYPE}"] = str(type_id)
                defn.params[
                    f"param_{PARAM_ELEMENTAL_WEAKNESS_PERCENT}"] = str(
                        int(weakness[1]))
                param_writes += 2
            if stats and file_stats_ok:
                clean = {k: v for k, v in stats.items()
                         if k in STATS_KEYS and isinstance(v, int)}
                if clean:
                    npc_combat.file_stats[npc_id] = clean
                    stats_writes += 1
            if card and file_cards_ok:
                npc_combat.file_cards[npc_id] = card
                card_writes += 1

    if npc_combat is not None and file_stats_ok:
        # Defs are lazy-cached — anything built before injection must
        # rebuild with file stats visible.
        npc_combat._cache.clear()

    # ── Duty (c): drop table registration (drops_master_plan_v1) ─────
    drops_registered = 0
    if drops_jobs:
        if server is None:
            logger.warning(
                f"npc_content: {len(drops_jobs)} file(s) carry drops "
                f"NOT registered — server unavailable (offline "
                f"harness); obj.sym resolution requires a live server")
        else:
            from api.npc.drop_roll import register_drops
            drops_registered = register_drops(server, drops_jobs,
                                              errors)

    # ── Duty (b): behavior spec registration (sitting 4) ─────────────
    # Runs after injection + cache clear so template-built specs read
    # defs with file stats visible. Failures join `errors` (startup
    # ERROR naming the file — deterministic routing).
    registered_ids = []
    caster_files = 0
    dragon_files = 0
    melee_files = 0
    ranged_files = 0
    if (spec_jobs or template_jobs or dragon_jobs
            or melee_jobs or ranged_jobs):
        from api.bosses.runtime.boss_combat import register as _register
        for modname, spec in spec_jobs:
            try:
                registered_ids += _register(server, spec, modname,
                                            npc_combat=npc_combat)
            except ValueError as e:
                errors.append(str(e) if str(e).startswith(modname)
                              else f"{modname}: {e}")
        for modname, mod, ids, template in dragon_jobs:
            # Dragon-family specs are per-file when the wiki melee_max
            # is present, per-id when it derives from defs (the values
            # differ per id) — built through dragon_dsl and registered
            # for every id either way.
            try:
                if template == "dragon":
                    built = _build_dragon_specs(modname, mod, ids,
                                                npc_combat)
                else:
                    built = _build_wyvern_specs(modname, mod, ids,
                                                npc_combat)
                for group_ids, spec in built:
                    registered_ids += _register(server, spec, modname,
                                                npc_ids=group_ids,
                                                npc_combat=npc_combat)
                dragon_files += 1
            except ValueError as e:
                errors.append(str(e) if str(e).startswith(modname)
                              else f"{modname}: {e}")
        if template_jobs and npc_combat is None:
            logger.warning(
                f"npc_content: {len(template_jobs)} spell_caster "
                f"file(s) NOT registered — npc_combat unavailable "
                f"(offline harness); routing requires a live server")
        elif template_jobs:
            for modname, mod, ids in template_jobs:
                try:
                    built = _build_spell_caster_specs(
                        modname, mod, ids, npc_combat)
                    for npc_id, spec in built:
                        registered_ids += _register(
                            server, spec, modname, npc_ids=[npc_id],
                            npc_combat=npc_combat)
                    caster_files += 1
                except ValueError as e:
                    errors.append(str(e) if str(e).startswith(modname)
                                  else f"{modname}: {e}")
        if melee_jobs and npc_combat is None:
            logger.warning(
                f"npc_content: {len(melee_jobs)} melee file(s) NOT "
                f"registered — npc_combat unavailable (offline "
                f"harness); routing requires a live server")
        elif melee_jobs:
            for modname, mod, ids in melee_jobs:
                try:
                    built = _build_melee_specs(modname, mod, ids,
                                               npc_combat)
                    for npc_id, spec in built:
                        registered_ids += _register(
                            server, spec, modname, npc_ids=[npc_id],
                            npc_combat=npc_combat)
                    melee_files += 1
                except ValueError as e:
                    errors.append(str(e) if str(e).startswith(modname)
                                  else f"{modname}: {e}")
        if ranged_jobs and npc_combat is None:
            logger.warning(
                f"npc_content: {len(ranged_jobs)} ranged file(s) NOT "
                f"registered — npc_combat unavailable (offline "
                f"harness); routing requires a live server")
        elif ranged_jobs:
            for modname, mod, ids in ranged_jobs:
                try:
                    built = _build_ranged_specs(modname, mod, ids,
                                                npc_combat)
                    for npc_id, spec in built:
                        registered_ids += _register(
                            server, spec, modname, npc_ids=[npc_id],
                            npc_combat=npc_combat)
                    ranged_files += 1
                except ValueError as e:
                    errors.append(str(e) if str(e).startswith(modname)
                                  else f"{modname}: {e}")

    for modname, npc_id in unknown_ids[:10]:
        logger.warning(f"npc_content: {modname} references npc_id "
                       f"{npc_id} absent from dump.npc (cache drift?)")
    if len(unknown_ids) > 10:
        logger.warning(f"npc_content: ... and {len(unknown_ids) - 10} "
                       f"more unknown npc_ids")

    # Boss-stub supersession (deterministic): a stub whose npc_ids are
    # ALL registered by a hand-written spec (content/bosses) is
    # superseded — the ids route spec; the stub keeps only its Layer-1
    # duty. Stubs with any unregistered id route legacy as before.
    reg_set = set(registered_ids)
    superseded = [m for m, ids in boss_stubs
                  if ids and all(i in reg_set for i in ids)]
    legacy_stubs = [m for m, ids in boss_stubs
                    if not (ids and all(i in reg_set for i in ids))]
    if legacy_stubs:
        logger.info(f"npc_content: {len(legacy_stubs)} boss stubs route "
                    f"legacy (spec=None): "
                    f"{', '.join(m.rsplit('.', 1)[-1] for m in legacy_stubs)}")
    if superseded:
        logger.info(f"npc_content: {len(superseded)} boss stubs "
                    f"superseded by hand-written specs (Layer-1 duty "
                    f"only): "
                    f"{', '.join(m.rsplit('.', 1)[-1] for m in superseded)}")
    if registered_ids:
        logger.info(f"npc_content: {len(registered_ids)} npc ids route "
                    f"through the spec system ({melee_files} melee, "
                    f"{caster_files} spell_caster, {ranged_files} "
                    f"ranged, {dragon_files} dragon/wyvern files, "
                    f"{len(spec_jobs)} hand-written specs)")

    if errors:
        for e in errors:
            logger.error(f"npc_content: {e}")
        raise RuntimeError(
            f"npc_content: {len(errors)} error(s) in {package} — "
            f"startup aborted (deterministic routing: never a silent "
            f"skip). First: {errors[0]}")

    logger.info(f"npc_content: {files} files scanned, {injected_npcs} "
                f"NPC defs injected ({param_writes} param writes, "
                f"{stats_writes} stat overlays, {card_writes} combat "
                f"cards, {len(unknown_ids)} unknown ids), "
                f"{len(registered_ids)} ids spec-registered, "
                f"{drops_registered} ids drop-registered")
    return {"files": files, "npcs": injected_npcs,
            "param_writes": param_writes, "stats_writes": stats_writes,
            "card_writes": card_writes,
            "boss_stubs": len(boss_stubs),
            "spec_ids": sorted(registered_ids),
            "drops_registered": drops_registered,
            "errors": 0}


# ── Live-gate verification command (Phase 7 collector tests) ─────────
# ::npcattrs <npc_id> prints exactly what the Phase 6 collector sees
# after injection — the in-game check for the three gate tests
# (undead → Undead; fire-weak → FireWeakness + percent; clean → none).
try:
    from api.cheat.commands import CommandError, command, _msg

    @command("npcattrs", usage="<npc_id>",
             help="Show Phase 6 collector attributes for an NPC type")
    def cmd_npcattrs(session, server, args):
        if not args or not args[0].lstrip("-").isdigit():
            raise CommandError("Need a numeric npc_id")
        npc_id = int(args[0])
        defn = server.entity_defs.npcs.get(npc_id)
        if defn is None:
            raise CommandError(f"npc {npc_id} not in dump.npc")
        from api.combat.combat_formulas.combat_attributes import (
            PARAM_ELEMENTAL_WEAKNESS_PERCENT as _PCT,
            CombatNpcAttributeCollector)
        attrs = CombatNpcAttributeCollector().collect(
            defn, curr_hp=1000, max_hp=1000, slayer_task=False)
        names = sorted(a.name for a in attrs) or ["(none)"]
        _msg(session, f"npc {npc_id} [{defn.name}]: {', '.join(names)}")
        pct = defn.param_int(_PCT, 0)
        if pct:
            _msg(session, f"  weakness percent: {pct}")
        cd = server.combat_system.npc_combat.get(npc_id)
        _msg(session, f"  levels: att={cd.attack} str={cd.strength} "
                      f"def={cd.defence} hp={cd.hitpoints} "
                      f"magic={cd.magic} ranged={cd.ranged}")
except ImportError:                      # offline tooling / unit harness
    pass
