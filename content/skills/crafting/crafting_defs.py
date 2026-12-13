"""
content/skills/crafting/crafting_defs.py — the Crafting tables.

PURE DATA. No logic, no engine imports. Same contract as
cooking_defs.py / mining_defs.py: reviewable against the source
table without reading any code.

Every obj id below was machine-checked against rev-239 osrs-dumps
(symbols/obj.sym + config/dump.obj). Non-obvious sym spellings:
    * crushed gem         -> crushed_gemstone (1633)
    * amethyst bolt tips  -> xbows_bolt_tips_amethyst (21338)
    * amethyst arrowheads -> amethyst_arrowheads (21350)
    * amethyst javelin hd -> amethyst_javelin_head (21352)
    * amethyst dart tip   -> amethyst_dart_tip (25853, NOT the
                             OpenRune ItemId constant 21338+offset)
    * glassblowing pipe   -> glassblowingpipe (1785)

Animation IDs verified against rev-239 seq.sym:
    883  human_potterywheel       890  gem opal
    884  human_glassblowing       891  gem jade
    885  gem dragonstone          892  gem red topaz
    886  gem diamond              896  spinning
    887  gem ruby                1249  human_leather_crafting
    888  gem sapphire            1317  potteryoven_quick
    889  gem emerald             2270  weaving
   2717  gem onyx               3243  jewellery
   6295  gem amethyst            7531  battlestaff attach
   7185  gem zenyte

Interface IDs verified against rev-239 component.sym:
    270  skill dialogue (shared, already in project)
    446  crafting_gold (gold jewellery)      cs2 6124/6125
      6  silver_crafting (silver jewellery)  cs2 1596/6125
    324  tanner

Varp 2224 = makexcrafting (gold/silver jewellery quantity).
"""

__all__ = [
    "GemDef", "GEMS",
    "AmuletStringDef", "AMULET_STRINGS",
    "BattlestaffDef", "BATTLESTAVES",
    "LIMESTONE_LEVEL", "LIMESTONE_MAX_SUCCESS_LEVEL",
    "LIMESTONE_BASE_SUCCESS", "LIMESTONE_MAX_SUCCESS",
    "LIMESTONE_ANIM",
    "CHISEL_ID", "CRUSHED_GEM_ID", "LIMESTONE_ID", "ROCK_ID",
    "LIMESTONE_BRICK_ID",

    "LeatherItemDef", "LEATHER_ITEMS", "LEATHER_ANIM",
    "LEATHER_CATEGORIES",
    "LeatherShieldDef", "LEATHER_SHIELDS",
    "GlassDef", "GLASS_ITEMS", "GLASSBLOWING_ANIM",
    "NEEDLE_ID", "THREAD_ID", "GLASSBLOWING_PIPE_ID",
    "STUDS_ID", "IMCANDO_HAMMER_ID", "HAMMER_ID",

    "GOLD_JEWELLERY", "SILVER_JEWELLERY", "JewelleryDef",
    "JEWELLERY_ANIM", "JEWELLERY_VARP",
    "GOLD_IFACE", "SILVER_IFACE",
    "CS2_CRAFTING_INIT", "CS2_SILVER_CRAFTING_INIT", "CS2_CRAFTING_CLOSE",
    "GOLD_BTN_MAKE1", "GOLD_BTN_MAKE5", "GOLD_BTN_MAKE10",
    "GOLD_BTN_MAKEX", "GOLD_BTN_MAKEALL",
    "SILVER_BTN_MAKE1", "SILVER_BTN_MAKE5", "SILVER_BTN_MAKE10",
    "SILVER_BTN_MAKEX", "SILVER_BTN_MAKEALL",
    "GOLD_BAR_ID", "SILVER_BAR_ID",

    "TAN_LEATHERS", "TanLeatherDef", "TANNING_IFACE",
    "TANNER_NPCS", "COINS_ID",
    "CRAFTING_GUILD_DOOR_ID", "CRAFTING_GUILD_LEVEL",
    "BROWN_APRON_ID",

    "SNELM_RECIPES", "SNELM_XP", "SNELM_LEVEL",
    "BROODOO_RECIPES", "BROODOO_XP", "BROODOO_LEVEL",
    "SNAKESKIN_ID", "NAIL_IDS",
]

from dataclasses import dataclass
from typing import Tuple

from api.config import refs

# ════════════════════════════════════════════════════════════════
# Common tool item IDs (verified rev-239 obj.sym)
# ════════════════════════════════════════════════════════════════
CHISEL_ID       = 1755   # chisel
NEEDLE_ID       = 1733   # needle
THREAD_ID       = 1734   # thread
GLASSBLOWING_PIPE_ID = 1785  # glassblowingpipe
BALL_OF_WOOL_ID = 1759   # ball_of_wool
MAGIC_STRING_ID = 6038   # (not in obj.sym by id, confirmed dump.obj)
BATTLESTAFF_ID  = 1391   # battlestaff
MOLTEN_GLASS_ID = 1775   # molten_glass
SILVER_BAR_ID   = 2355   # silver_bar
GOLD_BAR_ID     = 2357   # gold_bar
SOFT_CLAY_ID    = 1761   # soft_clay
CRUSHED_GEM_ID  = 1633   # crushed_gemstone

# Limestone brick crafting
LIMESTONE_ID       = 3211   # limestone
LIMESTONE_BRICK_ID = 3420   # limestone_brick — verified dump.obj
ROCK_ID            = 968    # rock (sym: rock, verified rev-239 dump.obj)

# ════════════════════════════════════════════════════════════════
# GEM CUTTING
# ════════════════════════════════════════════════════════════════
# Semi-precious gems (opal, jade, red topaz) can shatter into a
# crushed gem.  The crush formula (from OpenRune GemCuttingCrafting):
#     base = (5 / 833) * crafting_level
#     req  = 0.5 - (requirement * 0.0093)
#     success if random() < base + req
# On crush: 3.8 xp + crushed_gemstone (1633).
#
# Amethyst is special: one uncut → multi-product menu (bolt tips,
# arrowheads, javelin heads, dart tips) at staggered levels.
# Each amethyst product requires level = 83 + (2 * slot_index).

CRUSH_XP = 3.8


