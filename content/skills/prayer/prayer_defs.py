"""
content/interfaces/prayer_tab/prayer_defs.py — rev-239 prayer data.

Every value here is verified against primary sources — do not "fix"
from memory:
  - varbit ids / bit layout:   osrs-dumps config/dump.varbit.
    All 29 prayers are single bits of varp 83 (`prayer0`);
    prayer_allactive (varbit 4101) spans bits 0-28 of the same varp.
  - components / names / levels / sounds:  osrs-dumps config/dump.obj
    params on the enum_4956 obj list (param_630 = bit id,
    param_1751 = component, param_1753 = level, param_1755 = sound).
    NOTE: the obj slots are mislabeled `xmas16_*` in the dump — the
    params are the real prayer configs (obj ids 20803-20831).
  - drain effects / unlock reqs:  OpenRune
    .data/raw-cache/server/items.toml (param.prayer_drain_effect,
    prayer_unlock_varbit, statreq1_level).
  - collision groups:  cache enums 866 (attack), 867 (strength),
    868 (defence), 869 (overhead) — keyed by bit id.
  - sounds 2663 (disable) / 2672 (depletion):  OpenRune
    .data/gamevals/synth.rscm.

OpenRune reference: content/interfaces/prayer-tab
(Prayer.kt, PrayerRepository.kt, PrayerTabScript.kt).
"""

from dataclasses import dataclass

from api.config import refs

__all__ = [
    "ALL_BONE_DEFS", "ALTAR_XP_MULT", "ASH_DEFS",
    "ATTACK_GROUP", "BONE_DEFS", "BoneDef",
    "COLLISION_GROUPS", "DEFENCE_GROUP",
    "DRAIN_BASE_RESISTANCE",
    "OVERHEAD_GROUP",
    "PRAYER_ACTIVE_MASK", "PRAYERBOOK_IFACE", "PRAYERS",
    "PRAYERS_BY_BIT", "PRAYERS_BY_COMSUB", "PrayerDef",
    "SEQ_BONE_SACRIFICE", "SEQ_BURY", "SEQ_HUMAN_PRAY", "SEQ_SCATTER",
    "SPOTANIM_SACRIFICE", "STRENGTH_GROUP",
    "SYNTH_BURY", "SYNTH_PRAYER_DEPLETE", "SYNTH_PRAYER_DISABLE",
    "SYNTH_SCATTER",
    "VARBIT_ALLACTIVE", "VARBIT_KINGS_RANSOM", "VARBIT_QP_ACTIVE",
    "VARBIT_QP_SELECTED", "VARBIT_UNLOCK_AUGURY",
    "VARBIT_UNLOCK_PRESERVE", "VARBIT_UNLOCK_RIGOUR",
    "VARP_PRAYER0", "VARP_PRAYER1",
]


# ── varps / varbits (dump.varbit) ──────────────────────────────────
VARP_PRAYER0 = refs.varps.prayer0            # all 29 active-prayer bits (bits 0-28)
VARP_PRAYER1 = refs.varps.prayer1            # quickprayer_selected bits (same layout)
VARBIT_ALLACTIVE = refs.varbits.prayer_allactive      # bits 0-28 of varp 83 (any prayer on)
VARBIT_QP_SELECTED = refs.varbits.quickprayer_selected    # bits 0-28 of varp 84
VARBIT_QP_ACTIVE = refs.varbits.quickprayer_active      # bit 0 of varp 375
PRAYER_ACTIVE_MASK = 0x1FFFFFFF   # bits 0-28

# Unlock varbits (values a fresh offline account needs set):
VARBIT_KINGS_RANSOM = refs.varbits.kr_knightwaves_state      # >= 8 unlocks Chivalry + Piety
VARBIT_UNLOCK_RIGOUR = refs.varbits.prayer_rigour_unlocked     # 1 = Rigour learnt
VARBIT_UNLOCK_AUGURY = refs.varbits.prayer_augury_unlocked     # 1 = Augury learnt
VARBIT_UNLOCK_PRESERVE = refs.varbits.prayer_preserve_unlocked   # 1 = Preserve learnt

