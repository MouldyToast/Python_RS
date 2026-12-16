"""
combat_formulas.py — accuracy, max-hit, and hit-chance formulas (melee,
ranged, magic, NvP), projectile timing, and combat level.

Extracted from combat.py Phase 2a — zero dependencies on other combat
modules; pure math. (Melee reach geometry moved to
engine/routefinder/reach_strategy.py — audit v4 move #22.)
"""

__all__ = [
    "NPC_STYLE_BONUS",
    "STYLE_ATT",
    "STYLE_DEF",
    "STYLE_MAGIC_SPELL",
    "STYLE_RANGED",
    "STYLE_STR",
    "combat_level",
    "hit_chance",
    "melee_attack_roll",
    "melee_max_hit",
    "npc_attack_roll",
    "npc_defence_roll",
    "npc_magic_defence_roll",
    "npc_max_hit",
    "player_defence_roll",
    "player_magic_attack_roll",
    "player_magic_defence_roll",
    "player_ranged_attack_roll",
    "player_ranged_max_hit",
]


import math

# --- style bonus tables (used by formula functions) ---
# Melee style bonuses — every stance includes the +8 base.
STYLE_ATT = {"accurate": 11, "controlled": 9}       # else 8
STYLE_STR = {"aggressive": 11, "controlled": 9}     # else 8
STYLE_DEF = {"defensive": 11, "controlled": 9}      # else 8
NPC_STYLE_BONUS = 9     # NPCs always +9, "equivalent to Controlled"

# Ranged style bonus (offensive, incl. base +8):
STYLE_RANGED = {"accurate": 11, "rapid": 8, "longrange": 8}

# Magic spell style bonus (non-Accurate casts get +9):
STYLE_MAGIC_SPELL = 9

# Stat ids (canonical home api/stats/stats.py — S2/G4 dedup;
# stats.py has no module-level internal imports, so this is cycle-safe).
# Internal dependency (combat_level reads the stat array) — not a
# re-export; external consumers import these from api.stats.stats:
from api.stats.stats import (
    STAT_ATTACK, STAT_DEFENCE, STAT_HITPOINTS, STAT_MAGIC, STAT_PRAYER,
    STAT_RANGED, STAT_STRENGTH,
)


# ===========================================================================
# Melee formulas — exact rsmod ports (prayer/void multipliers = 1.0)
# ===========================================================================

def melee_max_hit(visible_strength, style, strength_bonus,
                  prayer_pct=100):
    """rsmod PlayerMeleeMaxHit.calculateBaseDamage +
    calculateEffectiveStrength (void/weapon multipliers 1.0;
    prayer_pct = integer prayer percent, e.g. Piety 123 —
    scaleByPercent on the visible level BEFORE the style bonus)."""
    effective = (visible_strength * prayer_pct // 100
                 + STYLE_STR.get(style, 8))
    return (effective * (strength_bonus + 64) + 320) // 640


def melee_attack_roll(visible_attack, style, attack_bonus,
                      prayer_pct=100):
    """rsmod PlayerMeleeAccuracy.calculateBaseAttackRoll +
    calculateEffectiveAttack (prayer_pct = integer percent,
    e.g. Piety 120)."""
    effective = (visible_attack * prayer_pct // 100
                 + STYLE_ATT.get(style, 8))
    return effective * (attack_bonus + 64)


# ===========================================================================
# NPC formulas (melee/ranged/magic — InternalNpcAccuracy/MaxHits shape)
# ===========================================================================

def npc_defence_roll(npc_defence_level, defence_bonus):
    """rsmod NpcMeleeAccuracy: effectiveLevel = level + 9 (flat)."""
    return (npc_defence_level + NPC_STYLE_BONUS) * (defence_bonus + 64)


def npc_attack_roll(npc_attack_level, attack_bonus):
    """rsmod NpcMeleeAccuracy (Session B — NPC attacking player)."""
    return (npc_attack_level + NPC_STYLE_BONUS) * (attack_bonus + 64)


def npc_max_hit(npc_strength_level, strength_bonus):
    """rsmod NpcMeleeMaxHit: effective = level + 9; base damage exactly
    like the player formula. NvPMeleeMaxHit then applies damage
    reductions (elysian/dinh's/justiciar) which pass through unchanged
    with none of that gear — so this base IS the NvP max hit here."""
    effective = npc_strength_level + NPC_STYLE_BONUS
    return (effective * (strength_bonus + 64) + 320) // 640


# ===========================================================================
# Player defence formulas (used by NvP swings)
# ===========================================================================

def player_defence_roll(visible_defence, style, defence_bonus,
                        prayer_pct=100):
    """rsmod NvPMeleeAccuracy.computeDefenceRoll: the DEFENDING player's
    style bonus comes from their OWN selected stance (defensive 11,
    controlled 9, else 8 — AccuracyOperations.defensiveStyleBonus), the
    equipment bonus is the worn defence param matching the NPC's
    attack_type. Prayer/armour multipliers 1.0 (none exist yet).
    Roll = PlayerMeleeAccuracy.calculateBaseDefenceRoll."""
    effective = (visible_defence * prayer_pct // 100
                 + STYLE_DEF.get(style, 8))
    return effective * (defence_bonus + 64)