@dataclass(frozen=True)
class GemDef:
    """One gem-cutting entry.

    uncut:     sym name of the uncut gem
    products:  tuple of (sym_name, count) — single for normal gems,
               multi for amethyst
    level:     crafting requirement (amethyst uses base; +2 per slot)
    xp:        xp per successful cut
    anim:      animation id
    crushable: True for opal/jade/red topaz (semi-precious)
    """
    uncut: str
    products: Tuple[Tuple[str, int], ...]
    level: int
    xp: float
    anim: int
    crushable: bool = False


GEMS = (
    GemDef("uncut_opal",      (("opal", 1),),                  1,  15.0,   890, crushable=True),
    GemDef("uncut_jade",      (("jade", 1),),                 13,  20.0,   891, crushable=True),
    GemDef("uncut_red_topaz", (("red_topaz", 1),),            16,  25.0,   892, crushable=True),
    GemDef("uncut_sapphire",  (("sapphire", 1),),             20,  50.0,   888),
    GemDef("uncut_emerald",   (("emerald", 1),),              27,  67.5,   889),
    GemDef("uncut_ruby",      (("ruby", 1),),                 34,  85.0,   887),
    GemDef("uncut_diamond",   (("diamond", 1),),              43, 107.5,   886),
    GemDef("uncut_dragonstone", (("dragonstone", 1),),        55, 137.5,   885),
    GemDef("uncut_onyx",      (("onyx", 1),),                 67, 167.5,  2717),
    # Amethyst: multi-product, levels 83/85/87/89.  Qty from OpenRune.
    # Sym is just "amethyst" in dump.obj (21347), NOT "uncut_amethyst".
    # Not in obj.sym at all — use raw id.
    GemDef(21347,  (
        ("xbows_bolt_tips_amethyst", 15),   # 21338  lv 83
        ("amethyst_arrowheads", 15),         # 21350  lv 85
        ("amethyst_javelin_head", 5),        # 21352  lv 87
        ("amethyst_dart_tip", 8),            # 25853  lv 89
    ), 83, 60.0, 6295),
    GemDef("uncut_zenyte",    (("zenyte", 1),),               89, 200.0,  7185),
)


# ════════════════════════════════════════════════════════════════
# AMULET STRINGING
# ════════════════════════════════════════════════════════════════
# Use ball_of_wool (or magic_string for pre-nature) on an unstrung
# amulet.  Instant, 4 xp, no animation.
#
# OpenRune's AmuletStringingData.  The string_sym is "ball_of_wool"
# for everything except PRE_NATURE_AMULET which uses "magic_string"
# (sym: 6038). FLAG: The rev-239 sym for 6038 is not in obj.sym but
# IS in dump.obj as an unnamed entry. The item is "Magic string"
# in-game; using the raw id directly.

AMULET_STRING_XP = 4.0


@dataclass(frozen=True)
class AmuletStringDef:
    """One amulet-stringing entry.

    unstrung:  sym name of the unstrung amulet
    product:   sym name of the strung amulet
    string_id: item id of the string (1759 wool, 6038 magic)
    """
    unstrung: str
    product: str
    string_id: int


AMULET_STRINGS = (
    # Raw IDs used where no obj.sym entry exists (most classic
    # amulets only have dump.obj names, not sym entries).
    # Verified against rev-239 dump.obj for every id.
    AmuletStringDef(1714, 1718, BALL_OF_WOOL_ID),  # nostringstar -> blessedstar (holy symbol)
    AmuletStringDef(1720, 1722, BALL_OF_WOOL_ID),  # nostringsnake -> stringsnake (strung unholy emblem)
    AmuletStringDef(1673, 1692, BALL_OF_WOOL_ID),  # unstrung_gold_amulet -> strung_gold_amulet
    AmuletStringDef(1675, 1694, BALL_OF_WOOL_ID),  # unstrung_sapphire_amulet -> strung_sapphire_amulet
    AmuletStringDef(1677, 6041, MAGIC_STRING_ID),  # unstrung_emerald_amulet -> magic_strung (pre-nature)
    AmuletStringDef(1677, 1696, BALL_OF_WOOL_ID),  # unstrung_emerald_amulet -> strung_emerald_amulet
    AmuletStringDef(1679, 1698, BALL_OF_WOOL_ID),  # unstrung_ruby_amulet -> strung_ruby_amulet
    AmuletStringDef(1681, 1700, BALL_OF_WOOL_ID),  # unstrung_diamond_amulet -> strung_diamond_amulet
    AmuletStringDef(1683, 1702, BALL_OF_WOOL_ID),  # unstrung_dragonstone_amulet -> strung_dragonstone_amulet
    AmuletStringDef(6579, 6581, BALL_OF_WOOL_ID),  # unstrung_onyx_amulet -> strung_onyx_amulet
    AmuletStringDef(19501, 19541, BALL_OF_WOOL_ID), # unstrung_zenyte_amulet -> zenyte_amulet
    AmuletStringDef(21099, 21108, BALL_OF_WOOL_ID), # unstrung_opal_amulet -> strung_opal_amulet
    AmuletStringDef(21102, 21111, BALL_OF_WOOL_ID), # unstrung_jade_amulet -> strung_jade_amulet
    AmuletStringDef(21105, 21114, BALL_OF_WOOL_ID), # unstrung_topaz_amulet -> strung_topaz_amulet
)
# NOTE: unstrung_emerald_amulet (1677) appears TWICE — once for
# pre_nature_amulet (magic_string 6038) and once for emerald_amulet
# (ball_of_wool 1759).  The plugin resolves by checking which string
# the player used: magic_string -> pre-nature; wool -> normal.


# ════════════════════════════════════════════════════════════════
# BATTLESTAFF ATTACHING
# ════════════════════════════════════════════════════════════════
# Use an elemental orb on a battlestaff.  3-tick production loop,
# anim 7531, per-staff spotanim.

BATTLESTAFF_ANIM = 7531


@dataclass(frozen=True)
class BattlestaffDef:
    """One battlestaff-attaching entry.

    orb:     sym name of the elemental orb
    product: sym name of the completed battlestaff
    level:   crafting requirement
    xp:      xp per craft
    gfx:     spotanim id shown on craft
    """
    orb: str
    product: str
    level: int
    xp: float
    gfx: int


