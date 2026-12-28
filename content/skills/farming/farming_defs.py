"""
content/skills/farming/farming_defs.py — the Farming tables.

PURE DATA. No logic, no engine imports. Same contract as
woodcutting_defs.py / mining_defs.py: reviewable against the source
table without reading any code.

SOURCES
    Zenyte skill archive (offline_play_skills_v4.zip)
        farming/FarmingProduct.java   crop stats, XP, stage-value arrays
        farming/FarmingPatch.java     patch locations + proximity rects
        farming/FarmingSpot.java      state machine the plugin ports
    rev-239 osrs-dumps                ground truth for every varbit VALUE

VERIFICATION
    Every stage value below was machine-checked against the rev-239
    multiloc child lists (dump.loc): each value must land on a child
    whose NAME matches the crop + state (potato_2_watered, oak_tree_dead_5,
    cadavaberry_bush_claim_xp, ...). Result: the Zenyte tables are exact
    for every family EXCEPT hops — rev-239 restructured the hops patch
    (hemp/flax/cotton added, all values reassigned), so the seven hops
    rows here are DERIVED FROM THE DUMP, not ported. All 60 patch locs
    and every obj sym were verified the same way (check script:
    farming_defs_check_v1.py, shipped alongside).

THE TRANSMIT MODEL (why patches carry coordinates)
    Patches are per-player varbit multilocs, but there are only ~30
    shared "farming_transmit_*" varbits (4771-4775, 7904-7914, ...) —
    51 patch locs read farming_transmit_a alone. The server must set the
    transmit varbit to the LOCAL patch's stored value while the player is
    near it; Jagex guarantees two patches sharing a letter are never
    co-visible. The (x, z) centre + PATCH_RECT half-width below drive
    that proximity refresh. Which varbit each patch uses is NOT listed
    here — the plugin reads it from the multiloc table at startup
    (server.interactions._multiloc_table[base_id]), the same data the
    dispatcher already resolves clicks with, so the two can never drift.

STAGE-ARRAY ALIGNMENT (FarmingProduct.transform contract)
    grow[]     [seed, stage1..stageN] — the growth ladder
    watered[]  same length, index-aligned (watered form of each stage)
    diseased[] same length, index-aligned; [0] is -1 because the seed
               stage has no diseased form in the cache (disease is
               blocked on the first stage — FarmingSpot.disease())
    dead[]     same shape as diseased[]
    grown      the harvestable value (herbs/hops carry 2 extra display
               values in grown_alts — identical models)
    clear      stump / empty-bush value (-1 = none)
    check      check-health value (-1 = none)
    regrow[]   produce-regain ladder (fruit trees, cactus, calquat,
               mushroom), ordered exactly as Zenyte's productStages —
               picks walk DOWN it, regrowth walks UP it

DEFERRED (will surface as "Nothing interesting happens." / silence):
    seedling growing (plant saplings
    directly — spawn via ::itemui), scarecrows, gardener protection +
    payments, grapes/saltpetre, hemp/flax/cotton (no level/XP reference
    yet), spirit tree, celastrus, redwood, anima, hespori, crystal tree,
    goutweed (quest), herb sack / basket filling, tithe farm.
"""

from dataclasses import dataclass, field

# ── patch types ────────────────────────────────────────────────────
ALLOTMENT = "allotment"
FLOWER = "flower"
HERB = "herb"
HOPS = "hops"
BUSH = "bush"
TREE = "tree"
FRUIT = "fruit_tree"
HARDWOOD = "hardwood"
CACTUS = "cactus"
MUSHROOM = "mushroom"
BELLADONNA = "belladonna"
CALQUAT = "calquat"
SEAWEED = "seaweed"
COMPOST_BIN = "compost_bin"      # not a crop patch — see BIN_VALUES

# Tree-like types: planted with a spade from a sapling, pruned with
# secateurs when diseased, and (except cactus) chopped/cleared rather
# than picked empty.
TREE_TYPES = (TREE, FRUIT, HARDWOOD, CALQUAT)

# ── tuning ─────────────────────────────────────────────────────────
# 1.0 = authentic OSRS stage times (herbs 4x20 min, hardwood 7x640 min).
# Drop to e.g. 0.05 while testing; every timer in the plugin multiplies
# through this, including catch-up on login.
GROWTH_MULTIPLIER = 1.0
WEEDS_CYCLE_MIN = 5        # one weed stage per 5-min farming tick
FRUIT_REGROW_MIN = 45      # 1 fruit/berry per 45 min (wiki; Zenyte 30)
TREE_REGROW_S = 35         # chopped farming tree stump -> regrown
                           # (flat v1 stand-in for Zenyte's per-tree
                           # TreeDefinitions respawn; TODO(farming-wc))
PATCH_RECT = 20            # proximity half-width, Zenyte rectangle

