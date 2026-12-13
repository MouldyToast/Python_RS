"""
content/skills/herblore/herblore_defs.py — the Herblore tables.

PURE DATA. No logic, no engine imports. Same contract as
cooking_defs.py / mining_defs.py: reviewable against the source
table without reading any code. The frozen dataclasses below are
schema, not behaviour.

Ported from OpenRune-Server content/skills/herblore/ (tick timings,
message strings, event registration) and the Zenyte zip herblore/
(comprehensive item ID tables, decimal xp precision). Every obj sym
below was machine-checked against rev-239 osrs-dumps symbols/obj.sym.

XP PRECISION: OpenRune uses integer xp; Zenyte uses decimals that
match the wiki. The live game stores xp in tenths internally, so the
Zenyte/wiki values are more faithful. This file uses the decimal form.
Rows where Zenyte and OpenRune disagree are noted inline.

REV-239 SYM TRAPS (verification surfaced):
    * grimy herbs         -> unidentified_* (not grimy_*)
    * marrentill          -> marentill (single r in the sym)
    * suqah tooth         -> suqka_tooth
    * kebbit teeth        -> huntingbeast_sabreteeth
    * ground ashes        -> ground_ashes (8865), input = ashes (592)
    * volcanic ash        -> fossil_volcanic_ash (21622)
    * lava scale shard    -> lava_shard (11994), input = lava_scale (11992)
    * crushed sup. dragon -> crushed_dragon_bones (21975),
                             input = dragon_bones_superior (22124)
    * crystal dust (SotE) -> prif_crystal_shard_crushed (23964),
                             input = prif_crystal_shard (23962)

ANIMATIONS (verified against rsmod .data/symbols/seq.sym):
    363 human_herbing_vial   — mixing (herb+vial, unf+secondary)
    364 human_herbing_grind  — pestle grinding
    1989 human_chocolate_fletching — knife cutting (chocolate only)

TICK TIMINGS (from OpenRune weakQueue calls):
    Herb cleaning:     first at 1 tick, repeat every 2 ticks
    Pestle grinding:   first at 1 tick, repeat every 3 ticks
    Unfinished potion: first at 1 tick, repeat every 4 ticks (H2)
    Finished potion:   first at 1 tick, repeat every 4 ticks (H3)
    Herb tar:          first at 1 tick, repeat every 4 ticks (H4)
"""

from dataclasses import dataclass

from api.config import refs

__all__ = [
    "ANIM_MIX", "ANIM_GRIND", "ANIM_CUT",
    "SOUND_CUT",
    "CYCLE_CLEAN", "CYCLE_GRIND", "CYCLE_MIX",
    "PESTLE_ID", "KNIFE_ID", "VIAL_WATER_ID",
    "CleanHerb", "CLEANING_HERBS", "CLEAN_BY_GRIMY",
    "GrindRecipe", "GRINDING_RECIPES", "GRIND_BY_ITEM",
    "UnfPotion", "UNF_POTIONS", "UNF_BY_HERB",
    "HERB_IDS", "SPECIAL_BASE_IDS",
    "FinishedPotion", "FINISHED_POTIONS",
    "FINISHED_BY_ITEM", "FINISHED_EXCLUDE",
    "ComplexPotion", "COMPLEX_POTIONS",
    "HerbTar", "HERB_TARS", "SWAMP_TAR_ID", "TAR_QTY",
    "MODE_MAKE", "SKILLMULTI_IFACE", "ITEM_CHILD_BASE",
    "CS2_SKILLMULTI_SETUP", "MENU_CAP",
]

# ── animations ─────────────────────────────────────────────────
ANIM_MIX   = 363    # seq.sym: human_herbing_vial
ANIM_GRIND = 364    # seq.sym: human_herbing_grind
ANIM_CUT   = 1989   # seq.sym: human_chocolate_fletching

# ── sounds ─────────────────────────────────────────────────────
SOUND_CUT  = 2605   # synth played with chocolate+knife (Zenyte ref)

# ── tick cycles ────────────────────────────────────────────────
# These are the REPEAT intervals (second action onward).
# First action always fires 1 tick after interaction.
CYCLE_CLEAN = 2     # OpenRune weakQueue("queue.herblore_clean", 2)
CYCLE_GRIND = 3     # OpenRune weakQueue("queue.herblore_crush", 3)
CYCLE_MIX   = 4     # OpenRune weakQueue("queue.herblore_*", 4)

# ── tool IDs (hardcoded, not sym-resolved) ─────────────────────
# These are stable enough to inline; the sym would just be the
# same number through resolve_sym("obj", "pestle_and_mortar").
PESTLE_ID     = 233   # pestle_and_mortar
KNIFE_ID      = 946   # knife
VIAL_WATER_ID = 227   # vial_water