def player_magic_defence_roll(visible_magic, visible_defence, style,
                              defence_bonus, defence_prayer_pct=100,
                              magic_prayer_pct=100):
    """rsmod PlayerMagicAccuracy.calculateEffectiveDefence (lines
    96-111, prayer/armour multipliers 1.0 here): the defending player's
    magic defence blends 70% magic level + 30% defence level (integer
    floors), THEN adds the stance's defensive style bonus;
    roll = effective * (worn defence_magic + 64) — NvPMagicAccuracy.
    computeDefenceRoll -> PlayerMagicAccuracy.calculateBaseDefenceRoll.
    Ranged defence has no blend — it reuses player_defence_roll with
    the worn defence_ranged bonus (NvPRangedAccuracy.computeDefenceRoll
    -> PlayerRangedAccuracy, same shape as melee)."""
    # rsmod PlayerMagicAccuracy.calculateEffectiveDefence order:
    # defence prayer scales the defence level, the OFFENSIVE magic
    # prayer scales the magic level (magicDefencePrayerBonus() =
    # offensivePrayerBonus()), THEN the 70/30 blend, then style.
    effective_def = visible_defence * defence_prayer_pct // 100
    effective_mag = visible_magic * magic_prayer_pct // 100
    effective = (effective_mag * 7 // 10) + (effective_def * 3 // 10)
    effective += STYLE_DEF.get(style, 8)
    return effective * (defence_bonus + 64)


# ===========================================================================
# Ranged formulas
# ===========================================================================

def player_ranged_attack_roll(visible_ranged, ranged_style, attack_bonus,
                              prayer_pct=100):
    """rsmod PlayerRangedAccuracy.calculateBaseAttackRoll +
    calculateEffectiveRanged (prayer/void 1.0): effective = visible +
    style bonus (Accurate 11 / Rapid 8 / Longrange 8), roll =
    effective * (worn attack_ranged + 64)."""
    effective = (visible_ranged * prayer_pct // 100
                 + STYLE_RANGED.get(ranged_style, 8))
    return effective * (attack_bonus + 64)


def player_ranged_max_hit(visible_ranged, ranged_style, strength_bonus,
                          prayer_pct=100):
    """rsmod PlayerRangedMaxHit.calculateBaseDamage +
    calculateEffectiveRanged (prayer/void 1.0, no Sharp Eye): the same
    effective level as the attack roll, damage = (effective *
    (ranged_strength + 64) + 320) // 640. The worn ranged_strength sum
    includes the AMMO's param_12 (e.g. bronze arrow +7)."""
    effective = (visible_ranged * prayer_pct // 100
                 + STYLE_RANGED.get(ranged_style, 8))
    return (effective * (strength_bonus + 64) + 320) // 640


# ===========================================================================
# Magic formulas
# ===========================================================================

def player_magic_attack_roll(visible_magic, attack_bonus):
    """rsmod PvNMagicAccuracy.computeSpellAttackRoll ->
    PlayerMagicAccuracy.calculateBaseAttackRoll with
    MagicAccuracyOperations.calculateEffectiveMagic (prayer/void 1.0):
    a plain spell cast's offensive style bonus is 9
    (offensiveStyleBonus: Accurate -> 11, else -> 9); roll =
    (visible + 9) * (worn attack_magic + 64)."""
    return (visible_magic + STYLE_MAGIC_SPELL) * (attack_bonus + 64)


def npc_magic_defence_roll(defs, npc=None):
    """rsmod PvNMagicAccuracy.computeDefenceRoll (lines 180-195): NPCs
    defend spells with their MAGIC level (the
    magic_defence_uses_defence_level custom param has no cache data —
    every NPC uses magic here, documented), the usual (level + 9)
    effective, times (defence_magic param_8 + 64)."""
    from api.npc.combat_npc_defs import magic_defence_bonus
    return npc_defence_roll(defs.magic, magic_defence_bonus(defs, npc))


# ===========================================================================
# Hit chance
# ===========================================================================

def hit_chance(attack_roll, defence_roll):
    """rsmod AccuracyOperations.calculateHitChance — the wiki stdRoll.
    Returns a probability 0.0..1.0."""
    atk = float(attack_roll)
    dfc = float(defence_roll)
    if atk < 0:
        atk = min(0.0, atk + 2)
    if dfc < 0:
        dfc = min(0.0, dfc + 2)
    if atk > dfc:
        return 1 - ((dfc + 2) / (2 * (atk + 1)))
    return atk / (2 * (dfc + 1))


# ===========================================================================
# Combat level
# ===========================================================================

def combat_level(stats):
    """Combat level depends on base stats, independent of boosts and drains."""
    att = stats.get_base_level(STAT_ATTACK)
    dfc = stats.get_base_level(STAT_DEFENCE)
    stg = stats.get_base_level(STAT_STRENGTH)
    hp = stats.get_base_level(STAT_HITPOINTS)
    pray = stats.get_base_level(STAT_PRAYER)
    rng = stats.get_base_level(STAT_RANGED)
    mag = stats.get_base_level(STAT_MAGIC)
    base = 0.25 * (dfc + hp + pray // 2)
    melee = 0.325 * (att + stg)
    ranged = 0.325 * (rng // 2 + rng)
    magic = 0.325 * (mag // 2 + mag)
    return int(base + max(melee, ranged, magic))