# ── tools & consumables (obj syms, rev-239 verified) ───────────────
RAKE = "rake"
DIBBER = "dibber"
SPADE = "spade"
TROWEL = "gardening_trowel"
SECATEURS = "secateurs"
MAGIC_SECATEURS = "fairy_enchanted_secateurs"
PLANT_CURE = "plant_cure"
BUCKET = "bucket_empty"
WEEDS_ITEM = "weeds"
# sym -> compost tier (1 compost / 2 super / 3 ultra)
COMPOSTS = {
    "bucket_compost": 1,
    "bucket_supercompost": 2,
    "bucket_ultracompost": 3,
}
COMPOST_XP = {1: 18.0, 2: 26.0, 3: 36.0}
COMPOST_LIVES = {1: 1, 2: 2, 3: 3}        # extra lives once GROWN
COMPOST_DISEASE = {1: 0.5, 2: 0.2, 3: 0.1}  # disease-chance multiplier
# sym -> charges remaining; watering_can_0 is the empty can
WATERING_CANS = {f"watering_can_{n}": n for n in range(1, 9)}
EMPTY_CAN = "watering_can_0"
ZEAH_CAN = "zeah_wateringcan"             # infinite (Gricoller's can)

# ── anims / sounds / gfx (Zenyte action classes) ───────────────────
ANIM_RAKE, SND_RAKE = 2273, 2442
ANIM_DIBBER, SND_DIBBER = 2291, 2432      # seed planting
ANIM_SPADE, SND_SPADE = 830, 1470         # sapling planting + digging
ANIM_WATER, SND_WATER, GFX_WATER = 2293, 2446, (410, 92)  # (id, height)
ANIM_CURE, SND_CURE = 2288, 2438
ANIM_PRUNE, ANIM_PRUNE_MAGIC, SND_PRUNE = 2274, 3337, 2440
ANIM_COMPOST, SND_COMPOST = 2283, 2427
# harvest anim/sounds per patch type: (anim, swing_sound, pick_sound)
HARVEST_FX = {
    ALLOTMENT: (830, 1470, None),
    HOPS: (830, 1470, None),
    FLOWER: (2292, None, None),
    HERB: (2282, None, 2581),
    BUSH: (2281, None, 2437),
    FRUIT: (2280, None, 2437),
    SEAWEED: (2281, None, 2437),
    CACTUS: (2281, None, 2437),
    MUSHROOM: (2292, None, 2437),
    BELLADONNA: (2282, None, 2437),
    CALQUAT: (2281, None, None),
    HARDWOOD: (2281, None, None),
    TREE: (830, 1470, None),
}

# ── compost bins ───────────────────────────────────────────────────

BIN_CAPACITY = 15           # standard bin
BIG_BIN_CAPACITY = 30       # farming guild big bin
BIN_CYCLE_MIN = 35          # one rot cycle, then the bin is done
BIN_ASH_QTY = 25            # volcanic ash to upgrade super -> ultra
BIG_BIN_ASH_QTY = 50        # volcanic ash for the big bin
BIN_TAKE_XP = {"supercompost": 8.5, "ultracompost": 10.0}

BIN_VALUES = {
    "compost": {
        "filling": tuple(range(1, 16)),         # 1..15
        "rotting": 31,
        "ready": tuple(range(80, 95)),          # 80..94
        "opened": tuple(range(16, 31)),         # 16..30
        "product": "bucket_compost",
    },
    "supercompost": {
        "filling": tuple(range(33, 48)),        # 33..47
        "rotting": 95,
        "ready": tuple(range(112, 127)),        # 112..126
        "opened": tuple(range(48, 63)),         # 48..62
        "product": "bucket_supercompost",
    },
    "tomatoes": {
        "filling": tuple(range(129, 144)),      # 129..143
        "rotting": 159,
        "ready": tuple(range(208, 223)),        # 208..222
        "opened": tuple(range(144, 159)),       # 144..158
        "product": "rotten_tomato",
    },
    # Ultracompost is never filled or rotted: it is an OPENED
    # supercompost bin treated with volcanic ash, so it has no ladder.
    "ultracompost": {
        "filling": (),
        "rotting": -1,
        "ready": (),
        "opened": tuple(range(176, 191)),       # 176..190
        "product": "bucket_ultracompost",
    },
}

# Big bin (farming guild, 30-slot) shares the standard bin's first-15
# values, then extends with a second block of 15. These are the
# CompostBinType bigCompostableItems / bigCompost arrays from Zenyte,
# verified against the farming_compost_bigbin_guild multiloc in
# osrs-dumps (values 63-77, 78-92, 100-114, 161-175, 191-205,
# 207-221, 223-237).
BIG_BIN_VALUES = {
    "compost": {
        "filling": tuple(range(1, 16)) + tuple(range(63, 78)),
        "rotting": 31,
        "ready":   tuple(range(80, 95)),
        "opened":  tuple(range(16, 31)) + tuple(range(78, 93)),
        "product": "bucket_compost",
    },
    "supercompost": {
        "filling": tuple(range(33, 48)) + tuple(range(161, 176)),
        "rotting": 95,
        "ready":   tuple(range(112, 127)),
        "opened":  tuple(range(48, 63)) + tuple(range(100, 115)),
        "product": "bucket_supercompost",
    },
    "tomatoes": {
        "filling": tuple(range(129, 144)) + tuple(range(223, 238)),
        "rotting": 159,
        "ready":   tuple(range(208, 223)),
        "opened":  tuple(range(144, 159)) + tuple(range(207, 222)),
        "product": "rotten_tomato",
    },
    "ultracompost": {
        "filling": (),
        "rotting": -1,
        "ready":   (),
        "opened":  tuple(range(176, 191)) + tuple(range(191, 206)),
        "product": "bucket_ultracompost",
    },
}