# ══════════════════════════════════════════════════════════════
# Phase 1A: Herb Cleaning
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class CleanHerb:
    """One grimy -> clean herb recipe.

    grimy/clean are obj sym names resolved at startup.
    level is the minimum Herblore level. xp is awarded on clean.
    No animation on live — cleaning is instant (wiki, OpenRune,
    Zenyte all agree).
    """
    grimy: int      # grimy obj id (iop1=Clean in cache)
    clean: int      # clean obj id
    level: int
    xp: float


# Every grimy herb verified in rev-239 dump.obj with iop1=Clean.
# Order = level order.
#
# Xp: Zenyte decimal values (wiki-faithful). Where OpenRune's
# integer xp disagrees, the OpenRune value is noted.
CLEANING_HERBS = [
    #                      grimy  clean  lvl   xp     OpenRune xp
    CleanHerb(              199,   249,   3,   2.5),  # 2
    CleanHerb(             1525,  1526,   3,   2.5),  # (not in OpenRune)
    CleanHerb(              201,   251,   5,   3.8),  # 3
    CleanHerb(              203,   253,  11,   5.0),  # 5  (same)
    CleanHerb(              205,   255,  20,   6.3),  # 6
    CleanHerb(              207,   257,  25,   7.5),  # 8
    CleanHerb(             3049,  2998,  30,   8.0),  # 8  (same)
    CleanHerb(              209,   259,  40,   8.8),  # 9
    CleanHerb(              211,   261,  48,  10.0),  # 10 (same)
    CleanHerb(              213,   263,  54,  11.3),  # 11
    CleanHerb(             3051,  3000,  59,  11.8),  # 12
    CleanHerb(              215,   265,  65,  12.5),  # 13
    CleanHerb(             2485,  2481,  67,  13.1),  # 13
    CleanHerb(              217,   267,  70,  13.8),  # 13
    CleanHerb(              219,   269,  75,  15.0),  # 14
]
# Index: {grimy_id: CleanHerb}
CLEAN_BY_GRIMY = {h.grimy: h for h in CLEANING_HERBS}


# ══════════════════════════════════════════════════════════════
# Phase 1B: Pestle & Mortar Grinding
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class GrindRecipe:
    """One item + pestle -> crushed product.

    item/product are obj ids. qty is the output amount per crush
    (1 for most; 3-6 random for lava scale). qty_max is set only
    for variable-quantity outputs (lava scale). Pestle is required
    in inventory but never consumed.

    No herblore level required for any grind (level=0, xp=0 in
    both OpenRune and Zenyte). The xp field is kept for potential
    future additions.

    knife_alt: if True, this item can also be processed with a
    knife (946) instead of a pestle. Only chocolate bar uses this.
    """
    item: int       # input obj id
    product: int    # output obj id
    qty: int = 1    # output quantity (min if qty_max is set)
    qty_max: int = 0    # 0 = fixed qty; >0 = random(qty, qty_max)
    level: int = 0
    xp: float = 0.0
    knife_alt: bool = False


# Every id verified present in rev-239 symbols/obj.sym.
# Order = Zenyte reference order (roughly by item id).
GRINDING_RECIPES = [
    #                          item  product  qty  max  lvl  xp   knife
    GrindRecipe(                237,    235),              # unicorn_horn -> unicorn_horn_dust
    GrindRecipe(               1973,   1975, knife_alt=True),  # chocolate_bar -> chocolate_dust
    GrindRecipe(                243,    241),              # blue_dragon_scale -> dragon_scale_dust
    GrindRecipe(               5075,   6693),              # bird_nest_empty -> crushed_bird_nest
    GrindRecipe(               9735,   9736),              # desert_goat_horn -> ground_desert_goat_horn
    GrindRecipe(                592,   8865),              # ashes -> ground_ashes
    GrindRecipe(               9079,   9082),              # suqka_tooth -> lunar_groundtooth
    GrindRecipe(              10109,  10111),              # huntingbeast_sabreteeth -> _dust
    GrindRecipe(              11992,  11994, qty=3, qty_max=6),  # lava_scale -> lava_shard (3-6)
    GrindRecipe(              22124,  21975),              # dragon_bones_superior -> crushed_dragon_bones
    GrindRecipe(              26231,  26368),              # nihil_shard -> nihil_dust
    GrindRecipe(              23962,  23964, qty=10),      # prif_crystal_shard -> crushed (×10)
    # NOTE: lava_shard qty 3-6 base. Wilderness Sword 3 diary reward
    # would boost to 6-9 — no diary system yet; use base range.
    # Breadcrumb: when diary system exists, check DiaryReward here.
]
# Index: {item_id: GrindRecipe}
GRIND_BY_ITEM = {r.item: r for r in GRINDING_RECIPES}

# ── interface-270 skillmulti constants ─────────────────────────
# Shared by all herblore subsystems that open a make-X menu.
# Exact same wire as cooking.py / cooking_combo.py / smithing.py.
# Verified against rev-239 osrs-dumps: symbols/component.sym
# 270:15..32 = skillmulti:a..r, cs2 2046/2048/2052.
SKILLMULTI_IFACE     = refs.interfaces.skillmulti
ITEM_CHILD_BASE      = refs.components.skillmulti_a.child    # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE            = 22    # enum_1809 val=22 "Make"
MENU_CAP             = 18    # item slots a..r