BATTLESTAVES = (
    BattlestaffDef("water_orb",  "water_battlestaff",  54, 100.0,  1370),
    BattlestaffDef("earth_orb",  "earth_battlestaff",  58, 112.5,  1371),
    BattlestaffDef("fire_orb",   "fire_battlestaff",   62, 125.0,  1372),
    BattlestaffDef("air_orb",    "air_battlestaff",    66, 137.5,   306),
)


# ════════════════════════════════════════════════════════════════
# LIMESTONE BRICK
# ════════════════════════════════════════════════════════════════
# Use chisel on limestone.  Instant, success roll per level.
# From OpenRune LimestoneBrickCrafting.java:
#   base_success = 0.75
#   max_success  = 1.0
#   spread / 40 levels → per_level = 0.00625
#   success_prob = 0.75 + (level × 0.00625)
#   success: 6 xp + limestone brick
#   failure: 1.5 xp + rock

LIMESTONE_LEVEL           = 12
LIMESTONE_MAX_SUCCESS_LEVEL = 40
LIMESTONE_BASE_SUCCESS    = 0.75
LIMESTONE_MAX_SUCCESS     = 1.0
LIMESTONE_SUCCESS_XP      = 6.0
LIMESTONE_FAIL_XP         = 1.5
LIMESTONE_ANIM            = 1309    # OpenRune's Animation(1309)

# ════════════════════════════════════════════════════════════════
# SNELM CRAFTING
# ════════════════════════════════════════════════════════════════
# chisel (1755) + snail shell → snelm. Instant, no production tick.
# Level 15 Crafting, 32.5 XP.  9 recipes (5 round + 4 pointed).
# No quest gate — shells only drop in Mort Myre, but the craft itself
# is unrestricted.
# IDs verified rev-239 obj.sym.

SNELM_LEVEL = 15
SNELM_XP    = 32.5

# (shell_id, snelm_id)
SNELM_RECIPES = (
    (3345, 3327),  # shellround_swamp       → snelm_round_swamp
    (3347, 3329),  # shellround_red+black   → snelm_round_red+black
    (3349, 3331),  # shellround_yellow      → snelm_round_yellow
    (3351, 3333),  # shellround_blue        → snelm_round_blue
    (3353, 3335),  # shellround_orange      → snelm_round_orange
    (3355, 3337),  # shellpoint_swamp       → snelm_point_swamp
    (3357, 3339),  # shellpoint_red+black   → snelm_point_red+black
    (3359, 3341),  # shellpoint_yellow      → snelm_point_yellow
    (3361, 3343),  # shellpoint_blue        → snelm_point_blue
)

# ════════════════════════════════════════════════════════════════
# BROODOO SHIELD CRAFTING
# ════════════════════════════════════════════════════════════════
# hammer (2347) + tribal mask (held_u). Instant.
# Also consumes 2× snakeskin (6289) + 8× nails (any type).
# Level 35 Crafting, 100 XP.  3 recipes (poison/disease/combat).
# Product is the fully-charged (10) variant.
# IDs verified rev-239 obj.sym + OSRS Wiki.

BROODOO_LEVEL = 35
BROODOO_XP    = 100.0

SNAKESKIN_ID = 6289  # village_snake_skin (tanned snakeskin)

NAIL_IDS = (4819, 4820, 4821, 4822, 4823, 4824)
#           bronze  iron   black  mithril adamant rune

# (mask_id, shield_id)
BROODOO_RECIPES = (
    (6335, 6215),  # broodoomask_poison  → broodoo_poisonshield_10
    (6337, 6237),  # broodoomask_disease → broodoo_diseaseshield_10
    (6339, 6259),  # broodoomask_combat  → broodoo_combatshield_10
)

# ════════════════════════════════════════════════════════════════
# LEATHER CRAFTING
# ════════════════════════════════════════════════════════════════
# 12 categories, each with 1–7 products. Categories are identified
# by which material item was used with the needle (or chisel for
# cat 10, studs for cat 2, imcando hammer for cat 3).
#
# Thread consumption: 1-in-6 chance per craft (random(5)==0).
# Thread + needle required for cats 0,1,4–9,11.
# Cat 2 (studded) requires studs (2370) instead of thread.
# Cat 3 (spiked) requires imcando hammer (10113) instead.
# Cat 10 (kebbit) uses chisel (1755), no thread/needle.
#
# Production cadence: 4-tick (anim at tick 0, product at tick 3).
#
# From OpenRune CraftingDefinitions.java: PRODUCTS/MATERIALS/LEVELS/
# EXPERIENCE parallel arrays. Every id verified rev-239 dump.obj.

LEATHER_ANIM = 1249     # human_leather_crafting (seq.sym ✓)
STUDS_ID     = 2370     # studs (dump.obj: studs ✓)
IMCANDO_HAMMER_ID = 10113  # huntingbeast_claws (dump.obj ✓)
HAMMER_ID    = 2347     # hammer (dump.obj ✓)


@dataclass(frozen=True)
class LeatherItemDef:
    """One leather-crafting product within a category.

    product:    obj id of the crafted item
    material:   obj id of the material consumed
    mat_count:  how many of that material per craft
    level:      crafting requirement
    xp:         xp per craft
    """
    product: int
    material: int
    mat_count: int
    level: int
    xp: float


# ── Category definitions ────────────────────────────────────────
# Each category is a tuple of LeatherItemDefs sharing the same
# material type.  The trigger material id (what the player uses
# with the needle) determines the category.
#
# trigger_id:  the item the player uses on the needle/tool to start
# tool:        "needle" | "chisel" | "studs" | "imcando"
# extra_id:    extra tool required (2370 studs, 10113 imcando) or None

@dataclass(frozen=True)
class _LeatherCat:
    """Category metadata for the leather menu router."""
    trigger_id: int          # the material item id
    tool: str                # "needle", "chisel", "studs", "imcando"
    extra_id: int = 0        # extra required tool (studs/imcando), 0=none
    uses_thread: bool = True # whether thread is consumed (1-in-6)


# All 12 categories as (category_meta, items_tuple) pairs.
# The items are in the order OpenRune shows them in the skill menu.