# WHAT GOES IN. The bin's type is the purity of its contents: all
# tomatoes -> rotten tomatoes, all supercompostable -> supercompost,
# BIN_SUPER_CROPS names CROPS rows whose product is supercompostable
# (Zenyte FarmingProduct.supercompostableProducts == the wiki list), so
# adding a crop to the table makes its product compostable for free.
# NOTE "bittercap": Zenyte calls that product MUSHROOM.
BIN_SUPER_CROPS = frozenset({
    "pineapple", "watermelon", "palm", "papaya", "bittercap",
    "poison_ivy", "jangerberry", "whiteberry",
    "toadflax", "avantoe", "kwuarm", "snapdragon", "cadantine",
    "lantadyme", "dwarf_weed", "torstol",
    "oak", "willow", "maple", "yew", "magic", "calquat",
})
# Items no crop row produces. The herb rows below are the CLEAN herbs
# (a crop's product is the grimy unidentified_* form, which the loop
# above already covers).
BIN_SUPER_EXTRA = (
    "coconut_shell", "garden_white_tree_fruit",
    "toadflax", "avantoe", "kwuarm", "snapdragon", "cadantine",
    "lantadyme", "dwarf_weed", "torstol",
)
BIN_COMPOST_EXTRA = (
    "weeds",                                    # raked, added in bulk
    "guam_leaf", "marentill", "tarromin", "harralander",
    "ranarr_weed", "irit_leaf",
)
BIN_TOMATO = "tomato"                           # purity check (obj 1982)
VOLCANIC_ASH = "fossil_volcanic_ash"            # NOT "volcanic_ash"

# Compost potion (4 doses → 1 dose, then empty vial). Used on a
# CLOSED compost bin to upgrade its kind to supercompost (Zenyte
# BinSaturating). Also usable item-on-item on a bucket of compost
# (CompostPotionOnCompost).
COMPOST_POTION = {
    "supercompost_potion_4": "supercompost_potion_3",
    "supercompost_potion_3": "supercompost_potion_2",
    "supercompost_potion_2": "supercompost_potion_1",
    "supercompost_potion_1": None,              # → empty vial
}
ANIM_BIN_SATURATE, SND_BIN_SATURATE = 2569, 2447

# Bottomless compost bucket. The charge bookkeeping lives in
# content/skills/farming/bottomless_bucket.py, which packs
#     session.obj_charges["bottomless_charges"] = (tier << 16) | uses
# with tier 1/2/3 (compost/super/ultra — farming's own numbering) and
# uses 0..10000. Each poured bucket is worth two uses; one use is spent
# per patch. 22994 = empty, 22997 = filled; at 0 uses it reverts to
# 22994. farming.py resolves only the two ids (below) and delegates
# get_tier / use_one to that plugin via server.bottomless_bucket.
BOTTOMLESS_EMPTY = "bottomless_compost_bucket"           # 22994
BOTTOMLESS_FILLED = "bottomless_compost_bucket_filled"   # 22997

# Bin anims / sounds (Zenyte BinFilling / BinInteraction / BinClearing).
ANIM_BIN_FILL, SND_BIN_FILL = 832, 2441   # add an item; also Dump
ANIM_BIN_LID = 810                        # swing the lid open / shut
SND_BIN_OPEN, SND_BIN_CLOSE = 2429, 2428
SND_BIN_TAKE = 2436


# ── row types ──────────────────────────────────────────────────────
@dataclass(frozen=True)
class Crop:
    """One plantable crop. All syms; ids resolved at registration."""
    name: str
    type: str
    seed: str                 # obj sym planted (sapling for trees)
    product: str              # obj sym harvested (roots for trees)
    level: int
    cycle_min: int            # minutes per growth stage (pre-multiplier)
    disease: int              # roll random(0..127) < disease per stage
    low: int                  # life-keep interpolation anchors /256
    high: int                 #   (level 1 .. level 99)
    plant_xp: float
    harvest_xp: float         # per pick (check_xp for pure-tree crops)
    check_xp: float
    grow: tuple
    grown: int
    seed_qty: int = 1
    watered: tuple = None
    diseased: tuple = None
    dead: tuple = None
    grown_alts: tuple = ()
    clear: int = -1
    check: int = -1
    regrow: tuple = ()
    log: str = None           # obj sym granted on chop-down (v1: x1)
    lives: int = 3
    pet_key: str = ""         # pet_skilling_defs key; "" = no pet roll


@dataclass(frozen=True)
class Patch:
    key: str                  # save-file key — never rename
    loc: str                  # base loc sym (rev-239 verified)
    type: str
    x: int
    z: int


# ── row builders (one per family, mining_defs style) ───────────────
def _R(a, b):
    return tuple(range(a, b + 1))


def _allot(name, seed, product, level, disease, px, hx, grow0, watered0,
           dis, dead):
    """Allotments: 4-8 stage ladder, watered forms, 3-seed plant, cycle
    10 min, life anchors 150/202. Stage blocks are contiguous."""
    return Crop(name, ALLOTMENT, seed, product, level, 10, disease,
                150, 202, px, hx, 0.0,
                grow=grow0, watered=watered0,
                diseased=dis, dead=dead, grown=grow0[-1] + 1,
                seed_qty=3, pet_key=name)