# ══════════════════════════════════════════════════════════════
# Phase 2: Unfinished Potions (herb + vial → unf potion)
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class UnfPotion:
    """One clean herb + base vial → unfinished potion recipe.

    herb/base/unf are obj ids. Level is the minimum Herblore level
    to create the unfinished potion (matches herb cleaning level per
    OSRS wiki and OpenRune; Zenyte uses the first finished potion
    level instead — wiki/OpenRune are more accurate).

    xp: 0 on live per wiki. OpenRune gives small xp (2-14 matching
    cleaning xp) — this is flagged for live-capture truing but we
    use 0 to match wiki.

    base is typically VIAL_WATER_ID (227). Special-base potions use
    vial_of_blood (22446) or coconut_milk (5935).
    """
    herb: int       # clean herb obj id
    base: int       # base vial obj id (227 / 22446 / 5935)
    unf: int        # unfinished potion obj id
    level: int
    xp: float = 0.0


# Standard unfinished potions (herb + vial of water).
# Levels match the herb CLEANING level (OpenRune / wiki authority,
# NOT Zenyte's finished-potion levels). All IDs verified rev-239.
UNF_POTIONS = [
    #                    herb   base   unf   lvl  xp
    # ── standard (vial of water = 227) ──────────────
    UnfPotion(            249,   227,    91,   3),  # guam_leaf      → guamvial
    UnfPotion(            251,   227,    93,   5),  # marentill      → marrentillvial
    UnfPotion(            253,   227,    95,  11),  # tarromin       → tarrominvial
    UnfPotion(            255,   227,    97,  20),  # harralander    → harralandervial
    UnfPotion(            257,   227,    99,  25),  # ranarr_weed    → ranarrvial
    UnfPotion(           2998,   227,  3002,  30),  # toadflax       → toadflaxvial
    UnfPotion(            259,   227,   101,  40),  # irit_leaf      → iritvial
    UnfPotion(            261,   227,   103,  48),  # avantoe        → avantoevial
    UnfPotion(            263,   227,   105,  54),  # kwuarm         → kwuarmvial
    UnfPotion(           3000,   227,  3004,  59),  # snapdragon     → snapdragonvial
    UnfPotion(            265,   227,   107,  65),  # cadantine      → cadantinevial
    UnfPotion(           2481,   227,  2483,  67),  # lantadyme      → lantadymevial
    UnfPotion(            267,   227,   109,  70),  # dwarf_weed     → dwarfweedvial
    UnfPotion(            269,   227,   111,  75),  # torstol        → torstolvial

    # ── special bases ───────────────────────────────
    UnfPotion(            265, 22446, 22443,  80),  # cadantine + vial_blood → cadantine_bloodvial
    UnfPotion(           2998,  5935,  5942,  68),  # toadflax  + coconut_milk → unfinished_antidote+
    UnfPotion(           6016,  5935,  5936,  73),  # cactus_spine + coconut_milk → unfinished_weapon_poison+
    UnfPotion(            259,  5935,  5951,  79),  # irit_leaf + coconut_milk → unfinished_antidote++
    UnfPotion(           2398,  5935,  5939,  82),  # nightshade + coconut_milk → unfinished_weapon_poison++
]

# Index: {herb_id: [UnfPotion, ...]}  (a herb can map to multiple
# unf potions — e.g. toadflax → toadflaxvial AND antidote+_unf)
UNF_BY_HERB = {}
for _u in UNF_POTIONS:
    UNF_BY_HERB.setdefault(_u.herb, []).append(_u)

# Sets for routing exclusion: these items should be dispatched
# to the unf-potion handler, NOT the finished-potion handler.
HERB_IDS = frozenset(u.herb for u in UNF_POTIONS)
SPECIAL_BASE_IDS = frozenset(u.base for u in UNF_POTIONS if u.base != VIAL_WATER_ID)


# ══════════════════════════════════════════════════════════════
# Phase 3: Finished Potions (unf + secondary → 3-dose product)
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class FinishedPotion:
    """One unfinished potion + secondary → finished potion recipe.

    unf/secondary/product are obj ids. four_dose is the 4-dose
    variant id for the amulet of chemistry proc (Phase 6A);
    -1 means no 4-dose variant exists (weapon poisons, blamish oil).

    Multi-input potions (bastion, battlemage, super combat, forgotten
    brew, super antifire) are NOT in this table — they go in H4's
    COMPLEX_POTIONS list due to their unique input requirements.
    Same for dose-variant potions (stamina, divine, anti-venom).
    """
    unf: int            # unfinished potion obj id
    secondary: int      # secondary ingredient obj id
    product: int        # 3-dose finished potion obj id
    four_dose: int      # 4-dose id for amulet of chemistry (-1 = none)
    level: int
    xp: float


