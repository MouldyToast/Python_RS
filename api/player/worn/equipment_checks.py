"""
equipment_checks.py — worn-equipment set/type predicates (Phase 6 of
magic port).

Mirrors the magic-relevant subset of OpenRune
api/player/worn/EquipmentChecks.kt. Melee/ranged checks (Dharok,
Torag, Justiciar, crystal/twisted bows...) land with their layers.

Functions take a worn-slot value as used by session.worn: an
(obj_id, count) tuple or None. All obj ids are grounded in osrs-dumps
symbols/obj.sym (names in comments are the cache sym names — OpenRune
resolves the identical names through its own cache table).
"""

__all__ = [
    "is_ahrim_set",
    "is_crystal_body",
    "is_crystal_bow",
    "is_crystal_helm",
    "is_crystal_legs",
    "is_dragon_hunter_crossbow",
    "is_elite_void_robe",
    "is_elite_void_top",
    "is_regular_void_robe",
    "is_regular_void_top",
    "is_smoke_staff",
    "is_tumekens_shadow",
    "is_twisted_bow",
    "is_virtus_mask",
    "is_virtus_robe_bottom",
    "is_virtus_robe_top",
    "is_void_gloves",
    "is_void_mage_helm",
    "is_void_ranger_helm",
    "is_void_robe",
    "is_void_top",
]

_SMOKE_STAVES = frozenset({
    11998,  # smoke_battlestaff
    12000,  # mystic_smoke_battlestaff
    30634,  # twinflame_staff
})

TUMEKENS_SHADOW = 27275     # tumekens_shadow (charged; 27277 = uncharged)

_DRAGON_HUNTER_CROSSBOWS = frozenset({
    21012,  # dragonhunter_xbow
    25916,  # dragonhunter_xbow_vorkath
    25918,  # dragonhunter_xbow_kbd
})

# --- Twisted bow (osrs-dumps obj.sym) ---
_TWISTED_BOWS = frozenset({
    20997,  # twisted_bow
})

# --- Crystal bow / Bow of Faerdhinen (all charged variants) ---
_CRYSTAL_BOWS = frozenset({
    23983,  # crystal_bow
    25865,  # bow_of_faerdhinen
    25867,  # bow_of_faerdhinen_infinite
    25884,  # bow_of_faerdhinen_infinite_ithell
    25886,  # bow_of_faerdhinen_infinite_iorwerth
    25888,  # bow_of_faerdhinen_infinite_trahaearn
    25890,  # bow_of_faerdhinen_infinite_cadarn
    25892,  # bow_of_faerdhinen_infinite_crwys
    25894,  # bow_of_faerdhinen_infinite_meilyr
    25896,  # bow_of_faerdhinen_infinite_amlodd
})

# --- Crystal armour (active variants only — inactive can't attack) ---
_CRYSTAL_HELMS = frozenset({
    23971,  # crystal_helmet
    27705,  # crystal_helmet_hefin
    27717,  # crystal_helmet_ithell
    27729,  # crystal_helmet_iorwerth
    27741,  # crystal_helmet_trahaearn
    27753,  # crystal_helmet_cadarn
    27765,  # crystal_helmet_crwys
    27777,  # crystal_helmet_amlodd
})

_CRYSTAL_BODIES = frozenset({
    23975,  # crystal_chestplate
    27697,  # crystal_chestplate_hefin
    27709,  # crystal_chestplate_ithell
    27721,  # crystal_chestplate_iorwerth
    27733,  # crystal_chestplate_trahaearn
    27745,  # crystal_chestplate_cadarn
    27757,  # crystal_chestplate_crwys
    27769,  # crystal_chestplate_amlodd
})

_CRYSTAL_LEGS = frozenset({
    23979,  # crystal_platelegs
    27701,  # crystal_platelegs_hefin
    27713,  # crystal_platelegs_ithell
    27725,  # crystal_platelegs_iorwerth
    27737,  # crystal_platelegs_trahaearn
    27749,  # crystal_platelegs_cadarn
    27761,  # crystal_platelegs_crwys
    27773,  # crystal_platelegs_amlodd
})

# --- Void ranger helm ---
_VOID_RANGER_HELMS = frozenset({
    11664,  # game_pest_archer_helm
    24184,  # game_pest_archer_helm_trouver
    26475,  # league_3_void_range_helm
    27006,  # league_3_void_range_helm_trouver
})

_VOID_MAGE_HELMS = frozenset({
    11663,  # game_pest_mage_helm
    24183,  # game_pest_mage_helm_trouver
    26473,  # league_3_void_mage_helm
    27005,  # league_3_void_mage_helm_trouver
})