# ── sounds / anims ─────────────────────────────────────────────────
SYNTH_PRAYER_DISABLE = 2663     # synth.prayer_disable (click-off)
SYNTH_PRAYER_DEPLETE = 2672     # synth.prayer_drain (points ran out)
SEQ_HUMAN_PRAY = 645            # seq.human_pray (altar recharge)

# ── drain (PrayerDrainScript.kt) ───────────────────────────────────
# resistance = DRAIN_BASE_RESISTANCE + 2 * equipment prayer bonus;
# each tick counter += sum(drain of active prayers); every
# `resistance` counter points costs 1 prayer point.
DRAIN_BASE_RESISTANCE = 60

# ── prayer tab UI ──────────────────────────────────────────────────
PRAYERBOOK_IFACE = refs.interfaces.prayerbook          # interface.prayerbook
# button components are 541:comsub — prayerbook:prayerN = 541:(N+8)


@dataclass(frozen=True)
class PrayerDef:
    bit: int              # bit index in varp 83 == OpenRune prayer id
    varbit: int           # cache varbit for this prayer's on/off flag
    comsub: int           # prayerbook (541) button component id
    name: str
    level: int            # base Prayer level requirement
    drain: int            # drain effect per tick while active
    sound: int            # activation synth id (param_1755)
    overhead: int = None  # headicon id (protect/retri/redem/smite)
    defence_req: int = None      # base Defence level requirement
    unlock_varbit: int = None    # varbit that must be >= unlock_state
    unlock_state: int = 1


# Bit-ordered.  comsub column comes from param_1751 on each obj —
# note bits 19-23 are NOT component-sequential (Mystic Will is
# prayer22 / 541:30, Hawk Eye prayer20 / 541:28, etc).
PRAYERS = (
    PrayerDef(0,  4104,  9, "Thick Skin",            1,  1, 2690),
    PrayerDef(1,  4105, 10, "Burst of Strength",     4,  1, 2688),
    PrayerDef(2,  4106, 11, "Clarity of Thought",    7,  1, 2664),
    PrayerDef(3,  4107, 12, "Rock Skin",            10,  6, 2684),
    PrayerDef(4,  4108, 13, "Superhuman Strength",  13,  6, 2689),
    PrayerDef(5,  4109, 14, "Improved Reflexes",    16,  6, 2662),
    PrayerDef(6,  4110, 15, "Rapid Restore",        19,  1, 2679),
    PrayerDef(7,  4111, 16, "Rapid Heal",           22,  2, 2678),
    PrayerDef(8,  4112, 17, "Protect Item",         25,  2, 1982),
    PrayerDef(9,  4113, 18, "Steel Skin",           28, 12, 2687),
    PrayerDef(10, 4114, 19, "Ultimate Strength",    31, 12, 2691),
    PrayerDef(11, 4115, 20, "Incredible Reflexes",  34, 12, 2667),
    PrayerDef(12, 4116, 21, "Protect from Magic",   37, 12, 2675,
              overhead=2),
    PrayerDef(13, 4117, 22, "Protect from Missiles", 40, 12, 2677,
              overhead=1),
    PrayerDef(14, 4118, 23, "Protect from Melee",   43, 12, 2676,
              overhead=0),
    PrayerDef(15, 4119, 24, "Retribution",          46,  3, 2682,
              overhead=3),
    PrayerDef(16, 4120, 25, "Redemption",           49,  6, 2680,
              overhead=5),
    PrayerDef(17, 4121, 26, "Smite",                52, 18, 2686,
              overhead=4),
    PrayerDef(18, 4122, 27, "Sharp Eye",             8,  1, 2685),
    PrayerDef(19, 4123, 30, "Mystic Will",           9,  1, 2670),
    PrayerDef(20, 4124, 28, "Hawk Eye",             26,  6, 2666),
    PrayerDef(21, 4125, 31, "Mystic Lore",          27,  6, 2668),
    PrayerDef(22, 4126, 29, "Eagle Eye",            44, 12, 2665),
    PrayerDef(23, 4127, 32, "Mystic Might",         45, 12, 2669),
    PrayerDef(24, 5464, 33, "Rigour",               74, 24, 2685,
              defence_req=70, unlock_varbit=VARBIT_UNLOCK_RIGOUR),
    PrayerDef(25, 4128, 34, "Chivalry",             60, 24, 3826,
              defence_req=65, unlock_varbit=VARBIT_KINGS_RANSOM,
              unlock_state=8),
    PrayerDef(26, 4129, 35, "Piety",                70, 24, 3825,
              defence_req=70, unlock_varbit=VARBIT_KINGS_RANSOM,
              unlock_state=8),
    PrayerDef(27, 5465, 36, "Augury",               77, 24, 2670,
              defence_req=70, unlock_varbit=VARBIT_UNLOCK_AUGURY),
    PrayerDef(28, 5466, 37, "Preserve",             55,  2, 2679,
              unlock_varbit=VARBIT_UNLOCK_PRESERVE),
)