# 30 standard finished potions (unf + single secondary → product).
# All IDs verified against rev-239 symbols/obj.sym.
# Order = level order (Zenyte reference order).
# Xp values from Zenyte (decimal precision, wiki-faithful).
FINISHED_POTIONS = [
    #                             unf    sec     prod   4dose  lvl   xp
    FinishedPotion(                91,   221,     121,  2428,   3,  25.0),   # attack
    FinishedPotion(                93,   235,     175,  2446,   5,  37.5),   # antipoison
    FinishedPotion(                95,   225,     115,   113,  12,  50.0),   # strength
    FinishedPotion(                97, 21622,    6472,  6470,  21,  60.0),   # compost
    FinishedPotion(                97,   223,     127,  2430,  22,  62.5),   # restore
    FinishedPotion(                97,  1581,    1582,    -1,  25,  80.0),   # blamish oil
    FinishedPotion(                97,  1975,    3010,  3008,  26,  67.5),   # energy
    FinishedPotion(                99,   239,     133,  2432,  30,  75.0),   # defence
    FinishedPotion(              3002,  2152,    3034,  3032,  34,  80.0),   # agility
    FinishedPotion(                97,  9736,    9741,  9739,  36,  84.0),   # combat
    FinishedPotion(                99,   231,     139,  2434,  38,  87.5),   # prayer
    FinishedPotion(               101,   221,     145,  2436,  45, 100.0),   # super attack
    FinishedPotion(               101,   235,     181,  2448,  48, 106.3),   # super antipoison
    FinishedPotion(               103,   231,     151,  2438,  50, 112.5),   # fishing
    FinishedPotion(               103,  2970,    3018,  3016,  52, 117.5),   # super energy
    FinishedPotion(               103, 10111,   10000,  9998,  53, 120.0),   # hunter
    FinishedPotion(               105,   225,     157,  2440,  55, 125.0),   # super strength
    FinishedPotion(               105,   241,     187,    -1,  60, 137.5),   # weapon poison
    FinishedPotion(              3004,   223,    3026,  3024,  63, 142.5),   # super restore
    FinishedPotion(               107,   239,     163,  2442,  66, 150.0),   # super defence
    FinishedPotion(              5942,  6049,    5945,  5943,  68, 155.0),   # antidote+
    FinishedPotion(              2483,   241,    2454,  2452,  69, 157.5),   # antifire
    FinishedPotion(               109,   245,     169,  2444,  72, 162.5),   # ranging
    FinishedPotion(              5936,   223,    5937,    -1,  73, 165.0),   # weapon poison+
    FinishedPotion(              2483,  3138,    3042,  3040,  76, 172.5),   # magic
    FinishedPotion(               111,   247,     189,  2450,  78, 175.0),   # zamorak brew
    FinishedPotion(              5951,  6051,    5954,  5952,  79, 177.5),   # antidote++
    FinishedPotion(              3002,  6693,    6687,  6685,  81, 180.0),   # saradomin brew
    FinishedPotion(              5939,  6018,    5940,    -1,  82, 190.0),   # weapon poison++
    FinishedPotion(               109, 26368,   26342, 26340,  85, 190.0),   # ancient brew
]

# Index: {item_id: [FinishedPotion, ...]}  for every item that
# participates in a finished potion recipe (both unf and secondary).
# The finished-potion dispatcher uses this to find candidates when
# any two items are used together.
FINISHED_BY_ITEM = {}
for _fp in FINISHED_POTIONS:
    FINISHED_BY_ITEM.setdefault(_fp.unf, []).append(_fp)
    FINISHED_BY_ITEM.setdefault(_fp.secondary, []).append(_fp)

# Items that should NOT be dispatched through the finished-potion
# path (they belong to unf-potion, grinding, or tar paths).
FINISHED_EXCLUDE = (
    HERB_IDS
    | {VIAL_WATER_ID, PESTLE_ID, KNIFE_ID}
    | SPECIAL_BASE_IDS
    | {1939}    # swamp_tar — reserved for herb tar (H4)
)


# ══════════════════════════════════════════════════════════════
# Phase 3 addendum: Bastion + Battlemage (simple 2-input recipes
# using cadantine_blood_unf — NOT multi-input despite OpenRune
# listing them with 3 inputs; wiki confirms 2-input pattern)
# ══════════════════════════════════════════════════════════════
# These are appended to FINISHED_POTIONS and indexes at import time.
_BASTION_BATTLEMAGE = [
    FinishedPotion(             22443,   245,   22464, 22461,  80, 155.0),  # bastion
    FinishedPotion(             22443,  3138,   22452, 22449,  80, 155.0),  # battlemage
    # NOTE: bastion level=80 per Zenyte; battlemage level=80 per wiki
    # (OpenRune says 79 for battlemage — flagged for truing).
]
FINISHED_POTIONS.extend(_BASTION_BATTLEMAGE)
for _fp in _BASTION_BATTLEMAGE:
    FINISHED_BY_ITEM.setdefault(_fp.unf, []).append(_fp)
    FINISHED_BY_ITEM.setdefault(_fp.secondary, []).append(_fp)