LEATHER_ITEMS = (
    # ── Cat 0: Soft leather (needle + leather 1741) ─────────────
    (
        LeatherItemDef(1059, 1741, 1,  1, 13.8),   # leather gloves
        LeatherItemDef(1061, 1741, 1,  7, 16.25),  # leather boots
        LeatherItemDef(1167, 1741, 1,  9, 18.5),   # leather cowl
        LeatherItemDef(1063, 1741, 1, 11, 22.0),   # leather vambraces
        LeatherItemDef(1129, 1741, 1, 14, 25.0),   # leather body
        LeatherItemDef(1095, 1741, 1, 18, 27.0),   # leather chaps
        LeatherItemDef(1169, 1741, 1, 38, 37.0),   # coif
    ),
    # ── Cat 1: Hard leather (needle + hard leather 1743) ────────
    (
        LeatherItemDef(1131, 1743, 1, 28, 35.0),   # hardleather body
    ),
    # ── Cat 2: Studded (studs 2370 + leather body/chaps) ────────
    # NOT needle — uses studs. No thread consumed.
    (
        LeatherItemDef(1133, 1129, 1, 41, 40.0),   # studded body (from leather body)
        LeatherItemDef(1097, 1095, 1, 44, 42.0),   # studded chaps (from leather chaps)
    ),
    # ── Cat 3: Spiked vambraces (imcando 10113 + vambraces) ────
    # NOT needle — uses imcando hammer (huntingbeast claws). No thread.
    (
        LeatherItemDef(10077, 1063, 1, 32, 6.0),   # spiked vambraces
        LeatherItemDef(10079, 1065, 1, 32, 6.0),   # green spiked vambs
        LeatherItemDef(10081, 2487, 1, 32, 6.0),   # blue spiked vambs
        LeatherItemDef(10083, 2489, 1, 32, 6.0),   # red spiked vambs
        LeatherItemDef(10085, 2491, 1, 32, 6.0),   # black spiked vambs
    ),
    # ── Cat 4: Green d'hide (needle + green d'hide leather 1745) ─
    (
        LeatherItemDef(1065, 1745, 1, 57,  62.0),  # green d'hide vambs
        LeatherItemDef(1099, 1745, 2, 60, 124.0),  # green d'hide chaps
        LeatherItemDef(1135, 1745, 3, 63, 186.0),  # green d'hide body
    ),
    # ── Cat 5: Blue d'hide (needle + blue d'hide leather 2505) ──
    (
        LeatherItemDef(2487, 2505, 1, 66,  70.0),  # blue d'hide vambs
        LeatherItemDef(2493, 2505, 2, 68, 140.0),  # blue d'hide chaps
        LeatherItemDef(2499, 2505, 3, 71, 210.0),  # blue d'hide body
    ),
    # ── Cat 6: Red d'hide (needle + red d'hide leather 2507) ────
    (
        LeatherItemDef(2489, 2507, 1, 73,  78.0),  # red d'hide vambs
        LeatherItemDef(2495, 2507, 2, 75, 156.0),  # red d'hide chaps
        LeatherItemDef(2501, 2507, 3, 77, 234.0),  # red d'hide body
    ),
    # ── Cat 7: Black d'hide (needle + black d'hide leather 2509) ─
    (
        LeatherItemDef(2491, 2509, 1, 79,  86.0),  # black d'hide vambs
        LeatherItemDef(2497, 2509, 2, 82, 172.0),  # black d'hide chaps
        LeatherItemDef(2503, 2509, 3, 84, 258.0),  # black d'hide body
    ),
    # ── Cat 8: Snakeskin (needle + snakeskin 6289) ──────────────
    (
        LeatherItemDef(6328, 6289,  6, 45, 30.0),  # snakeskin boots
        LeatherItemDef(6330, 6289,  8, 47, 35.0),  # snakeskin vambs
        LeatherItemDef(6326, 6289,  5, 48, 45.0),  # snakeskin bandana
        LeatherItemDef(6324, 6289, 12, 51, 50.0),  # snakeskin chaps
        LeatherItemDef(6322, 6289, 15, 53, 55.0),  # snakeskin body
    ),
    # ── Cat 9: Yak-hide (needle + cured yak-hide 10820) ─────────
    (
        LeatherItemDef(10824, 10820, 1, 43, 32.0),  # yak-hide legs
        LeatherItemDef(10822, 10820, 2, 46, 32.0),  # yak-hide body
    ),
    # ── Cat 10: Kebbit (chisel + kebbit claws/teeth) ────────────
    # NOT needle — uses chisel. No thread consumed.
    (
        LeatherItemDef(7539, 7538, 1, 15, 32.5),   # crab helmet (claws)
        LeatherItemDef(7537, 7536, 1, 15, 32.5),   # crab gauntlets (teeth)
    ),
    # ── Cat 11: Xerician (needle + xerician fabric 13383) ───────
    (
        LeatherItemDef(13385, 13383, 3, 14,  66.0),  # xerician hat
        LeatherItemDef(13389, 13383, 4, 17,  88.0),  # xerician robe
        LeatherItemDef(13387, 13383, 5, 22, 110.0),  # xerician top
    ),
)

# Category metadata — parallel to LEATHER_ITEMS, indexed by category.
LEATHER_CATEGORIES = (
    _LeatherCat(1741, "needle"),               # 0: soft leather
    _LeatherCat(1743, "needle"),               # 1: hard leather
    _LeatherCat(2370, "studs",  extra_id=2370, uses_thread=False),  # 2: studded
    _LeatherCat(10113, "imcando", extra_id=10113, uses_thread=False),  # 3: spiked
    _LeatherCat(1745, "needle"),               # 4: green d'hide
    _LeatherCat(2505, "needle"),               # 5: blue d'hide
    _LeatherCat(2507, "needle"),               # 6: red d'hide
    _LeatherCat(2509, "needle"),               # 7: black d'hide
    _LeatherCat(6289, "needle"),               # 8: snakeskin
    _LeatherCat(10820, "needle"),              # 9: yak-hide
    _LeatherCat(1755, "chisel", uses_thread=False),  # 10: kebbit
    _LeatherCat(13383, "needle"),              # 11: xerician
)


