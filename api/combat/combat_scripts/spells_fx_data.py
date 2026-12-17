__all__ = [
    "CAST_ANIM_BY_TIER",
    "ELEMENTAL_SPELLS",
    "GOD_SPELLS",
    "MSG_LOW_MAGIC",
    "MSG_NO_RUNES",
    "SEQ_HUMAN_CASTSTRIKE",
    "SEQ_HUMAN_CASTSTRIKE_STAFF",
    "SEQ_HUMAN_CASTWAVE",
    "SEQ_HUMAN_CASTWAVE_STAFF",
    "SEQ_HUMAN_CAST_SURGE",
    "SPELLBOOK_INTERFACE",
    "SPELL_ATTACK_RANGE",
    "SPELL_CAST_RATE",
    "STAFF_CATEGORIES",
    "tier_max_hit",
]


# Per-tier cast anim seq ids (OpenRune ElementalSpells.kt):
SEQ_HUMAN_CASTSTRIKE = 711          # seq.sym:711 human_caststrike
SEQ_HUMAN_CASTSTRIKE_STAFF = 1162   # seq.sym:1162 human_caststrike_staff
SEQ_HUMAN_CASTWAVE = 727            # seq.sym:727  human_castwave
SEQ_HUMAN_CASTWAVE_STAFF = 1167     # seq.sym:1167 human_castwave_staff
SEQ_HUMAN_CAST_SURGE = 7855         # seq.sym:7855 human_cast_surge (staff==unarmed)

# Per-tier cast anim pair (staff_anim, unarmed_anim) — OpenRune
# ElementalSpells.kt: strike/bolt/blast all share caststrike; wave uses
# castwave; surge uses the same anim for both stances.
CAST_ANIM_BY_TIER = {
    "strike": (SEQ_HUMAN_CASTSTRIKE_STAFF, SEQ_HUMAN_CASTSTRIKE),
    "bolt":   (SEQ_HUMAN_CASTSTRIKE_STAFF, SEQ_HUMAN_CASTSTRIKE),
    "blast":  (SEQ_HUMAN_CASTSTRIKE_STAFF, SEQ_HUMAN_CASTSTRIKE),
    "wave":   (SEQ_HUMAN_CASTWAVE_STAFF,   SEQ_HUMAN_CASTWAVE),
    "surge":  (SEQ_HUMAN_CAST_SURGE,       SEQ_HUMAN_CAST_SURGE),
}

# WeaponCategory values that cast with the staff variant:
STAFF_CATEGORIES = {"Staff", "BladedStaff", "Polestaff", "PoweredStaff"}

SPELL_ATTACK_RANGE = 10         # spell objs param_2268 = 10 on all standard
                                # combat spells (== MAGIC_ATTACK_RANGE).
SPELL_CAST_RATE = 5             # rsmod Constants.kt:61
                                # combat_spell_attackrate — every spell
                                # swings on a 5-tick clock

MSG_LOW_MAGIC = "Your Magic level is not high enough for this spell."
MSG_NO_RUNES = "You do not have enough %s to cast this spell."

SPELLBOOK_INTERFACE = 218

GOD_SPELLS = {
    3311: {"impact": 76, "capes": (2412, 21791, 23607, 24248, 29617)},  # Saradomin Strike
    3309: {"impact": 77, "capes": (2413, 21793, 23603, 24249, 29615)},  # Claws of Guthix
    3310: {"impact": 78, "capes": (2414, 21795, 23605, 24250, 29613)},  # Flames of Zamorak
}