# ══════════════════════════════════════════════════════════════
# Phase 4A: Complex Potions (multi-input, quantity inputs, or
#           dose-variant recipes that don't fit FinishedPotion)
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class ComplexPotion:
    """A potion with 3+ inputs or quantity-based inputs.

    inputs: tuple of (obj_id, quantity) pairs. All must be present
    and are consumed. The first input is the "primary" for trigger
    registration purposes.

    trigger_pairs: list of (a, b) pairs to register as held_u
    triggers. The handler checks all inputs at make time.
    """
    inputs: tuple       # ((obj_id, qty), (obj_id, qty), ...)
    product: int
    level: int
    xp: float
    trigger_pairs: tuple    # ((a, b), ...) for held_u registration


COMPLEX_POTIONS = [
    # ── Super combat (torstol + 3 × 4-dose super potions) ──────
    # Wiki: torstol(269) + super_attack4(2436) + super_str4(2440)
    #       + super_def4(2442) → super_combat4(12695)
    # Zenyte also supports torstolvial(111) as alternate primary.
    # OpenRune uses 3-dose supers → 3-dose product — wiki says
    # 4-dose; using wiki/Zenyte. FLAG: verify on live.
    ComplexPotion(
        inputs=((269, 1), (2436, 1), (2440, 1), (2442, 1)),
        product=12695, level=90, xp=150.0,
        trigger_pairs=((269, 2436), (269, 2440), (269, 2442)),
    ),
    # Alternate: torstolvial(111) instead of torstol
    ComplexPotion(
        inputs=((111, 1), (2436, 1), (2440, 1), (2442, 1)),
        product=12695, level=90, xp=150.0,
        trigger_pairs=((111, 2436), (111, 2440), (111, 2442)),
    ),

    # ── Super antifire (crushed dragon bones + antifire any dose) ─
    # Each dose makes the matching dose super antifire.
    ComplexPotion(
        inputs=((21975, 1), (2452, 1)),
        product=21978, level=92, xp=130.0,
        trigger_pairs=((21975, 2452),),
    ),
    ComplexPotion(
        inputs=((21975, 1), (2454, 1)),
        product=21981, level=92, xp=130.0,
        trigger_pairs=((21975, 2454),),
    ),
    ComplexPotion(
        inputs=((21975, 1), (2456, 1)),
        product=21984, level=92, xp=130.0,
        trigger_pairs=((21975, 2456),),
    ),
    ComplexPotion(
        inputs=((21975, 1), (2458, 1)),
        product=21987, level=92, xp=130.0,
        trigger_pairs=((21975, 2458),),
    ),

    # ── Forgotten brew (ancient brew 4 + 80 ancient essence) ────
    ComplexPotion(
        inputs=((26340, 1), (27616, 80)),
        product=27629, level=91, xp=145.0,
        trigger_pairs=((26340, 27616),),
    ),
]


# ══════════════════════════════════════════════════════════════
# Phase 4B: Herb Tar
# ══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class HerbTar:
    """Herb + 15 swamp tar (with pestle in inventory) → 15 tar.

    herb/product are obj ids. swamp_tar (1939) and pestle (233) are
    implicit — the handler checks and consumes swamp_tar × 15 and
    requires pestle without consuming it.
    """
    herb: int       # clean herb obj id
    product: int    # tar product obj id (×15 per make)
    level: int
    xp: float


HERB_TARS = [
    #                    herb  product  lvl   xp
    HerbTar(              249,  10142,  19,  30.0),   # guam → green tar
    HerbTar(              251,  10143,  31,  42.5),   # marrentill → orange tar
    HerbTar(              253,  10144,  39,  55.0),   # tarromin → red tar
    HerbTar(              255,  10145,  44,  72.5),   # harralander → black tar
    HerbTar(              259,  28837,  50,  84.0),   # irit → mountain tar
]

# Swamp tar obj id (used in handler, not consumed from this constant)
SWAMP_TAR_ID = 1939
TAR_QTY = 15            # consumes 15 swamp tar, produces 15 tar


# ══════════════════════════════════════════════════════════════
# Phase 5A: Stamina Potions (super energy + amylase → stamina)
# ══════════════════════════════════════════════════════════════
# Dose-variant: each dose of super energy + dose × amylase crystal
# → matching dose stamina potion. Level 77 for all, xp = 25.5 × dose.
# Zenyte/wiki: amylase count = dose. OpenRune says 5 for 4-dose —
# wiki says 4; using wiki.