# ════════════════════════════════════════════════════════════════
# LEATHER SHIELDS
# ════════════════════════════════════════════════════════════════
# Use a shield frame (wooden) on a d'hide/leather with a hammer.
# Each entry requires: frame + leather(×2) + nails(×15).
# Production cadence: 4-tick (anim at 0, product at 3).
# From OpenRune LeatherShieldData enum.

@dataclass(frozen=True)
class LeatherShieldDef:
    """One leather shield entry.

    product:    obj id of the crafted shield
    frame:      obj id of the wooden shield frame
    leather:    obj id of the leather/d'hide (×2 per craft)
    nails:      obj id of the required nails (×15 per craft)
    level:      crafting requirement
    xp:         xp per craft
    anim:       crafting animation
    """
    product: int
    frame: int
    leather: int
    nails: int
    level: int
    xp: float
    anim: int


LEATHER_SHIELDS = (
    LeatherShieldDef(22269, 22251, 1743,  4819, 41,  70.0, 7386),  # hard leather shield
    LeatherShieldDef(22272, 22254, 6289,  4820, 56, 100.0, 7387),  # snakeskin shield
    LeatherShieldDef(22275, 22257, 1745,  1539, 62, 124.0, 7387),  # green d'hide shield
    LeatherShieldDef(22278, 22260, 2505,  4822, 69, 140.0, 7387),  # blue d'hide shield
    LeatherShieldDef(22281, 22263, 2507,  4823, 76, 156.0, 7387),  # red d'hide shield
    LeatherShieldDef(22284, 22266, 2509,  4824, 83, 172.0, 7387),  # black d'hide shield
)


# ════════════════════════════════════════════════════════════════
# S2: GLASSBLOWING
# ════════════════════════════════════════════════════════════════
# Use glassblowing pipe (1785) on molten glass (1775).
# Opens skillmulti menu with 8 products.
# Production cadence: 3-tick.
# From OpenRune GlassBlowingData enum.

GLASSBLOWING_ANIM = 884     # human_glassblowing (seq.sym ✓)


@dataclass(frozen=True)
class GlassDef:
    """One glassblowing product.

    product:  obj id of the crafted item
    level:    crafting requirement
    xp:       xp per craft
    """
    product: int
    level: int
    xp: float


GLASS_ITEMS = (
    GlassDef(1919,  1, 17.5),   # beer glass
    GlassDef(4527,  4, 19.0),   # candle lantern
    GlassDef(4525, 12, 25.0),   # oil lamp
    GlassDef( 229, 33, 35.0),   # vial
    GlassDef(6667, 42, 42.5),   # fishbowl
    GlassDef( 567, 46, 52.5),   # unpowered orb
    GlassDef(4542, 49, 55.0),   # lantern lens
    GlassDef(10980, 87, 70.0),  # light orb
)


# ════════════════════════════════════════════════════════════════
# POTTERY SHAPING
# ════════════════════════════════════════════════════════════════
# op1 "Use" on Potter's Wheel → skillmulti menu (5 products).
# Consumes soft clay (1761). Cadence: 5-tick (anim 0, product tick 4).

POTTERY_WHEEL_ANIM = 883    # human_potterywheel

@dataclass(frozen=True)
class PotteryShapeDef:
    product: int    # unfired item
    level: int
    xp: float

POTTERY_SHAPES = (
    PotteryShapeDef(1787,  1,  6.3),   # unfired pot
    PotteryShapeDef(1789,  7, 15.0),   # unfired pie dish
    PotteryShapeDef(1791,  8, 18.0),   # unfired bowl
    PotteryShapeDef(5352, 19, 20.0),   # unfired plant pot
    PotteryShapeDef(4438, 25, 40.0),   # unfired pot lid
)

SOFT_CLAY_ID = 1761

# Potter's wheel loc IDs (rev-239 loc.sym, filtered to op1=Use + name)
POTTERS_WHEELS = (4310, 14887, 20375, 39395, 40733, 50732, 58653)

# ════════════════════════════════════════════════════════════════
# POTTERY FIRING
# ════════════════════════════════════════════════════════════════
# loc_u: unfired item on Pottery Oven → skillmulti menu.
# Cadence: 6-tick (anim 0, product tick 5).

POTTERY_OVEN_ANIM = 1317    # potteryoven_quick

@dataclass(frozen=True)
class PotteryFireDef:
    product: int     # fired item
    material: int    # unfired item
    level: int
    xp: float

POTTERY_FIRES = (
    PotteryFireDef(1931, 1787,  1,  6.3),   # pot
    PotteryFireDef(2313, 1789,  7, 10.0),   # pie dish
    PotteryFireDef(1923, 1791,  8, 15.0),   # bowl
    PotteryFireDef(5350, 5352, 19, 17.5),   # plant pot
    PotteryFireDef(4440, 4438, 25, 37.5),   # pot lid
)

# Pottery oven loc IDs (rev-239, op1=Fire)
POTTERY_OVENS = (4308, 11601, 14888, 39396, 58655)

# ════════════════════════════════════════════════════════════════
# SPINNING
# ════════════════════════════════════════════════════════════════
# op2 "Spin" on Spinning Wheel OR loc_u (fibre on wheel).
# Cadence: 5-tick (return 4 in processWithDelay = 5 total).
# Anim 896 (player) + anim 466 on the spinning wheel object.

SPINNING_PLAYER_ANIM = 896
SPINNING_WHEEL_OBJ_ANIM = 466

@dataclass(frozen=True)
class SpinDef:
    product: int
    materials: tuple    # tuple of material obj ids (crossbow has multiples)
    level: int
    xp: float

SPIN_ITEMS = (
    SpinDef(1759, (1737,),                       1,  2.5),  # ball of wool (from wool)
    SpinDef(1777, (1779,),                      10, 15.0),  # bow string (from flax)
    SpinDef(9438, (9436, 6043, 6045, 6047, 6049, 6051), 10, 15.0),  # crossbow string
    SpinDef(6038, (6051,),                      19, 30.0),  # magic string (from magic roots)
    SpinDef( 954, (10814,),                     30, 25.0),  # rope (from yak hair)
)

# Spinning wheel loc IDs (rev-239, op2=Spin)
SPINNING_WHEELS = (4309, 8748, 14889, 20365, 21304, 25824, 26143,
                   30934, 40734, 40735, 55330, 56964, 58649)