def _flower(name, seed, product, level, px, hx, g0):
    """Flowers: 4-stage contiguous ladders. grow g0..g0+3, watered
    +64, diseased +129 (stages 1-3), dead +193, grown g0+4. Verified
    pattern holds for every rev-239 flower. Single pick (lives=1)."""
    return Crop(name, FLOWER, seed, product, level, 5, 30, 20, 70,
                px, hx, 0.0,
                grow=_R(g0, g0 + 3), watered=_R(g0 + 64, g0 + 67),
                diseased=(-1,) + _R(g0 + 129, g0 + 131),
                dead=(-1,) + _R(g0 + 193, g0 + 195),
                grown=g0 + 4, lives=1, pet_key="flower")


def _herb(name, level, low, px, hx, prod=None):
    """Herbs share one value ladder: 4-7 grow, 8 grown (9/10 identical
    display forms), diseased/dead on the generic herb_N children."""
    return Crop(name, HERB, f"{name}_seed",
                prod or f"unidentified_{name}",
                level, 20, 26, low, 120, px, hx, 0.0,
                grow=_R(4, 7), diseased=(-1, 128, 129, 130),
                dead=(-1, 170, 171, 172), grown=8, grown_alts=(9, 10),
                pet_key="herb")


def _hops(name, seed, product, level, px, hx, grow, watered, dis, dead):
    """Hops — REV-239-DERIVED (Zenyte values are stale for this patch;
    hemp/flax/cotton were added and every value reassigned). grown is
    grow[-1]+1 with two extra display values."""
    g = grow[-1] + 1
    return Crop(name, HOPS, seed, product, level, 10, 40, 120, 192,
                px, hx, 0.0, grow=grow, watered=watered,
                diseased=dis, dead=dead, grown=g,
                grown_alts=(g + 1, g + 2), seed_qty=4, pet_key=name)


def _bush(name, seed, product, level, low, px, hx, cx, grow, dis, dead,
          grown, clear, check):
    return Crop(name, BUSH, seed, product, level, 20, 17, low, 150,
                px, hx, cx, grow=grow, diseased=dis, dead=dead,
                grown=grown, clear=clear, check=check, lives=4,
                pet_key=name + "_bush")


def _tree(name, level, disease, px, cx, grow, dis, dead, grown, clear,
          check, log):
    return Crop(name, TREE, f"plantpot_{name}_sapling"
                if name != "magic" else "plantpot_magic_tree_sapling",
                f"{name}_roots", level, 40, disease, 15, 0,
                px, 0.0, cx, grow=grow, diseased=dis, dead=dead,
                grown=grown, clear=clear, check=check, log=log,
                pet_key=name + "_tree")


def _fruit(name, product, level, px, hx, cx, g0):
    """Fruit trees: perfectly regular blocks. grow g0..g0+5, regrow
    (fruit 1-6) +6..+11, diseased +13..+18, dead +19..+24, grown +12,
    clear (stump) +25, check +26. Machine-verified for all eight."""
    return Crop(name, FRUIT, f"plantpot_{name}_sapling", product,
                level, 160, 17, 15, 0, px, hx, cx,
                grow=_R(g0, g0 + 5),
                diseased=(-1,) + _R(g0 + 13, g0 + 18),
                dead=(-1,) + _R(g0 + 19, g0 + 24),
                grown=g0 + 12, clear=g0 + 25, check=g0 + 26,
                regrow=_R(g0 + 6, g0 + 11), pet_key="fruit_tree")


def _hardwood(name, level, px, cx, grow, dis, dead, grown, clear, check,
              log):
    return Crop(name, HARDWOOD, f"plantpot_{name}_sapling", log, level,
                640, 10, 15, 0, px, 0.0, cx, grow=grow, diseased=dis,
                dead=dead, grown=grown, clear=clear, check=check,
                log=log, pet_key="hardwood")