PRAYERS_BY_BIT = {p.bit: p for p in PRAYERS}
PRAYERS_BY_COMSUB = {p.comsub: p for p in PRAYERS}


# ── collision groups (cache enums 866-869, keyed by bit id) ────────
# Enabling a prayer disables every OTHER active prayer sharing any
# of its groups (PrayerRepository.loadMappedCollisions semantics).
ATTACK_GROUP = frozenset({2, 5, 11, 18, 19, 20, 21, 22, 23,
                          24, 25, 26, 27})              # enum 866
STRENGTH_GROUP = frozenset({1, 4, 10, 18, 19, 20, 21, 22, 23,
                            24, 25, 26, 27})            # enum 867
DEFENCE_GROUP = frozenset({0, 3, 9, 24, 25, 26, 27})    # enum 868
OVERHEAD_GROUP = frozenset({12, 13, 14, 15, 16, 17})    # enum 869

COLLISION_GROUPS = (ATTACK_GROUP, STRENGTH_GROUP,
                    DEFENCE_GROUP, OVERHEAD_GROUP)


# ── bone burying / ash scattering (Bones.java) ────────────────────
# Every obj id verified against rev-239 osrs-dumps obj.sym.
# XP values from OpenRune Bones enum (wiki-sourced).

SEQ_BURY = 827          # seq.human_pickupfloor
SEQ_SCATTER = 2295      # seq.farming_ingredient_sprinkle
SYNTH_BURY = 2738       # synth_2738 (bury sound)
SYNTH_SCATTER = 2444    # synth_2444 (scatter sound)

# Altar offering (AltarOPlugin.java / ChaosAltar.java):
SEQ_BONE_SACRIFICE = 3705   # seq.human_bone_sacrifice
SPOTANIM_SACRIFICE = 624     # spotanim.poh_bone_sacrifice
ALTAR_XP_MULT = 3.5          # gilded / home altar multiplier


@dataclass(frozen=True)
class BoneDef:
    obj_id: int
    xp: float          # base prayer xp (wiki units)
    name: str           # display name for messages
    is_ash: bool = False