# ════════════════════════════════════════════════════════════════
# WEAVING
# ════════════════════════════════════════════════════════════════
# op2 "Weave" on Loom OR loc_u (material on loom).
# Cadence: 3-tick (msg at 0, product at 2).

WEAVING_ANIM = 2270

@dataclass(frozen=True)
class WeaveDef:
    product: int
    material: int
    mat_count: int
    level: int
    xp: float

WEAVE_ITEMS = (
    WeaveDef(5376, 5933, 6, 36, 56.0),  # basket (6 willow branches)
    WeaveDef(5418, 5931, 4, 21, 38.0),  # empty sack (4 jute fibres)
    WeaveDef(21652, 5931, 2, 26, 55.0), # drift net (2 jute fibres)
    WeaveDef(3224, 1759, 4, 10, 12.0),  # strip of cloth (4 balls of wool)
)

# Loom loc IDs (rev-239, op2=Weave)
LOOMS = (787, 8717, 30936, 58651)

# ════════════════════════════════════════════════════════════════
# MOLTEN GLASS
# ════════════════════════════════════════════════════════════════
# loc_u: soda ash (1781) or bucket of sand (1783) on Furnace.
# OR furnace op1 when player has both.
# Cadence: 2-tick (processWithDelay returns 1).
# Anim: Animation.SMITH (OpenRune's smelting anim).

MOLTEN_GLASS_XP = 20.0
SODA_ASH_ID     = 1781
BUCKET_OF_SAND_ID = 1783

# Furnace loc IDs — aligned with smithing_defs.FURNACES (rev-239
# loc.sym, all locs carrying op2=Smelt or op1=Use with name Furnace/
# Lava forge).  Decorative glow variants (4305, 6190) removed.
FURNACES = (
    2030,   # furnace
    4304,   # viking_furnace
    6189,   # dwarf_keldagrim_furnace
    11010,  # enakh_new_furnace_lit (Nardah)
    11978,  # tzhaar_forge
    12100,  # fairy_furnace (Zanaris)
    12655,  # swan_furnace
    12809,  # burgh_furnace_fired
    16469,  # varrock_diary_furnace (Edgeville)
    16657,  # ahoy_new_furnace (Port Phasmatys)
    24009,  # fai_falador_furnace
    26300,  # wilderness_resource_furnace
    28565,  # lovakengj_furnace_01
    34342,  # brimstone_furnace (Mount Karuulm)
    36555,  # prif_furnace
    39241,  # darkm_furnace
    47927,  # furnace_lassar01_default01_shadow
    48171,  # furnace_lassar01_default01
    50698,  # furnace3
    51509,  # cam_torum_furnace
    58661,  # amenity_furnace_built
)

# ════════════════════════════════════════════════════════════════
# SODA ASH
# ════════════════════════════════════════════════════════════════
# loc_u: seaweed (401) on Range/Fire → skillmulti "how many" menu.
# Cadence: 2-tick. No xp — just transforms seaweed to soda ash.
# Anim: range uses STOVE anim, fire uses FIRE anim (same as cooking).
# We re-use the cooking surface table for range/fire IDs.

SEAWEED_ID = 401
# No xp from OpenRune's SodaAshCrafting — just a transform.


# ════════════════════════════════════════════════════════════════
# S4: JEWELLERY CRAFTING
# ════════════════════════════════════════════════════════════════
# Gold bar on furnace → interface 446 (crafting_gold)
# Silver bar on furnace → interface 6 (silver_crafting)
# Both share varp 2224 (makexcrafting) for quantity.
# cs2: 6124 (crafting_init), 1596 (silver_crafting_init), 6125 (crafting_close)
# Cadence: 3-tick (anim at 0, product at 2). Anim 3243.
#
# The interface split:
#   Gold (446): entries with no slotId (-1 in OpenRune) → componentId
#               is a child of interface 446
#   Silver (6): entries with slotId >= 0 → componentId is a child of
#               interface 6
#
# From OpenRune CraftingDefinitions.JewelleryData enum.

JEWELLERY_ANIM = 3243
JEWELLERY_VARP = refs.varps.makexcrafting     # makexcrafting
GOLD_IFACE     = refs.interfaces.crafting_gold      # crafting_gold
SILVER_IFACE   = refs.interfaces.silver_crafting        # silver_crafting
CS2_CRAFTING_INIT       = refs.client_scripts.crafting_init   # sets %crafting_listening = 1
CS2_SILVER_CRAFTING_INIT = refs.client_scripts.silver_crafting_init  # sets %crafting_listening = 1
CS2_CRAFTING_CLOSE      = refs.client_scripts.crafting_close   # clears %crafting_listening = 0

# Gold interface quantity buttons (446:child)
GOLD_BTN_MAKE1  = refs.components.crafting_gold_make_1.child
GOLD_BTN_MAKE5  = refs.components.crafting_gold_make_5.child
GOLD_BTN_MAKE10 = refs.components.crafting_gold_make_10.child
GOLD_BTN_MAKEX  = refs.components.crafting_gold_make_x.child
GOLD_BTN_MAKEALL = refs.components.crafting_gold_make_all.child

# Silver interface quantity buttons (6:child)
SILVER_BTN_MAKE1  = refs.components.silver_crafting_make_1.child
SILVER_BTN_MAKE5  = refs.components.silver_crafting_make_5.child
SILVER_BTN_MAKE10 = refs.components.silver_crafting_make_10.child
SILVER_BTN_MAKEX  = refs.components.silver_crafting_make_x.child
SILVER_BTN_MAKEALL = refs.components.silver_crafting_make_all.child


@dataclass(frozen=True)
class JewelleryDef:
    """One jewellery entry.

    product:      obj id of the crafted item
    product_qty:  how many products per craft (10 for silver bolts, else 1)
    materials:    tuple of (obj_id, count) — the bar + optional gem
    level:        crafting requirement
    xp:           xp per craft
    component_id: child id in the interface (446 or 6)
    interface:    446 (gold) or 6 (silver)
    mould_id:     required mould item id (NOT consumed)
    """
    product: int
    product_qty: int
    materials: tuple   # ((obj_id, count), ...)
    level: int
    xp: float
    component_id: int
    interface: int
    mould_id: int