# ── the crop table ─────────────────────────────────────────────────
CROPS = [
    # --- allotments (3 seeds, dibber; cycle 10 min) ----------------
    _allot("potato", "potato_seed", "potato", 1, 50, 8, 9,
           _R(6, 9), _R(70, 73), (-1,) + _R(135, 137), (-1,) + _R(199, 201)),
    _allot("onion", "onion_seed", "onion", 5, 50, 9.5, 10.5,
           _R(13, 16), _R(77, 80), (-1,) + _R(142, 144), (-1,) + _R(206, 208)),
    _allot("cabbage", "cabbage_seed", "cabbage", 7, 50, 10, 11.5,
           _R(20, 23), _R(84, 87), (-1,) + _R(149, 151), (-1,) + _R(213, 215)),
    _allot("tomato", "tomato_seed", "tomato", 12, 50, 12.5, 14,
           _R(27, 30), _R(91, 94), (-1,) + _R(156, 158), (-1,) + _R(220, 222)),
    _allot("sweetcorn", "sweetcorn_seed", "sweetcorn", 20, 45, 17, 19,
           _R(34, 39), _R(98, 103), (-1,) + _R(163, 167), (-1,) + _R(227, 231)),
    _allot("strawberry", "strawberry_seed", "strawberry", 31, 45, 26, 29,
           _R(43, 48), _R(107, 112), (-1,) + _R(172, 176), (-1,) + _R(236, 240)),
    _allot("watermelon", "watermelon_seed", "watermelon", 47, 40,
           48.5, 54.4,  # Zenyte 54.4; wiki lists 54.5
           _R(52, 59), _R(116, 123), (-1,) + _R(181, 187), (-1,) + _R(245, 251)),
    # snape grass: late addition, values scattered (verified 1:1)
    Crop("snape_grass", ALLOTMENT, "snape_grass_seed", "snape_grass",
         61, 10, 40, 150, 202, 82, 82, 0.0,
         grow=_R(128, 134), watered=_R(63, 69),
         diseased=(-1, 196, 197, 198, 202, 203, 204),
         dead=(-1, 193, 194, 195, 209, 210, 211),
         grown=138, seed_qty=3, pet_key="snape_grass"),

    # --- flowers (1 seed, dibber; cycle 5 min; single pick) --------
    _flower("marigold", "marigold_seed", "marigold", 2, 8.5, 47, 8),
    _flower("rosemary", "rosemary_seed", "rosemary", 11, 12, 66.5, 13),
    _flower("nasturtium", "nasturtium_seed", "nasturtium", 24, 19.5, 111, 18),
    _flower("woad", "woad_seed", "woadleaf", 25, 20.5, 115.5, 23),
    _flower("limpwurt", "limpwurt_seed", "limpwurt_root", 26,
            21.5, 18.5, 28),  # Zenyte 18.5/pick; wiki 120 full-yield
    _flower("white_lily", "white_lily_seed", "whitelilly", 58, 42, 250, 37),

    # --- herbs (cycle 20 min; grimy product) -----------------------
    _herb("guam", 9, 65, 11, 12.5),
    _herb("marrentill", 14, 68, 13.5, 15,
          prod="unidentified_marentill"),  # cache drops one 'r'
    _herb("tarromin", 19, 71, 16, 18),
    _herb("harralander", 26, 76, 21.5, 24),
    _herb("ranarr", 32, 79, 26.5, 30.5),
    _herb("toadflax", 38, 83, 34, 38.5),
    _herb("irit", 44, 86, 43, 48.5),
    _herb("avantoe", 50, 90, 54.5, 61.5),
    _herb("kwuarm", 56, 94, 69, 78),
    _herb("snapdragon", 62, 97, 87.5, 98.5),
    _herb("cadantine", 67, 100, 106.5, 120),
    _herb("lantadyme", 73, 104, 134.5, 151.5),
    _herb("dwarf_weed", 79, 107, 170.5, 192),
    _herb("torstol", 85, 111, 199.5, 224.5),

    # --- hops (4 seeds, dibber; cycle 10 min) — REV-239-DERIVED ----
    _hops("barley", "barley_seed", "barley", 3, 8.5, 9.5,
          _R(74, 77), _R(202, 205), (-1, 81, 82, 83), (-1, 209, 210, 211)),
    _hops("hammerstone", "hammerstone_hop_seed", "hammerstone_hops", 4,
          9, 10, _R(4, 7), _R(132, 135), (-1, 11, 12, 13),
          (-1, 139, 140, 141)),
    _hops("asgarnian", "asgarnian_hop_seed", "asgarnian_hops", 8,
          10.9, 12, _R(14, 18), _R(142, 146), (-1,) + _R(22, 25),
          (-1,) + _R(150, 153)),
    _hops("jute", "jute_seed", "jute_fibre", 13, 13, 14.5,
          _R(84, 88), _R(212, 216), (-1,) + _R(92, 95),
          (-1,) + _R(220, 223)),
    _hops("yanillian", "yanillian_hop_seed", "yanillian_hops", 16,
          14.5, 16, _R(26, 31), _R(154, 159), (-1,) + _R(35, 39),
          (-1,) + _R(163, 167)),
    _hops("krandorian", "krandorian_hop_seed", "krandorian_hops", 21,
          17.5, 19.5, _R(40, 46), _R(168, 174), (-1,) + _R(50, 55),
          (-1,) + _R(178, 183)),
    _hops("wildblood", "wildblood_hop_seed", "wildblood_hops", 28,
          23, 26, _R(56, 63), _R(184, 191), (-1,) + _R(67, 73),
          (-1,) + _R(195, 201)),

    # --- bushes (dibber; cycle 20 min; berries regrow) -------------
    _bush("redberry", "redberry_bush_seed", "redberries", 10, 30,
          11.5, 4.5, 64, _R(5, 9), (-1,) + _R(71, 74),
          (-1,) + _R(135, 138), 11, 10, 250),
    _bush("cadavaberry", "cadavaberry_bush_seed", "cadavaberries", 22,
          42, 18, 7, 102.5, _R(15, 20), (-1,) + _R(80, 84),
          (-1,) + _R(145, 149), 22, 21, 251),
    _bush("dwellberry", "dwellberry_bush_seed", "dwellberries", 36,
          56, 31.5, 12, 177.5, _R(26, 32), (-1,) + _R(91, 96),
          (-1, 155, 156, 157, 158, 159, 161), 34, 33, 252),
    _bush("jangerberry", "jangerberry_bush_seed", "jangerberries", 48,
          68, 50.5, 19, 184.5, _R(38, 45), (-1,) + _R(103, 109),
          (-1, 167, 168, 169, 171, 172, 173, 174), 47, 46, 253),
    _bush("whiteberry", "whiteberry_bush_seed", "white_berries", 59,
          79, 78, 29, 437.5, _R(51, 58), (-1,) + _R(116, 122),
          (-1,) + _R(181, 187), 60, 59, 254),
    Crop("poison_ivy", BUSH, "poisonivy_bush_seed", "poisonivy_berries",
         70, 20, 0, 90, 150, 120, 45, 675,
         grow=_R(197, 204), grown=206, clear=205, check=255, lives=4,
         pet_key="poison_ivy_bush"),

    # --- trees (sapling + spade; cycle 40 min) ---------------------
    _tree("oak", 15, 16, 14, 467.3, _R(8, 11), (-1,) + _R(73, 75),
          (-1,) + _R(137, 139), 13, 14, 12, "oak_logs"),
    _tree("willow", 30, 14, 25, 1456.5, _R(15, 20), (-1,) + _R(80, 84),
          (-1,) + _R(144, 148), 22, 23, 21, "willow_logs"),
    _tree("maple", 45, 12, 45, 3403.4, _R(24, 31), (-1,) + _R(89, 95),
          (-1,) + _R(153, 159), 33, 34, 32, "maple_logs"),
    _tree("yew", 60, 10, 81, 7069.9, _R(35, 44), (-1,) + _R(100, 108),
          (-1,) + _R(164, 172), 46, 47, 45, "yew_logs"),
    _tree("magic", 75, 8, 145.5, 13768.3, _R(48, 59),
          (-1,) + _R(113, 123), (-1,) + _R(177, 187), 61, 62, 60,
          "magic_logs"),

    # --- fruit trees (sapling + spade; cycle 160 min) --------------
    _fruit("apple", "cooking_apple", 27, 22, 8.5, 1199.5, 8),
    _fruit("banana", "banana", 33, 28, 10.5, 1750.5, 35),
    _fruit("orange", "orange", 39, 35.5, 13.5, 2470.2, 72),
    _fruit("curry", "curry_leaf", 42, 40, 15, 2906.9, 99),
    _fruit("pineapple", "pineapple", 51, 57, 21.5, 4605.7, 136),
    _fruit("papaya", "papaya", 57, 72, 27, 6146.4, 163),
    _fruit("palm", "coconut", 68, 110.5, 41.5, 10150.1, 200),
    _fruit("dragonfruit", "dragonfruit", 81, 140, 70, 17335, 227),

    # --- hardwood (Fossil Island; cycle 640 min) -------------------
    _hardwood("teak", 35, 35, 7290, _R(8, 14), (-1,) + _R(18, 23),
              (-1,) + _R(24, 29), 16, 17, 15, "teak_logs"),
    _hardwood("mahogany", 55, 63, 15720, _R(30, 37), (-1,) + _R(41, 47),
              (-1,) + _R(48, 54), 39, 40, 38, "mahogany_logs"),

    # --- cactus ----------------------------------------------------
    Crop("cactus", CACTUS, "cactus_seed", "cactus_spine", 55, 80, 10,
         80, 120, 66.5, 25, 374, grow=_R(8, 14),
         diseased=(-1,) + _R(19, 24), dead=(-1,) + _R(25, 30),
         grown=18, check=31, regrow=(15, 16, 17), pet_key="cactus"),
    Crop("potato_cactus", CACTUS, "potato_cactus_seed", "cactus_potato",
         64, 10, 10, 80, 150, 68, 68, 230, grow=_R(32, 38),
         diseased=(-1,) + _R(46, 51), dead=(-1,) + _R(52, 57),
         grown=45, check=58, regrow=_R(39, 44), pet_key="potato_cactus"),

    # --- mushroom / belladonna / calquat / seaweed -----------------
    Crop("bittercap", MUSHROOM, "mushroom_seed", "bittercap_mushroom",
         53, 40, 25, 50, 150, 61.5, 57.7, 0.0, grow=_R(4, 9),
         diseased=(-1,) + _R(16, 20), dead=(-1,) + _R(21, 25),
         grown=10, regrow=(0, 15, 14, 13, 12, 11), pet_key="bittercap"),
    Crop("belladonna", BELLADONNA, "belladonna_seed", "nightshade", 63,
         80, 25, 60, 80, 91, 512, 0.0, grow=_R(4, 7),
         diseased=(-1, 9, 10, 11), dead=(-1, 12, 13, 14), grown=8,
         lives=1, pet_key="belladonna"),
    Crop("calquat", CALQUAT, "plantpot_calquat_sapling", "calquat_fruit",
         72, 160, 17, 15, 0, 129.5, 48.5, 12096, grow=_R(4, 11),
         diseased=(-1,) + _R(19, 25), dead=(-1,) + _R(26, 32),
         grown=18, clear=33, check=34, regrow=_R(12, 17),
         pet_key="calquat"),
    Crop("giant_seaweed", SEAWEED, "seaweed_seed", "giant_seaweed", 23,
         10, 10, 140, 190, 19, 21, 0.0, grow=_R(4, 7),
         diseased=(-1, 11, 12, 13), dead=(-1, 14, 15, 16), grown=8,
         grown_alts=(9, 10), pet_key="giant_seaweed"),
]