# ── bones (iop1 = "Bury") ─────────────────────────────────────────
#
# obj.sym name              id    wiki xp
# ──────────────────────────────────────────
BONE_DEFS = (
    # Regular bones & variants (all 4.5 xp)
    BoneDef(526,    4.5,  "bones"),              # bones
    BoneDef(2530,   4.5,  "bones"),              # newbiebones
    BoneDef(3187,   4.5,  "bones"),              # mm_skeleton_bones
    BoneDef(528,    4.5,  "burnt bones"),         # bones_burnt

    # Bat bones
    BoneDef(530,    5.0,  "bat bones"),           # bat_bones

    # Wolf bones
    BoneDef(2859,   4.5,  "wolf bones"),          # wolf_bones

    # Monkey bones (all 5.0 xp)
    BoneDef(3179,   5.0,  "monkey bones"),        # mm_small_ninja_monkey_bones
    BoneDef(3180,   5.0,  "monkey bones"),        # mm_medium_ninja_monkey_bones
    BoneDef(3181,   5.0,  "monkey bones"),        # mm_normal_gorilla_monkey_bones
    BoneDef(3182,   5.0,  "monkey bones"),        # mm_bearded_gorilla_monkey_bones
    BoneDef(3183,   5.0,  "monkey bones"),        # mm_normal_monkey_bones
    BoneDef(3185,   5.0,  "monkey bones"),        # mm_small_zombie_monkey_bones
    BoneDef(3186,   5.0,  "monkey bones"),        # mm_large_zombie_monkey_bones

    # Big bones
    BoneDef(532,   15.0,  "big bones"),           # big_bones

    # Shaikahan bones (Tai Bwo Wannai beast)
    BoneDef(3123,  25.0,  "shaikahan bones"),     # tbwt_beast_bones

    # Jogre bones & variants
    BoneDef(3125,  15.0,  "jogre bones"),         # tbwt_jogre_bones
    BoneDef(3127,  16.0,  "burnt jogre bones"),   # tbwt_burnt_jogre_bones
    BoneDef(3128,  17.0,  "pasty jogre bones"),   # tbwt_burnt_jogre_bones_in_raw_karambwanji_paste
    BoneDef(3129,  17.0,  "pasty jogre bones"),   # tbwt_burnt_jogre_bones_in_cooked_karambwanji_paste
    BoneDef(3131,  17.0,  "pasty jogre bones"),   # tbwt_jogre_bones_in_raw_karambwanji_paste
    BoneDef(3132,  17.0,  "pasty jogre bones"),   # tbwt_jogre_bones_in_cooked_karambwanji_paste
    BoneDef(3130,  17.0,  "marinated jogre bones"),  # tbwt_burnt_jogre_bones_marinated

    # Zogre bones
    BoneDef(4812,  22.5,  "zogre bones"),         # zogre_bones

    # Baby dragon bones
    BoneDef(534,   30.0,  "babydragon bones"),    # babydragon_bones

    # Wyrm bones
    BoneDef(22780, 50.0,  "wyrm bones"),          # wyrm_bones

    # Dragon bones & wyvern bones (both 72 xp)
    BoneDef(536,   72.0,  "dragon bones"),        # dragon_bones
    BoneDef(6812,  72.0,  "wyvern bones"),        # wyvern_bones

    # Drake bones
    BoneDef(22783, 80.0,  "drake bones"),         # drake_bones

    # Fayrg bones
    BoneDef(4830,  84.0,  "fayrg bones"),         # zogre_ancestral_bones_fayg

    # Lava dragon bones
    BoneDef(11943, 85.0,  "lava dragon bones"),   # lava_dragon_bones

    # Raurg bones
    BoneDef(4832,  96.0,  "raurg bones"),         # zogre_ancestral_bones_raurg

    # Hydra bones
    BoneDef(22786, 110.0, "hydra bones"),         # hydra_bones

    # Dagannoth king bones
    BoneDef(6729,  125.0, "dagannoth bones"),     # dagannoth_king_bones

    # Ourg bones
    BoneDef(4834,  140.0, "ourg bones"),          # zogre_ancestral_bones_ourg

    # Superior dragon bones
    BoneDef(22124, 150.0, "superior dragon bones"),  # dragon_bones_superior

    # Long bone / Curved bone (15 xp, no bonecrusher effects)
    BoneDef(10976, 15.0,  "long bone"),           # dorgesh_construction_bone
    BoneDef(10977, 15.0,  "curved bone"),         # dorgesh_construction_bone_curved
)

# ── demonic ashes (iop1 = "Scatter") ──────────────────────────────
ASH_DEFS = (
    BoneDef(25766,  10.0, "fiendish ashes",  is_ash=True),   # fiendish_ashes
    BoneDef(25769,  25.0, "vile ashes",      is_ash=True),   # vile_ashes
    BoneDef(25772,  65.0, "malicious ashes", is_ash=True),   # malicious_ashes
    BoneDef(25775,  85.0, "abyssal ashes",   is_ash=True),   # abyssal_ashes
    BoneDef(25778, 110.0, "infernal ashes",  is_ash=True),   # infernal_ashes
)

ALL_BONE_DEFS = {b.obj_id: b for b in BONE_DEFS + ASH_DEFS}