_STAMINA_POTIONS = [
    #                       super_energy  amylase  qty  stamina  lvl  xp
    ComplexPotion(
        inputs=((3022, 1), (12640, 1)),
        product=12631, level=77, xp=25.5,
        trigger_pairs=((3022, 12640),),
    ),
    ComplexPotion(
        inputs=((3020, 1), (12640, 2)),
        product=12629, level=77, xp=51.0,
        trigger_pairs=((3020, 12640),),
    ),
    ComplexPotion(
        inputs=((3018, 1), (12640, 3)),
        product=12627, level=77, xp=76.5,
        trigger_pairs=((3018, 12640),),
    ),
    ComplexPotion(
        inputs=((3016, 1), (12640, 4)),
        product=12625, level=77, xp=102.0,
        trigger_pairs=((3016, 12640),),
    ),
]
COMPLEX_POTIONS.extend(_STAMINA_POTIONS)


# ══════════════════════════════════════════════════════════════
# Phase 5B: Guthix Balance (2-step, 4 doses each)
# ══════════════════════════════════════════════════════════════
# Step 1: restore_potion(dose) + garlic(1550) → unf_balance(dose)
# Step 2: unf_balance(dose) + silver_dust(7650) → guthix_balance(dose)
# All level 22, xp 25 per step.

_GUTHIX_BALANCE = [
    # Step 1: restore + garlic → unf balance
    FinishedPotion(             2430, 1550,  7652, -1, 22, 25.0),  # 4-dose
    FinishedPotion(              127, 1550,  7654, -1, 22, 25.0),  # 3-dose
    FinishedPotion(              129, 1550,  7656, -1, 22, 25.0),  # 2-dose
    FinishedPotion(              131, 1550,  7658, -1, 22, 25.0),  # 1-dose
    # Step 2: unf balance + silver dust → guthix balance
    FinishedPotion(             7652, 7650,  7660, -1, 22, 25.0),  # 4-dose
    FinishedPotion(             7654, 7650,  7662, -1, 22, 25.0),  # 3-dose
    FinishedPotion(             7656, 7650,  7664, -1, 22, 25.0),  # 2-dose
    FinishedPotion(             7658, 7650,  7666, -1, 22, 25.0),  # 1-dose
]
FINISHED_POTIONS.extend(_GUTHIX_BALANCE)
for _fp in _GUTHIX_BALANCE:
    FINISHED_BY_ITEM.setdefault(_fp.unf, []).append(_fp)
    FINISHED_BY_ITEM.setdefault(_fp.secondary, []).append(_fp)


# ══════════════════════════════════════════════════════════════
# Phase 5C: Sanfew Serum (3-step, 4 doses each)
# ══════════════════════════════════════════════════════════════
# Step 1: super_restore(dose) + unicorn_horn_dust(235) → mixture_s1(dose)
# Step 2: mixture_s1(dose)    + snake_weed(1526)       → mixture_s2(dose)
# Step 3: mixture_s2(dose)    + nail_beast_nail(10937)  → sanfew(dose)
# All level 65. Xp scales by dose and step (Zenyte values).

_SANFEW_SERUM = [
    # Step 1: super restore + unicorn horn dust → mixture step 1
    FinishedPotion(             3024,   235, 10909, -1, 65, 63.0),   # 4-dose
    FinishedPotion(             3026,   235, 10911, -1, 65, 52.5),   # 3-dose
    FinishedPotion(             3028,   235, 10913, -1, 65, 42.0),   # 2-dose
    FinishedPotion(             3030,   235, 10915, -1, 65, 31.5),   # 1-dose
    # Step 2: mixture step 1 + snake weed → mixture step 2
    FinishedPotion(            10909,  1526, 10917, -1, 65, 72.0),   # 4-dose
    FinishedPotion(            10911,  1526, 10919, -1, 65, 60.0),   # 3-dose
    FinishedPotion(            10913,  1526, 10921, -1, 65, 48.0),   # 2-dose
    FinishedPotion(            10915,  1526, 10923, -1, 65, 36.0),   # 1-dose
    # Step 3: mixture step 2 + nail beast nail → sanfew serum
    FinishedPotion(            10917, 10937, 10925, -1, 65, 192.0),  # 4-dose
    FinishedPotion(            10919, 10937, 10927, -1, 65, 160.0),  # 3-dose
    FinishedPotion(            10921, 10937, 10929, -1, 65, 128.0),  # 2-dose
    FinishedPotion(            10923, 10937, 10931, -1, 65, 96.0),   # 1-dose
]
FINISHED_POTIONS.extend(_SANFEW_SERUM)
for _fp in _SANFEW_SERUM:
    FINISHED_BY_ITEM.setdefault(_fp.unf, []).append(_fp)
    FINISHED_BY_ITEM.setdefault(_fp.secondary, []).append(_fp)


# ══════════════════════════════════════════════════════════════
# Phase 6A: Divine Potions (base potion + crystal dust × dose)
# ══════════════════════════════════════════════════════════════
# 8 types × 4 doses = 32 entries. Crystal dust = 23964.
# Xp: 5 per dose (OpenRune). Zenyte says 0.5 per dose — OpenRune
# uses integers; Zenyte's tiny decimals seem wrong vs wiki (which
# says "a small amount of Herblore experience"). Using OpenRune's
# 5/dose × dose_count = 5/10/15/20 xp pattern.
CRYSTAL_DUST_ID = 23964