# ── Gold jewellery (interface 446) ──────────────────────────────
GOLD_JEWELLERY = (
    # Gold only
    JewelleryDef(1635,  1, ((2357,1),),             5,  15.0,  8, 446, 1592),  # gold ring
    JewelleryDef(1654,  1, ((2357,1),),             6,  20.0, 23, 446, 1597),  # gold necklace
    JewelleryDef(11069, 1, ((2357,1),),             7,  25.0, 50, 446, 11065), # gold bracelet
    JewelleryDef(1673,  1, ((2357,1),),             8,  30.0, 37, 446, 1595),  # gold amulet (u)
    # Sapphire
    JewelleryDef(1637,  1, ((1607,1),(2357,1)),    20,  40.0,  9, 446, 1592),  # sapphire ring
    JewelleryDef(1656,  1, ((1607,1),(2357,1)),    22,  55.0, 24, 446, 1597),  # sapphire necklace
    JewelleryDef(11071, 1, ((1607,1),(2357,1)),    23,  60.0, 52, 446, 11065), # sapphire bracelet
    JewelleryDef(1675,  1, ((1607,1),(2357,1)),    24,  65.0, 38, 446, 1595),  # sapphire amulet (u)
    # Emerald
    JewelleryDef(1639,  1, ((1605,1),(2357,1)),    27,  55.0, 10, 446, 1592),  # emerald ring
    JewelleryDef(1658,  1, ((1605,1),(2357,1)),    29,  60.0, 25, 446, 1597),  # emerald necklace
    JewelleryDef(11076, 1, ((1605,1),(2357,1)),    30,  65.0, 53, 446, 11065), # emerald bracelet
    JewelleryDef(1677,  1, ((1605,1),(2357,1)),    31,  70.0, 39, 446, 1595),  # emerald amulet (u)
    # Ruby
    JewelleryDef(1641,  1, ((1603,1),(2357,1)),    34,  70.0, 11, 446, 1592),  # ruby ring
    JewelleryDef(1660,  1, ((1603,1),(2357,1)),    40,  75.0, 26, 446, 1597),  # ruby necklace
    JewelleryDef(11085, 1, ((1603,1),(2357,1)),    42,  80.0, 54, 446, 11065), # ruby bracelet
    JewelleryDef(1679,  1, ((1603,1),(2357,1)),    50,  85.0, 40, 446, 1595),  # ruby amulet (u)
    # Diamond
    JewelleryDef(1643,  1, ((1601,1),(2357,1)),    43,  85.0, 12, 446, 1592),  # diamond ring
    JewelleryDef(1662,  1, ((1601,1),(2357,1)),    56,  90.0, 27, 446, 1597),  # diamond necklace
    JewelleryDef(11092, 1, ((1601,1),(2357,1)),    58,  95.0, 55, 446, 11065), # diamond bracelet
    JewelleryDef(1681,  1, ((1601,1),(2357,1)),    70, 100.0, 41, 446, 1595),  # diamond amulet (u)
    # Dragonstone
    JewelleryDef(1645,  1, ((1615,1),(2357,1)),    55, 100.0, 13, 446, 1592),  # dragonstone ring
    JewelleryDef(1664,  1, ((1615,1),(2357,1)),    72, 105.0, 28, 446, 1597),  # dragonstone necklace
    JewelleryDef(11115, 1, ((1615,1),(2357,1)),    74, 110.0, 56, 446, 11065), # dragonstone bracelet
    JewelleryDef(1683,  1, ((1615,1),(2357,1)),    80, 150.0, 42, 446, 1595),  # dragonstone amulet (u)
    # Onyx
    JewelleryDef(6575,  1, ((6573,1),(2357,1)),    67, 115.0, 14, 446, 1592),  # onyx ring
    JewelleryDef(6577,  1, ((6573,1),(2357,1)),    82, 120.0, 29, 446, 1597),  # onyx necklace
    JewelleryDef(11130, 1, ((6573,1),(2357,1)),    84, 125.0, 57, 446, 11065), # onyx bracelet
    JewelleryDef(6579,  1, ((6573,1),(2357,1)),    90, 165.0, 43, 446, 1595),  # onyx amulet (u)
    # Zenyte
    JewelleryDef(19538, 1, ((19493,1),(2357,1)),   89, 150.0, 15, 446, 1592),  # zenyte ring
    JewelleryDef(19535, 1, ((19493,1),(2357,1)),   92, 165.0, 30, 446, 1597),  # zenyte necklace
    JewelleryDef(19532, 1, ((19493,1),(2357,1)),   95, 180.0, 58, 446, 11065), # zenyte bracelet
    JewelleryDef(19501, 1, ((19493,1),(2357,1)),   98, 200.0, 44, 446, 1595),  # zenyte amulet (u)
    # Slayer ring
    JewelleryDef(11866, 1, ((4155,1),(2357,1)),    75,  15.0, 16, 446, 1592),  # slayer ring (8)
)

