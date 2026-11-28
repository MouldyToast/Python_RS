"""
api/combat/combat_formulas/prayer_bonuses.py — session-side prayer
multiplier readers for the combat formulas (integer percents).

rsmod layering: *Operations (session-aware, read prayer varbits) pass
prayerBonus into the pure *Accuracy/*MaxHit functions. This module is
the Operations half for melee/ranged/defence; the pure half is the
`prayer_pct` parameter on combat_formulas functions (scaleByPercent:
effective = visible * pct // 100, applied BEFORE the style bonus).

Magic offence is NOT here — pvn_magic_accuracy.py /
pvn_magic_max_hit.py were ported with their own prayer varbit reads
("read 0 until a prayer system lands") and activate untouched.
magic_attack_prayer_pct below exists for the DEFENSIVE magic blend
(rsmod MagicAccuracyOperations.magicDefencePrayerBonus() =
offensivePrayerBonus()).

Values verified against rsmod (first active wins, rsmod check order):
  MeleeAccuracyOperations.offensivePrayerBonus
  MeleeMaxHitOperations.prayerBonus
  RangedAccuracyOperations.offensivePrayerBonus
  RangedMaxHitOperations.prayerBonus
  MagicAccuracyOperations.offensivePrayerBonus
  AccuracyOperations.defensivePrayerBonus

Deadeye / Mystic Vigour conditionals (Eagle Eye 118 instead of 115,
Mystic Might 118, Hawk Eye/Mystic Might +5% defence) are deliberately
omitted — their unlock varbits stay 0 on this server (prayer_plugin
leaves them locked so the client renders the standard enum_4956 book).

Prayer varbit ids: osrs-dumps rev-239 dump.varbit (see
content/interfaces/prayer_tab/prayer_defs.py for the full table).
"""

__all__ = [
    "VARBIT_PROTECT_MAGIC", "VARBIT_PROTECT_MELEE",
    "VARBIT_PROTECT_MISSILES",
    "defence_prayer_pct", "magic_attack_prayer_pct",
    "melee_attack_prayer_pct", "melee_strength_prayer_pct",
    "ranged_attack_prayer_pct", "ranged_strength_prayer_pct",
]


# Protection prayers (StandardPlayerHitModifier — 100% vs NPCs):
VARBIT_PROTECT_MAGIC = 4116      # prayer_protectfrommagic
VARBIT_PROTECT_MISSILES = 4117   # prayer_protectfrommissiles
VARBIT_PROTECT_MELEE = 4118      # prayer_protectfrommelee


def _first_active(session, ladder):
    """First varbit in `ladder` that reads 1 wins (rsmod when-chain
    order). Collisions make same-group co-activation impossible, so
    order only matters defensively."""
    get = session.varps.get_varbit
    for varbit, pct in ladder:
        if get(varbit) == 1:
            return pct
    return 100


# (varbit, integer percent) — rsmod check order preserved.

_MELEE_ATTACK = (
    (4106, 105),   # Clarity of Thought
    (4109, 110),   # Improved Reflexes
    (4115, 115),   # Incredible Reflexes
    (4128, 115),   # Chivalry
    (4129, 120),   # Piety
)

_MELEE_STRENGTH = (
    (4105, 105),   # Burst of Strength
    (4108, 110),   # Superhuman Strength
    (4114, 115),   # Ultimate Strength
    (4128, 118),   # Chivalry
    (4129, 123),   # Piety
)

_RANGED_ATTACK = (
    (4122, 105),   # Sharp Eye
    (4124, 110),   # Hawk Eye
    (4126, 115),   # Eagle Eye (118 only with Deadeye — omitted)
    (5464, 120),   # Rigour
)

_RANGED_STRENGTH = (
    (4122, 105),   # Sharp Eye
    (4124, 110),   # Hawk Eye
    (4126, 115),   # Eagle Eye (118 only with Deadeye — omitted)
    (5464, 123),   # Rigour
)

_MAGIC_ATTACK = (
    (4123, 105),   # Mystic Will
    (4125, 110),   # Mystic Lore
    (4127, 115),   # Mystic Might (118 only with Vigour — omitted)
    (5465, 125),   # Augury
)

_DEFENCE = (
    (4129, 125),   # Piety
    (5464, 125),   # Rigour
    (5465, 125),   # Augury
    (4128, 120),   # Chivalry
    (4113, 115),   # Steel Skin
    (4107, 110),   # Rock Skin
    (4104, 105),   # Thick Skin
)


def melee_attack_prayer_pct(session):
    return _first_active(session, _MELEE_ATTACK)


def melee_strength_prayer_pct(session):
    return _first_active(session, _MELEE_STRENGTH)


def ranged_attack_prayer_pct(session):
    return _first_active(session, _RANGED_ATTACK)


def ranged_strength_prayer_pct(session):
    return _first_active(session, _RANGED_STRENGTH)


def magic_attack_prayer_pct(session):
    """Offensive magic percent — used here ONLY as the magic component
    of the defensive 70/30 blend (rsmod magicDefencePrayerBonus).
    The offensive magic path reads its own varbits in
    pvn_magic_accuracy / pvn_magic_max_hit."""
    return _first_active(session, _MAGIC_ATTACK)


def defence_prayer_pct(session):
    return _first_active(session, _DEFENCE)