def _divine(base_1, base_2, base_3, base_4,
            prod_1, prod_2, prod_3, prod_4, level):
    """Helper to generate 4 ComplexPotion entries for one divine type."""
    return [
        ComplexPotion(inputs=((base_1,1),(CRYSTAL_DUST_ID,1)), product=prod_1,
                      level=level, xp=5.0, trigger_pairs=((base_1, CRYSTAL_DUST_ID),)),
        ComplexPotion(inputs=((base_2,1),(CRYSTAL_DUST_ID,2)), product=prod_2,
                      level=level, xp=10.0, trigger_pairs=((base_2, CRYSTAL_DUST_ID),)),
        ComplexPotion(inputs=((base_3,1),(CRYSTAL_DUST_ID,3)), product=prod_3,
                      level=level, xp=15.0, trigger_pairs=((base_3, CRYSTAL_DUST_ID),)),
        ComplexPotion(inputs=((base_4,1),(CRYSTAL_DUST_ID,4)), product=prod_4,
                      level=level, xp=20.0, trigger_pairs=((base_4, CRYSTAL_DUST_ID),)),
    ]

_DIVINE_POTIONS = (
    # divine super attack (level 70)
    _divine(149, 147, 145, 2436, 23706, 23703, 23700, 23697, 70)
    # divine super strength (level 70)
    + _divine(161, 159, 157, 2440, 23718, 23715, 23712, 23709, 70)
    # divine super defence (level 70)
    + _divine(167, 165, 163, 2442, 23730, 23727, 23724, 23721, 70)
    # divine ranging (level 74)
    + _divine(173, 171, 169, 2444, 23742, 23739, 23736, 23733, 74)
    # divine magic (level 78)
    + _divine(3046, 3044, 3042, 3040, 23754, 23751, 23748, 23745, 78)
    # divine bastion (level 86)
    + _divine(22470, 22467, 22464, 22461, 24644, 24641, 24638, 24635, 86)
    # divine battlemage (level 86)
    + _divine(22458, 22455, 22452, 22449, 24632, 24629, 24626, 24623, 86)
    # divine super combat (level 97)
    + _divine(12701, 12699, 12697, 12695, 23694, 23691, 23688, 23685, 97)
)
COMPLEX_POTIONS.extend(_DIVINE_POTIONS)

# ── Extended anti-venom+ (1 dose variant for now) ──────────────
# anti-venom+(3)(12915) + zulrah_scale(12934) → extended_anti-venom+(3)(29827)
# Level 94, xp 160 (OpenRune). Only 3-dose recipe exists in OpenRune.
_EXT_ANTIVENOM = [
    ComplexPotion(
        inputs=((12915, 1), (12934, 1)),
        product=29827, level=94, xp=160.0,
        trigger_pairs=((12915, 12934),),
    ),
]
COMPLEX_POTIONS.extend(_EXT_ANTIVENOM)

# ── Anti-venom+ (torstol + anti-venom 4-dose) ─────────────────
# Zenyte ANTI_VENOM_PLUS_4: torstol(269) + antivenom4(12905) → antivenom+4(12913)
# Level 94, xp 125. torstol is in HERB_IDS but ComplexPotion trigger
# pairs bypass FINISHED_EXCLUDE, so (269, 12905) registers cleanly.
_ANTI_VENOM_PLUS = [
    ComplexPotion(
        inputs=((269, 1), (12905, 1)),
        product=12913, level=94, xp=125.0,
        trigger_pairs=((269, 12905),),
    ),
]
COMPLEX_POTIONS.extend(_ANTI_VENOM_PLUS)

# ── Anti-venom base (antidote++ 4-dose + 20 zulrah scales) ────
# Wiki: antidote++4(5952) + 20× snakeboss_scale(12934) → antivenom4(12905)
# Level 87, xp 120. Not in Zenyte or OpenRune herblore tables;
# wiki confirms herblore recipe.
_ANTI_VENOM_BASE = [
    ComplexPotion(
        inputs=((5952, 1), (12934, 20)),
        product=12905, level=87, xp=120.0,
        trigger_pairs=((5952, 12934),),
    ),
]
COMPLEX_POTIONS.extend(_ANTI_VENOM_BASE)

# ── Extended antifire (antifire 4-dose + 4 lava scale shards) ──
# Wiki: antifire4(2452) + 4× lava_shard(11994) → ext_antifire4(11951)
# Level 85, xp 110. Not in Zenyte or OpenRune.
_EXTENDED_ANTIFIRE = [
    ComplexPotion(
        inputs=((2452, 1), (11994, 4)),
        product=11951, level=85, xp=110.0,
        trigger_pairs=((2452, 11994),),
    ),
]
COMPLEX_POTIONS.extend(_EXTENDED_ANTIFIRE)