_REGULAR_VOID_TOPS = frozenset({
    8839,   # pest_void_knight_top
    24177,  # pest_void_knight_top_trouver
    26463,  # league_3_void_knight_top
    27000,  # league_3_void_knight_top_trouver
})

_ELITE_VOID_TOPS = frozenset({
    13072,  # elite_void_knight_top
    24178,  # elite_void_knight_top_trouver
    26469,  # league_3_void_knight_top_elite
    27003,  # league_3_void_knight_top_elite_trouver
})

_REGULAR_VOID_ROBES = frozenset({
    8840,   # pest_void_knight_robes
    24179,  # pest_void_knight_robes_trouver
    26465,  # league_3_void_knight_robes
    27001,  # league_3_void_knight_robes_trouver
})

_ELITE_VOID_ROBES = frozenset({
    13073,  # elite_void_knight_robes
    24180,  # elite_void_knight_robes_trouver
    26471,  # league_3_void_knight_robes_elite
    27004,  # league_3_void_knight_robes_elite_trouver
})

_VOID_GLOVES = frozenset({
    8842,   # pest_void_knight_gloves
    24182,  # pest_void_knight_gloves_trouver
    26467,  # league_3_void_knight_gloves
    27002,  # league_3_void_knight_gloves_trouver
})

# Barrows degrade states share one predicate set per piece (100/75/50/25):
_AHRIM_HELMS = frozenset({4856, 4857, 4858, 4859})    # barrows_ahrim_head_*
_AHRIM_TOPS = frozenset({4868, 4869, 4870, 4871})     # barrows_ahrim_body_*
_AHRIM_LEGS = frozenset({4874, 4875, 4876, 4877})     # barrows_ahrim_legs_*
_AHRIM_STAFFS = frozenset({4862, 4863, 4864, 4865})   # barrows_ahrim_weapon_*


def _obj_id(item):
    return item[0] if item is not None else None


def is_smoke_staff(item):
    return _obj_id(item) in _SMOKE_STAVES


def is_tumekens_shadow(item):
    return _obj_id(item) == TUMEKENS_SHADOW


# --- Virtus armour (base + ornament kit variants, per OpenRune EquipmentChecks) ---
_VIRTUS_MASKS = frozenset({
    26241,  # virtus_mask
    30437,  # virtus_mask_ornament
})

_VIRTUS_TOPS = frozenset({
    26243,  # virtus_robe_top
    30439,  # virtus_robe_top_ornament
})

_VIRTUS_LEGS = frozenset({
    26245,  # virtus_robe_bottom
    30441,  # virtus_robe_bottom_ornament
})


def is_virtus_mask(item):
    return _obj_id(item) in _VIRTUS_MASKS


def is_virtus_robe_top(item):
    return _obj_id(item) in _VIRTUS_TOPS


def is_virtus_robe_bottom(item):
    return _obj_id(item) in _VIRTUS_LEGS


def is_dragon_hunter_crossbow(item):
    return _obj_id(item) in _DRAGON_HUNTER_CROSSBOWS


def is_twisted_bow(item):
    return _obj_id(item) in _TWISTED_BOWS


def is_crystal_bow(item):
    return _obj_id(item) in _CRYSTAL_BOWS


def is_crystal_helm(item):
    return _obj_id(item) in _CRYSTAL_HELMS


def is_crystal_body(item):
    return _obj_id(item) in _CRYSTAL_BODIES


def is_crystal_legs(item):
    return _obj_id(item) in _CRYSTAL_LEGS


def is_void_ranger_helm(item):
    return _obj_id(item) in _VOID_RANGER_HELMS


def is_void_mage_helm(item):
    return _obj_id(item) in _VOID_MAGE_HELMS


def is_regular_void_top(item):
    return _obj_id(item) in _REGULAR_VOID_TOPS


def is_elite_void_top(item):
    return _obj_id(item) in _ELITE_VOID_TOPS


def is_void_top(item):
    return is_regular_void_top(item) or is_elite_void_top(item)


def is_regular_void_robe(item):
    return _obj_id(item) in _REGULAR_VOID_ROBES


def is_elite_void_robe(item):
    return _obj_id(item) in _ELITE_VOID_ROBES


def is_void_robe(item):
    return is_regular_void_robe(item) or is_elite_void_robe(item)


def is_void_gloves(item):
    return _obj_id(item) in _VOID_GLOVES


def is_ahrim_set(helm, top, legs, weapon):
    """Full Ahrim's (any degrade states) — the improved-passive check
    also requires the Amulet of the damned, done by the caller."""
    return (_obj_id(helm) in _AHRIM_HELMS
            and _obj_id(top) in _AHRIM_TOPS
            and _obj_id(legs) in _AHRIM_LEGS
            and _obj_id(weapon) in _AHRIM_STAFFS)