# ── the patch table ────────────────────────────────────────────────
# key is the SAVE-FILE key — renaming one orphans saved patch state.
# (x, z) are the Zenyte FarmingPatch centres; rect = ±PATCH_RECT.
PATCHES = [
    # allotments
    Patch("falador_allot_nw", "farming_veg_patch_1", ALLOTMENT, 3052, 3310),
    Patch("falador_allot_se", "farming_veg_patch_2", ALLOTMENT, 3057, 3305),
    Patch("catherby_allot_n", "farming_veg_patch_3", ALLOTMENT, 2810, 3466),
    Patch("catherby_allot_s", "farming_veg_patch_4", ALLOTMENT, 2810, 3461),
    Patch("ardougne_allot_n", "farming_veg_patch_5", ALLOTMENT, 2667, 3377),
    Patch("ardougne_allot_s", "farming_veg_patch_6", ALLOTMENT, 2667, 3372),
    Patch("phasmatys_allot_nw", "farming_veg_patch_7", ALLOTMENT, 3599, 3528),
    Patch("phasmatys_allot_se", "farming_veg_patch_8", ALLOTMENT, 3604, 3523),
    Patch("harmony_allot", "farming_veg_patch_9", ALLOTMENT, 3794, 2836),
    Patch("kourend_allot_ne", "farming_veg_patch_10", ALLOTMENT, 1736, 3558),
    Patch("kourend_allot_sw", "farming_veg_patch_11", ALLOTMENT, 1732, 3551),
    Patch("guild_allot_n", "farming_veg_patch_12", ALLOTMENT, 1269, 3734),
    Patch("guild_allot_s", "farming_veg_patch_13", ALLOTMENT, 1269, 3726),
    # prifddinas (Gardener Oswallt) — cluster with your farming_compost_bin_6
    Patch("prifddinas_allot_1", "farming_veg_patch_14", ALLOTMENT, 3291, 6100),
    Patch("prifddinas_allot_2", "farming_veg_patch_15", ALLOTMENT, 3291, 6100),
    # varlamore: Ortus Farm / Civitas illa Fortis (Gardener Harminia)
    Patch("ortus_allot_1", "farming_veg_patch_16", ALLOTMENT, 1586, 3099),
    Patch("ortus_allot_2", "farming_veg_patch_17", ALLOTMENT, 1586, 3099),
    # flowers
    Patch("falador_flower", "farming_flower_patch_1", FLOWER, 3054, 3307),
    Patch("catherby_flower", "farming_flower_patch_2", FLOWER, 2809, 3463),
    Patch("ardougne_flower", "farming_flower_patch_3", FLOWER, 2666, 3374),
    Patch("phasmatys_flower", "farming_flower_patch_4", FLOWER, 3601, 3525),
    Patch("kourend_flower", "farming_flower_patch_5", FLOWER, 1734, 3554),
    Patch("guild_flower", "farming_flower_patch_6", FLOWER, 1260, 3725),
    Patch("prifddinas_flower", "farming_flower_patch_7", FLOWER, 3291, 6100),
    Patch("ortus_flower", "farming_flower_patch_8", FLOWER, 1586, 3099),
    Patch("kastori_flower", "farming_flower_patch_9", FLOWER, 1353, 3023),
    # herbs
    Patch("falador_herb", "farming_herb_patch_1", HERB, 3058, 3311),
    Patch("catherby_herb", "farming_herb_patch_2", HERB, 2813, 3463),
    Patch("ardougne_herb", "farming_herb_patch_3", HERB, 2670, 3374),
    Patch("phasmatys_herb", "farming_herb_patch_4", HERB, 3605, 3529),
    Patch("harmony_herb", "farming_herb_patch_5", HERB, 3789, 2837),
    Patch("kourend_herb", "farming_herb_patch_6", HERB, 1738, 3550),
    Patch("guild_herb", "farming_herb_patch_7", HERB, 1238, 3726),
    Patch("troll_herb", "myarm_herbpatch", HERB, 2826, 3694),
    Patch("weiss_herb", "my2arm_herbpatch", HERB, 2848, 3934),
    Patch("ortus_herb", "farming_herb_patch_8", HERB, 1586, 3099),
    # hops
    Patch("yanille_hops", "farming_hops_patch_1", HOPS, 2575, 3104),
    Patch("entrana_hops", "farming_hops_patch_2", HOPS, 2810, 3336),
    Patch("lumbridge_hops", "farming_hops_patch_3", HOPS, 3229, 3315),
    Patch("mcgrubor_hops", "farming_hops_patch_4", HOPS, 2666, 3525),
    Patch("aldarin_hops", "farming_hops_patch_5", HOPS, 1365, 2939),
    # bushes
    Patch("champs_bush", "farming_bush_patch_1", BUSH, 3181, 3357),
    Patch("rimmington_bush", "farming_bush_patch_2", BUSH, 2940, 3221),
    Patch("etceteria_bush", "farming_bush_patch_3", BUSH, 2591, 3863),
    Patch("ardougne_bush", "farming_bush_patch_4", BUSH, 2617, 3225),
    Patch("guild_bush", "farming_bush_patch_5", BUSH, 1260, 3733),
    # trees
    Patch("taverley_tree", "farming_tree_patch_1", TREE, 2936, 3438),
    Patch("falador_tree", "farming_tree_patch_2", TREE, 3004, 3373),
    Patch("varrock_tree", "farming_tree_patch_3", TREE, 3228, 3458),
    Patch("lumbridge_tree", "farming_tree_patch_4", TREE, 3193, 3231),
    Patch("stronghold_tree", "farming_tree_patch_5", TREE, 2436, 3415),
    Patch("guild_tree", "farming_tree_patch_6", TREE, 1232, 3736),
    Patch("nemus_tree", "farming_tree_patch_7", TREE, 1366, 3321),
    # fruit trees
    Patch("stronghold_fruit", "farming_fruit_tree_patch_1", FRUIT, 2475, 3445),
    Patch("maze_fruit", "farming_fruit_tree_patch_2", FRUIT, 2489, 3179),
    Patch("brimhaven_fruit", "farming_fruit_tree_patch_3", FRUIT, 2764, 3212),
    Patch("catherby_fruit", "farming_fruit_tree_patch_4", FRUIT, 2860, 3433),
    Patch("lletya_fruit", "farming_fruit_tree_patch_5", FRUIT, 2346, 3161),
    Patch("guild_fruit", "farming_fruit_tree_patch_6", FRUIT, 1242, 3758),
    Patch("kastori_fruit", "farming_fruit_tree_patch_7", FRUIT, 1350, 3057),
    # hardwood (Fossil Island)
    Patch("hardwood_w", "farming_hardwood_tree_patch_3", HARDWOOD, 3702, 3837),
    Patch("hardwood_mid", "farming_hardwood_tree_patch_2", HARDWOOD, 3708, 3833),
    Patch("hardwood_e", "farming_hardwood_tree_patch_1", HARDWOOD, 3715, 3835),
    # varlamore: Locus Oasis (Avium Savannah)
    Patch("locus_hardwood", "farming_hardwood_tree_patch_4", HARDWOOD, 1687, 2972),
    # Anglers' Retreat (Sailing 51)
    Patch("anglers_hardwood", "farming_hardwood_tree_patch_5", HARDWOOD, 2471, 2703),
    # giant seaweed (underwater)
    Patch("seaweed_n", "farming_seaweed_patch_1", SEAWEED, 3733, 10273),
    Patch("seaweed_s", "farming_seaweed_patch_2", SEAWEED, 3733, 10267),
    # singles
    Patch("alkharid_cactus", "farming_cactus_patch", CACTUS, 3315, 3202),
    Patch("guild_cactus", "farming_cactus_patch_2", CACTUS, 1264, 3747),
    Patch("canifis_mushroom", "farming_mushroom_patch", MUSHROOM, 3451, 3472),
    Patch("draynor_belladonna", "farming_belladonna_patch", BELLADONNA, 3086, 3354),
    Patch("taibwo_calquat", "farming_calquat_tree_patch", CALQUAT, 2796, 3101),
    Patch("auburnvale_belladonna", "farming_belladonna_patch_2", BELLADONNA, 1450, 3354),
    Patch("kastori_calquat", "farming_calquat_tree_patch_2", CALQUAT, 1367, 3032),
    Patch("summershore_calquat", "farming_calquat_tree_patch_3", CALQUAT, 3128, 2405),
]