# ── Silver jewellery (interface 6) ──────────────────────────────
SILVER_JEWELLERY = (
    # Opal
    JewelleryDef(21081, 1, ((1609,1),(2355,1)),     1,  10.0,  7, 6, 1592),   # opal ring
    JewelleryDef(21090, 1, ((1609,1),(2355,1)),    16,  35.0, 11, 6, 1597),   # opal necklace
    JewelleryDef(21117, 1, ((1609,1),(2355,1)),    22,  45.0, 19, 6, 11065),  # opal bracelet
    JewelleryDef(21099, 1, ((1609,1),(2355,1)),    27,  55.0, 15, 6, 1595),   # opal amulet (u)
    # Jade
    JewelleryDef(21084, 1, ((1611,1),(2355,1)),    13,  32.0,  8, 6, 1592),   # jade ring
    JewelleryDef(21093, 1, ((1611,1),(2355,1)),    25,  54.0, 12, 6, 1597),   # jade necklace
    JewelleryDef(21120, 1, ((1611,1),(2355,1)),    29,  60.0, 20, 6, 11065),  # jade bracelet
    JewelleryDef(21102, 1, ((1611,1),(2355,1)),    34,  70.0, 16, 6, 1595),   # jade amulet (u)
    # Topaz
    JewelleryDef(21087, 1, ((1613,1),(2355,1)),    16,  35.0,  9, 6, 1592),   # topaz ring
    JewelleryDef(21096, 1, ((1613,1),(2355,1)),    32,  70.0, 13, 6, 1597),   # topaz necklace
    JewelleryDef(21123, 1, ((1613,1),(2355,1)),    38,  75.0, 21, 6, 11065),  # topaz bracelet
    JewelleryDef(21105, 1, ((1613,1),(2355,1)),    45,  80.0, 17, 6, 1595),   # topaz amulet (u)
    # Miscellaneous silver items
    JewelleryDef(1714,  1, ((2355,1),),            16,  50.0, 23, 6, 1599),   # unstrung symbol (holy mould)
    JewelleryDef(1720,  1, ((2355,1),),            17,  50.0, 24, 6, 1594),   # unstrung emblem (unholy mould)
    JewelleryDef(5525,  1, ((2355,1),),            23,  52.5, 28, 6, 5523),   # tiara (tiara mould)
    JewelleryDef(9382, 10, ((2355,1),),            21,  50.0, 27, 6, 9434),   # silver bolts ×10 (bolt mould)
    # Quest silver items — cs2 1596 includes these in the interface.
    # OpenRune doesn't implement them but they're real craftable items.
    JewelleryDef(2961,  1, ((2355,1),),            18,  50.0, 25, 6, 2976),   # silver sickle (sickle mould)
    JewelleryDef(4201,  1, ((2355,1),),            20,  50.0, 26, 6, 4200),   # lightning rod (fenk mould)
    JewelleryDef(7637,  1, ((2355,1),),            25,  50.0, 29, 6, 7649),   # silvthrill rod (rod clay mould)
    JewelleryDef(6748,  1, ((2355,1),),            30,  50.0, 30, 6, 6747),   # demonic sigil (sigil mould)
)

# ── Mould item IDs (required for jewellery crafting) ────────────
# Verified rev-239 obj.sym. Moulds are NOT consumed.
RING_MOULD_ID      = 1592   # ring_mould
NECKLACE_MOULD_ID  = 1597   # necklace_mould
AMULET_MOULD_ID    = 1595   # amulet_mould
BRACELET_MOULD_ID  = 11065  # jewl_bracelet_mould
HOLY_MOULD_ID      = 1599   # holy_symbol_mould
UNHOLY_MOULD_ID    = 1594   # unholy_symbol_mould
TIARA_MOULD_ID     = 5523   # tiara_mould
BOLT_MOULD_ID      = 9434   # xbows_silver_bolt_mould

# Mould assignments by jewellery type — maps (interface, component_id)
# to the required mould obj id. Gold interface items are identified
# by the product category (ring/necklace/bracelet/amulet) via their
# component_id ranges.
# Gold (446): ring=8-16, necklace=23-30, amulet=37-44, bracelet=50-58
# Silver (6): per-item from cs2 1596

# Rather than a mapping table, we add mould_id directly to each
# JewelleryDef. The categories are:
#   Rings → ring_mould (1592)
#   Necklaces → necklace_mould (1597)
#   Amulets → amulet_mould (1595)
#   Bracelets → bracelet_mould (11065)
#   Holy symbol → holy_symbol_mould (1599)
#   Unholy emblem → unholy_symbol_mould (1594)
#   Tiara → tiara_mould (5523)
#   Silver bolts → xbows_silver_bolt_mould (9434)
#   Slayer ring → ring_mould (1592)


# ════════════════════════════════════════════════════════════════
# TANNING
# ════════════════════════════════════════════════════════════════
# NPC dialogue → opens interface 324 (tanner). Instant batch.
# From OpenRune CraftingDefinitions.Leather enum.
# Components: 124-131 = tan_all, 132-139 = tan_x, 140-147 = tan_5,
#             148-155 = tan_1. Each set of 8 corresponds to the 8
#             leather types in order.

TANNING_IFACE = refs.interfaces.tanner

@dataclass(frozen=True)
class TanLeatherDef:
    """One tanning entry.

    hide:     raw hide obj id (consumed)
    product:  tanned leather obj id
    cost:     gp per hide
    level:    crafting requirement (NOT enforced on live — tanners
              tan anything if you have the gp)
    """
    hide: int
    product: int
    cost: int
    level: int


TAN_LEATHERS = (
    TanLeatherDef(1739, 1741,  1,  1),   # cowhide → soft leather
    TanLeatherDef(1739, 1743,  3, 28),   # cowhide → hard leather
    TanLeatherDef(7801, 6289, 15, 45),   # snakeskin (swamp) → snakeskin
    TanLeatherDef(6287, 6289, 15, 45),   # snakeskin (temple) → snakeskin
    TanLeatherDef(1753, 1745, 20, 57),   # green d'hide → green d'hide leather
    TanLeatherDef(1751, 2505, 20, 66),   # blue d'hide → blue d'hide leather
    TanLeatherDef(1749, 2507, 20, 73),   # red d'hide → red d'hide leather
    TanLeatherDef(1747, 2509, 20, 79),   # black d'hide → black d'hide leather
)

# Interface 324 component layout (verified from OpenRune):
# Each leather has 4 components:
#   components[0] = tan_all  (124 + ordinal)
#   components[1] = tan_x    (132 + ordinal)
#   components[2] = tan_5    (140 + ordinal)
#   components[3] = tan_1    (148 + ordinal)
# Plus display components:
#   100 + ordinal = item display
#   108 + ordinal = name text
#   116 + ordinal = cost text

# Tanner NPC IDs (rev-239 npc.sym)
TANNER_NPCS = (3231, 5809, 6526, 14662)
# 3231 = ellis_tanner (Al Kharid)
# 5809 = tanner (Canifis)
# 6526 = werewolftanner
# 14662 = auburn_tanner (Fortis)

COINS_ID = 995   # coins_995 (gp)


# ════════════════════════════════════════════════════════════════
# CRAFTING GUILD DOOR
# ════════════════════════════════════════════════════════════════
# Loc 14910 (craftingguilddoor), op1 "Open".
# Requires level 40 Crafting + brown apron equipped.
# OR crafting cape (perk — deferred to skillcape system).

CRAFTING_GUILD_DOOR_ID = 14910
CRAFTING_GUILD_LEVEL   = 40
BROWN_APRON_ID         = 1757   # brown_apron (verified dump.obj)