# All 20 standard elemental combat spells, keyed by magic_spellbook
# component child (component.sym 218:N).  Each entry carries:
#   obj      — spell obj ID (obj.sym)
#   name     — display name (cache param_601)
#   level    — required magic level (cache param_604)
#   tier     — "strike"/"bolt"/"blast"/"wave"/"surge" for max-hit + anim
#   runes    — tuple of (obj_sym_name, count) from cache params 365-370
#   launch/travel/impact — spotanim IDs (rsmod spotanim.sym)
#   cast_synth/hit_synth — synth IDs (rsmod synth.sym)
#   castxp_centi — cast XP × 100 (OpenRune items.toml param 65391 × 10)
#
# Post-rebalance max hits are level-scaled PER TIER, not per spell
# (OpenRune ElementalSpells.kt getMaxHit). The pre-rebalance per-spell
# cache param_1935 is deliberately unused.
ELEMENTAL_SPELLS = {
    # ---- Strikes (mind + element, anim caststrike) ----
    11: {"obj": 3273, "name": "Wind Strike",  "level":  1, "tier": "strike",
         "runes": (("mindrune", 1), ("airrune", 1)),
         "launch":  90, "travel":  91, "impact":  92,
         "cast_synth": 220, "hit_synth": 221, "castxp_centi":  550},
    14: {"obj": 3275, "name": "Water Strike", "level":  5, "tier": "strike",
         "runes": (("mindrune", 1), ("waterrune", 1), ("airrune", 1)),
         "launch":  93, "travel":  94, "impact":  95,
         "cast_synth": 211, "hit_synth": 212, "castxp_centi":  750},
    17: {"obj": 3277, "name": "Earth Strike", "level":  9, "tier": "strike",
         "runes": (("mindrune", 1), ("earthrune", 2), ("airrune", 1)),
         "launch":  96, "travel":  97, "impact":  98,
         "cast_synth": 132, "hit_synth": 133, "castxp_centi":  950},
    19: {"obj": 3279, "name": "Fire Strike",  "level": 13, "tier": "strike",
         "runes": (("mindrune", 1), ("firerune", 3), ("airrune", 2)),
         "launch":  99, "travel": 100, "impact": 101,
         "cast_synth": 160, "hit_synth": 161, "castxp_centi": 1150},
    # ---- Bolts (chaos + element, anim caststrike) ----
    21: {"obj": 3281, "name": "Wind Bolt",    "level": 17, "tier": "bolt",
         "runes": (("chaosrune", 1), ("airrune", 2)),
         "launch": 117, "travel": 118, "impact": 119,
         "cast_synth": 218, "hit_synth": 219, "castxp_centi": 1350},
    25: {"obj": 3285, "name": "Water Bolt",   "level": 23, "tier": "bolt",
         "runes": (("chaosrune", 1), ("waterrune", 2), ("airrune", 2)),
         "launch": 120, "travel": 121, "impact": 122,
         "cast_synth": 209, "hit_synth": 210, "castxp_centi": 1650},
    28: {"obj": 3288, "name": "Earth Bolt",   "level": 29, "tier": "bolt",
         "runes": (("chaosrune", 1), ("earthrune", 3), ("airrune", 2)),
         "launch": 123, "travel": 124, "impact": 125,
         "cast_synth": 130, "hit_synth": 131, "castxp_centi": 1950},
    31: {"obj": 3291, "name": "Fire Bolt",    "level": 35, "tier": "bolt",
         "runes": (("chaosrune", 1), ("firerune", 4), ("airrune", 3)),
         "launch": 126, "travel": 127, "impact": 128,
         "cast_synth": 157, "hit_synth": 158, "castxp_centi": 2250},
    # ---- Blasts (death + element, anim caststrike) ----
    35: {"obj": 3294, "name": "Wind Blast",   "level": 41, "tier": "blast",
         "runes": (("deathrune", 1), ("airrune", 3)),
         "launch": 132, "travel": 133, "impact": 134,
         "cast_synth": 216, "hit_synth": 217, "castxp_centi": 2550},
    38: {"obj": 3297, "name": "Water Blast",  "level": 47, "tier": "blast",
         "runes": (("deathrune", 1), ("waterrune", 3), ("airrune", 3)),
         "launch": 135, "travel": 136, "impact": 137,
         "cast_synth": 207, "hit_synth": 208, "castxp_centi": 2850},
    45: {"obj": 3302, "name": "Earth Blast",  "level": 53, "tier": "blast",
         "runes": (("deathrune", 1), ("earthrune", 4), ("airrune", 3)),
         "launch": 138, "travel": 139, "impact": 140,
         "cast_synth": 128, "hit_synth": 129, "castxp_centi": 3150},
    51: {"obj": 3307, "name": "Fire Blast",   "level": 59, "tier": "blast",
         "runes": (("deathrune", 1), ("firerune", 5), ("airrune", 4)),
         "launch": 129, "travel": 130, "impact": 131,
         "cast_synth": 155, "hit_synth": 156, "castxp_centi": 3450},
    # ---- Waves (blood + element, anim castwave, members) ----
    58: {"obj": 3313, "name": "Wind Wave",    "level": 62, "tier": "wave",
         "runes": (("bloodrune", 1), ("airrune", 5)),
         "launch": 158, "travel": 159, "impact": 160,
         "cast_synth": 222, "hit_synth": 223, "castxp_centi": 3600},
    61: {"obj": 3315, "name": "Water Wave",   "level": 65, "tier": "wave",
         "runes": (("bloodrune", 1), ("waterrune", 7), ("airrune", 5)),
         "launch": 161, "travel": 162, "impact": 163,
         "cast_synth": 213, "hit_synth": 214, "castxp_centi": 3750},
    65: {"obj": 3319, "name": "Earth Wave",   "level": 70, "tier": "wave",
         "runes": (("bloodrune", 1), ("earthrune", 7), ("airrune", 5)),
         "launch": 164, "travel": 165, "impact": 166,
         "cast_synth": 134, "hit_synth": 135, "castxp_centi": 4000},
    68: {"obj": 3321, "name": "Fire Wave",    "level": 75, "tier": "wave",
         "runes": (("bloodrune", 1), ("firerune", 7), ("airrune", 5)),
         "launch": 155, "travel": 156, "impact": 157,
         "cast_synth": 162, "hit_synth": 163, "castxp_centi": 4250},
    # ---- Surges (wrath + element, anim cast_surge, members) ----
    72: {"obj": 21876, "name": "Wind Surge",  "level": 81, "tier": "surge",
         "runes": (("wrathrune", 1), ("airrune", 7)),
         "launch": 1455, "travel": 1456, "impact": 1457,
         "cast_synth": 4028, "hit_synth": 4027, "castxp_centi": 4450},
    74: {"obj": 21877, "name": "Water Surge", "level": 85, "tier": "surge",
         "runes": (("wrathrune", 1), ("waterrune", 10), ("airrune", 7)),
         "launch": 1458, "travel": 1459, "impact": 1460,
         "cast_synth": 4030, "hit_synth": 4029, "castxp_centi": 4650},
    79: {"obj": 21878, "name": "Earth Surge", "level": 90, "tier": "surge",
         "runes": (("wrathrune", 1), ("earthrune", 10), ("airrune", 7)),
         "launch": 1461, "travel": 1462, "impact": 1463,
         "cast_synth": 4025, "hit_synth": 4026, "castxp_centi": 4850},
    81: {"obj": 21879, "name": "Fire Surge",  "level": 95, "tier": "surge",
         "runes": (("wrathrune", 1), ("firerune", 10), ("airrune", 7)),
         "launch": 1464, "travel": 1465, "impact": 1466,
         "cast_synth": 4032, "hit_synth": 4031, "castxp_centi": 5050},
}


def tier_max_hit(tier, visible_magic):
    """Post-rebalance level-scaled max hit by spell tier — OpenRune
    ElementalSpells.kt getMaxHit: all spells in a tier share the same
    damage breakpoints. The per-spell cache param_1935 is the
    pre-rebalance fixed max, deliberately unused."""
    if tier == "strike":
        return 8 if visible_magic >= 13 else (
               6 if visible_magic >= 9  else (
               4 if visible_magic >= 5  else 2))
    if tier == "bolt":
        return 12 if visible_magic >= 35 else (
               11 if visible_magic >= 29 else (
               10 if visible_magic >= 23 else 9))
    if tier == "blast":
        return 16 if visible_magic >= 59 else (
               15 if visible_magic >= 53 else (
               14 if visible_magic >= 47 else 13))
    if tier == "wave":
        return 20 if visible_magic >= 75 else (
               19 if visible_magic >= 70 else (
               18 if visible_magic >= 65 else 17))
    if tier == "surge":
        return 24 if visible_magic >= 95 else (
               23 if visible_magic >= 90 else (
               22 if visible_magic >= 85 else 21))
    return 0