# ── the compost bin table ──────────────────────────────────────────
# FarmingPatch locations. All six are 15-slot bins with an identical
# 203-child multiloc.
# Every bin below reads farming_transmit_e EXCEPT Prifddinas
# (farming_transmit_d) — checked against the co-visible patches at each
# site, which use a/b (allotments), c (flower) and d (herb), so no bin
# ever shares a transmit varbit with a patch the player can see at the
# same time.
BIN_PATCHES = [
    Patch("falador_compost", "farming_compost_bin_1", COMPOST_BIN, 3056, 3312),
    Patch("catherby_compost", "farming_compost_bin_2", COMPOST_BIN, 2804, 3464),
    Patch("phasmatys_compost", "farming_compost_bin_3", COMPOST_BIN, 3610, 3522),
    Patch("ardougne_compost", "farming_compost_bin_4", COMPOST_BIN, 2661, 3375),
    Patch("kourend_compost", "farming_compost_bin_5", COMPOST_BIN, 1730, 3558),
    Patch("prifddinas_compost", "farming_compost_bin_6", COMPOST_BIN, 3287, 6100),
    Patch("ortus_compost", "farming_compost_bin_7", COMPOST_BIN, 1586, 3099),
]

# The big bin is a 30-slot variant in the Farming Guild. Same state
# machine as the standard bins, wider value arrays (BIG_BIN_VALUES),
# 50 ash instead of 25. farming_compost_bin_7 (loc 50694) is the
BIG_BIN_PATCHES = [
    Patch("guild_bigbin", "farming_compost_bigbin_guild", COMPOST_BIN, 1272, 3730),
]