# ── Extended super antifire (super antifire 4 + 4 lava shards) ─
# Wiki: super_antifire4(21978) + 4× lava_shard(11994) → ext_super_antifire4(22209)
# Level 98, xp 160. Not in Zenyte or OpenRune.
# NOTE: product is 22209 (4dose4antidragon), NOT 22215 (2dose4antidragon).
_EXTENDED_SUPER_ANTIFIRE = [
    ComplexPotion(
        inputs=((21978, 1), (11994, 4)),
        product=22209, level=98, xp=160.0,
        trigger_pairs=((21978, 11994),),
    ),
]
COMPLEX_POTIONS.extend(_EXTENDED_SUPER_ANTIFIRE)


# ══════════════════════════════════════════════════════════════
# Phase 6B: Barbarian Mixes (2-dose potion + roe/caviar → mix)
# ══════════════════════════════════════════════════════════════
# 28 entries from Zenyte BarbarianMix.java. Low-level mixes
# (level ≤ 24) accept both roe (11324) and caviar (11326);
# higher mixes accept only caviar.
# Xp is per-mix, NOT per dose. All xp 0 in OpenRune; Zenyte has
# specific xp values — using Zenyte (wiki-faithful).
# Message on live: "You combine your potion with the fish eggs."

ROE_ID = 11324       # brut_roe
CAVIAR_ID = 11326    # brut_caviar

@dataclass(frozen=True)
class BarbarianMix:
    """2-dose potion + roe/caviar → barbarian mix.

    potion/ingredient/product are obj ids. All xp = 0 in OpenRune;
    Zenyte has per-mix xp. Using Zenyte values.
    """
    potion: int         # 2-dose potion obj id
    ingredient: int     # roe (11324) or caviar (11326)
    product: int
    level: int
    xp: float


# Level threshold: mixes with level ≤ 24 accept roe; all accept caviar.
# Attack mix is the only one that has BOTH roe and caviar producing the
# same product (level 4, both roe and caviar registered).
BARBARIAN_MIXES = [
    #                           potion  ingr    product  lvl  xp
    # Low-level (roe + caviar both accepted)
    BarbarianMix(                 123,  ROE_ID,  11429,   4,  8.0),   # attack (roe)
    BarbarianMix(                 123, CAVIAR_ID,11429,   4,  8.0),   # attack (caviar)
    BarbarianMix(                 177,  ROE_ID,  11433,   6, 12.0),   # antipoison
    BarbarianMix(                4846,  ROE_ID,  11437,   9, 14.0),   # relicym's balm
    BarbarianMix(                 117,  ROE_ID,  11443,  14, 17.0),   # strength
    BarbarianMix(                 129,  ROE_ID,  11449,  24, 21.0),   # restore
    # Caviar only (level > 24)
    BarbarianMix(                3012, CAVIAR_ID,11453,  29, 23.0),   # energy
    BarbarianMix(                 135, CAVIAR_ID,11457,  33, 25.0),   # defence
    BarbarianMix(                3036, CAVIAR_ID,11461,  37, 27.0),   # agility
    BarbarianMix(                9743, CAVIAR_ID,11445,  40, 28.0),   # combat
    BarbarianMix(                 141, CAVIAR_ID,11465,  42, 29.0),   # prayer
    BarbarianMix(                 147, CAVIAR_ID,11469,  47, 33.0),   # super attack
    BarbarianMix(                 183, CAVIAR_ID,11473,  51, 35.0),   # super antipoison
    BarbarianMix(                 153, CAVIAR_ID,11477,  53, 38.0),   # fishing
    BarbarianMix(                3020, CAVIAR_ID,11481,  56, 39.0),   # super energy
    BarbarianMix(               10002, CAVIAR_ID,11517,  58, 40.0),   # hunter
    BarbarianMix(                 159, CAVIAR_ID,11485,  59, 42.0),   # super strength
    BarbarianMix(                9023, CAVIAR_ID,11489,  61, 43.0),   # magic essence
    BarbarianMix(                3028, CAVIAR_ID,11493,  67, 48.0),   # super restore
    BarbarianMix(                 165, CAVIAR_ID,11497,  71, 50.0),   # super defence
    BarbarianMix(                5947, CAVIAR_ID,11501,  74, 52.0),   # antidote+
    BarbarianMix(                2456, CAVIAR_ID,11505,  75, 53.0),   # antifire
    BarbarianMix(                 171, CAVIAR_ID,11509,  80, 54.0),   # ranging
    BarbarianMix(                3044, CAVIAR_ID,11513,  83, 57.0),   # magic
    BarbarianMix(                 191, CAVIAR_ID,11521,  85, 58.0),   # zamorak
    BarbarianMix(               12629, CAVIAR_ID,12633,  86, 60.0),   # stamina
    BarbarianMix(               11955, CAVIAR_ID,11960,  91, 61.0),   # extended antifire
    BarbarianMix(               21984, CAVIAR_ID,21994,  98, 70.0),   # super antifire
    BarbarianMix(               22215, CAVIAR_ID,22221,  99, 78.0),   # ext super antifire
]
