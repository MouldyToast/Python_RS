"""
content/skills/woodcutting/woodcutting_defs.py — the Woodcutting tables.

PURE DATA. No logic, no engine imports. This is what makes the generic
table validator (tests/skills/test_skill_tables.py) possible and what
lets the table be reviewed against the wiki without reading any code.

Ported from rsmod content/skills/woodcutting/configs/{TreeLocs,
WoodcuttingAxes,WoodcuttingRates}.kt. All 74 tree/stump sym pairs were
machine-checked against rev-239 dump.loc — every one resolves, zero
missing. The tier functions below are rsmod's, one-for-one.

Axe level requirements are NOT listed here: they come from the cache.
param_23 on dump.obj is the level requirement (bronze 0->1, steel 6,
mithril 21, adamant 31, rune 41, dragon 61, crystal 71 — verified
against the live game's numbers). Only blessed_axe lacks it, so it is
the single hardcoded exception, matching rsmod's note.
"""

from api.skills.gathering_loc import GatherNode, GatherTool

# ── axes ───────────────────────────────────────────────────────────
# (sym, woodcutting_anim). Level requirement is read from obj param_23
# at registration; LEVEL_OVERRIDE covers the one axe missing the param.
AXES = [
    GatherTool("bronze_axe",      anim=879),
    GatherTool("iron_axe",        anim=877),
    GatherTool("steel_axe",       anim=875),
    GatherTool("black_axe",       anim=873),
    GatherTool("mithril_axe",     anim=871),
    GatherTool("adamant_axe",     anim=869),
    GatherTool("anma_axe",        anim=5383, level=35),   # blessed axe,
                                                          # no param_23
    GatherTool("rune_axe",        anim=867),
    GatherTool("trail_gilded_axe", anim=8303),            # gilded axe
    GatherTool("dragon_axe",      anim=2846),
    GatherTool("trailblazer_axe_no_infernal",             # dragon axe (or)
                                  anim=2846),
    GatherTool("3a_axe",          anim=7264),             # 3rd age axe
    GatherTool("infernal_axe",    anim=2117),
    GatherTool("trailblazer_axe", anim=2117),             # infernal axe (or)
    GatherTool("crystal_axe",     anim=8324),
]

# ── success rates ──────────────────────────────────────────────────
# {axe_sym: (low, high)} per tree tier, from WoodcuttingRates.kt.
#
# NOTE `high` legitimately exceeds 255 (up to 800). The pair is NOT a
# 0..255 percentage — it is the (level-1, level-99) weight pair fed to
# success_rate(), which saturates above 1.0. A validator asserting
# high <= 255 would false-fail every tier here.
# Cache sym names, NOT rsmod's. rsmod calls these gilded_axe /
# 3rd_age_axe / dragon_axe_or / infernal_axe_or; dump.obj does not.
# Verified against osrs-dumps symbols/obj.sym.
_AXE_ORDER = ["bronze_axe", "iron_axe", "steel_axe", "black_axe",
              "mithril_axe", "adamant_axe", "rune_axe",
              "trail_gilded_axe",
              "dragon_axe", "trailblazer_axe_no_infernal", "3a_axe",
              "infernal_axe", "trailblazer_axe", "crystal_axe"]


def _rates(*pairs):
    """14 (low, high) pairs in _AXE_ORDER -> {axe_sym: (low, high)}."""
    assert len(pairs) == len(_AXE_ORDER), "rate row must cover every axe"
    return dict(zip(_AXE_ORDER, pairs))


RATES = {
    "regular":  _rates((64, 200), (96, 300), (128, 400), (144, 450),
                       (160, 500), (192, 600), (224, 700), (224, 700),
                       (240, 750), (240, 750), (240, 750), (240, 750),
                       (240, 750), (250, 800)),
    "oak":      _rates((32, 100), (48, 150), (64, 200), (72, 225),
                       (80, 250), (96, 300), (112, 350), (112, 350),
                       (120, 375), (120, 375), (120, 375), (120, 375),
                       (120, 375), (120, 375)),
    "willow":   _rates((16, 50), (24, 75), (32, 100), (36, 112),
                       (40, 125), (48, 150), (56, 175), (56, 175),
                       (60, 187), (60, 187), (60, 187), (60, 187),
                       (60, 187), (60, 187)),
    "teak":     _rates((15, 46), (23, 70), (31, 93), (35, 102),
                       (39, 117), (47, 140), (55, 164), (55, 164),
                       (60, 190), (60, 190), (60, 190), (60, 190),
                       (60, 190), (60, 200)),
    "maple":    _rates((8, 25), (12, 37), (16, 50), (18, 56),
                       (20, 62), (24, 75), (28, 87), (28, 87),
                       (30, 93), (30, 93), (30, 93), (30, 93),
                       (30, 93), (30, 93)),
    "arctic":   _rates((6, 30), (8, 44), (11, 60), (13, 67),
                       (14, 74), (17, 90), (20, 104), (20, 104),
                       (21, 112), (21, 112), (21, 112), (21, 112),
                       (21, 112), (21, 112)),
    "mahogany": _rates((8, 25), (12, 38), (16, 50), (18, 54),
                       (20, 63), (25, 75), (29, 88), (29, 88),
                       (34, 94), (34, 94), (34, 94), (34, 94),
                       (34, 94), (36, 97)),
    "yew":      _rates((4, 12), (6, 19), (8, 25), (9, 28),
                       (10, 31), (12, 37), (14, 44), (14, 44),
                       (15, 47), (15, 47), (15, 47), (15, 47),
                       (15, 47), (15, 47)),
    "magic":    _rates((2, 6), (3, 9), (4, 12), (5, 13),
                       (5, 15), (6, 18), (7, 21), (7, 21),
                       (7, 22), (7, 22), (7, 22), (7, 22),
                       (7, 22), (7, 22)),
    "redwood":  _rates((2, 6), (3, 9), (4, 12), (4, 14),
                       (5, 15), (6, 18), (7, 21), (7, 21),
                       (7, 30), (7, 30), (7, 30), (7, 30),
                       (7, 30), (8, 35)),
    "hollow":   _rates((18, 26), (28, 40), (36, 54), (42, 57),
                       (46, 68), (59, 81), (64, 94), (64, 94),
                       (67, 101), (67, 101), (67, 101), (67, 101),
                       (67, 101), (67, 101)),
}


# ── tiers ──────────────────────────────────────────────────────────
# One function per tier, exactly as rsmod's TreeLocs.kt. Each tree
# below is then one line. 74 trees, 16 tiers.
#
# deplete_chance semantics are rsmod's and are counter-intuitive:
#     deplete = success and rng.randint(1, 255) > deplete_chance
# so 0 means "deplete on EVERY success" (regular trees) and a HIGHER
# number means the tree survives more often. Kept as-is rather than
# renamed, so this table diffs cleanly against TreeLocs.kt.
#
# despawn_time and deplete_chance are mutually exclusive: a tree with
# despawn_time uses the shared active-cutting-time timer instead of a
# per-log roll. rsmod's config test asserts this and so does ours.

def _regular(loc, stump, product="logs"):
    return GatherNode(loc=loc, depleted=stump, level=1, xp=25.0,
                      product=product, respawn=(60, 100),
                      deplete_chance=0, rates=RATES["regular"])

def _dead(loc, stump):     return _regular(loc, stump)
def _evergreen(loc, stump): return _regular(loc, stump)
def _jungle(loc, stump):   return _regular(loc, stump)
def _burnt(loc, stump):    return _regular(loc, stump, "charcoal")

def _oak(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=15, xp=37.5,
                      product="oak_logs", respawn=15, despawn_time=45,
                      rates=RATES["oak"])

def _willow(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=30, xp=67.5,
                      product="willow_logs", respawn=15, despawn_time=50,
                      rates=RATES["willow"])

def _teak(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=35, xp=85.0,
                      product="teak_logs", respawn=16, despawn_time=50,
                      rates=RATES["teak"])

def _juniper(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=42, xp=35.0,
                      product="juniper_logs", respawn=15,
                      deplete_chance=16, rates=RATES["regular"])

def _hollow(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=45, xp=82.5,
                      product="hollow_bark", respawn=43, despawn_time=60,
                      rates=RATES["hollow"])

def _maple(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=45, xp=100.0,
                      product="maple_logs", respawn=60, despawn_time=100,
                      rates=RATES["maple"])

def _mahogany(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=50, xp=125.0,
                      product="mahogany_logs", respawn=15,
                      despawn_time=100, rates=RATES["mahogany"])

def _arctic(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=54, xp=40.0,
                      product="arctic_pine_log", respawn=15,
                      despawn_time=140, rates=RATES["arctic"])

def _yew(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=60, xp=175.0,
                      product="yew_logs", respawn=100, despawn_time=190,
                      rates=RATES["yew"])

def _magic(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=75, xp=250.0,
                      product="magic_logs", respawn=200,
                      despawn_time=390, rates=RATES["magic"])

def _redwood(loc, stump):
    return GatherNode(loc=loc, depleted=stump, level=90, xp=380.0,
                      product="redwood_logs", respawn=200,
                      despawn_time=440, rates=RATES["redwood"])


# ── the table ──────────────────────────────────────────────────────
# 74 trees. Adding one is a single line; no code changes anywhere.
TREES = [
    # --- regular -------------------------------------------------
    _regular("achey_tree", "achey_tree_stump", "achey_tree_logs"),
    _regular("avium_tree_1", "avium_tree_1_stump"),
    _regular("avium_tree_2", "avium_tree_2_stump"),
    _regular("avium_tree_dark", "avium_tree_dark_stump"),
    _regular("lighttree", "treestump2_light"),
    _regular("lighttree2", "treestump2_light"),
    _regular("pest_tree", "treestump2"),
    _regular("pest_tree2", "treestump2"),
    _regular("prif_outside_tree_normal_1", "prif_outside_tree_normal_1_stump"),
    _regular("prif_outside_tree_normal_2", "prif_outside_tree_normal_1_stump"),
    _regular("prif_tree_normal_1", "prif_tree_normal_1_stump"),
    _regular("prif_tree_normal_2", "prif_tree_normal_2_stump"),
    _regular("regicide_tree_large", "regicide_tree_stump"),
    _regular("regicide_tree_large2", "regicide_tree_stump"),
    _regular("regicide_tree_large3", "regicide_tree_stump"),
    _regular("regicide_tree_small", "regicide_tree_stump_small"),
    _regular("snowtree1", "evergreen_large_stump"),
    _regular("snowtree2", "evergreen_large_stump"),
    _regular("snowtree3", "evergreen_large_stump"),
    _regular("tree", "treestump2"),
    _regular("tree2", "treestump2"),
    _regular("tree3", "treestump2"),
    _regular("tree4", "treestump2"),
    _regular("tree_normal_default01", "tree_normal_stump01"),
    _regular("tree_update_1", "tree_update_1_stump"),
    _regular("tree_update_2", "tree_update_2_stump"),
    # --- dead ----------------------------------------------------
    _dead("deadtree1", "deadtree1_large_stump"),
    _dead("deadtree1_large", "deadtree1_large_stump"),
    _dead("deadtree2", "deadtree2_stump"),
    _dead("deadtree2_dark", "deadtree2_stump_dark"),
    _dead("deadtree2_snowy", "deadtree2_stump_snow"),
    _dead("deadtree2_swamp", "deadtree2_stump_swamp"),
    _dead("deadtree3", "deadtree3_stump"),
    _dead("deadtree4", "deadtree4_stump"),
    _dead("deadtree6", "deadtree6_stump"),
    _dead("deadtree_burnt", "deadtree2_stump_dark"),
    _dead("fai_varrock_dead_tree", "fai_varrock_dead_tree_stump"),
    _dead("lightdeadtree1", "deadtree1_light_stump"),
    _dead("mdaughter_passable_tree", "mdaughter_passable_tree_stump"),
    # --- burnt ---------------------------------------------------
    _burnt("fossil_deadtree_large1", "fossil_deadtree_large1_stump"),
    _burnt("fossil_deadtree_small1", "fossil_deadtree_small1_stump"),
    # --- evergreen -----------------------------------------------
    _evergreen("evergreen", "treestump2"),
    _evergreen("evergreen_large", "evergreen_large_stump"),
    _evergreen("evergreen_snowy_large", "evergreen_large_stump"),
    _evergreen("evergreen_vsnowy_large", "evergreen_large_stump"),
    # --- jungle --------------------------------------------------
    _jungle("mm_bush_kharazi_jungle_tree1", "mm_bush_kharazi_jungle_tree1_stump"),
    _jungle("mm_bush_kharazi_jungle_tree2", "mm_bush_kharazi_jungle_tree2_stump"),
    # --- oak -----------------------------------------------------
    _oak("oaktree", "oaktree_stump"),
    _oak("tree_oak_default01", "tree_oak_stump01"),
    # --- willow --------------------------------------------------
    _willow("willow_tree2", "willow_tree2or3or4_stump"),
    _willow("willow_tree3", "willow_tree2or3or4_stump"),
    _willow("willow_tree4", "willow_tree2or3or4_stump"),
    _willow("willowtree", "willow_tree_stump_new"),
    # --- teak ----------------------------------------------------
    _teak("prif_teaktree", "prif_teak_stump"),
    _teak("teaktree", "teak_stump"),
    _teak("teaktree_update", "teaktree_update_stump"),
    # --- juniper -------------------------------------------------
    _juniper("mature_juniper_tree", "mature_juniper_tree_stump"),
    # --- hollow --------------------------------------------------
    _hollow("hollow_tree", "hollow_tree_stump"),
    _hollow("hollow_tree_big", "hollow_tree_stump_big"),
    # --- maple ---------------------------------------------------
    _maple("mapletree", "maple_tree_stump_new"),
    _maple("mapletree_update", "mapletree_update_stump"),
    _maple("prif_mapletree", "prif_mapletree_stump"),
    # --- mahogany ------------------------------------------------
    _mahogany("mahoganytree", "mahogany_stump"),
    _mahogany("mahoganytree_update", "mahoganytree_update_stump"),
    _mahogany("prif_mahoganytree", "prif_mahogany_stump"),
    # --- arctic --------------------------------------------------
    _arctic("arctic_pine", "arctic_pine_tree_stump"),
    # --- yew -----------------------------------------------------
    _yew("deadman_yewtree_insurancestall", "yew_tree_stump_new"),
    _yew("prif_yewtree", "prif_yewtree_stump"),
    _yew("tree_yew_default01", "tree_yew_stump01"),
    _yew("yewtree", "yew_tree_stump_new"),
    _yew("yewtree_update", "yewtree_update_stump"),
    # --- magic ---------------------------------------------------
    _magic("magictree", "magic_tree_stump_new"),
    # --- redwood -------------------------------------------------
    _redwood("redwoodtree_l", "redwoodtree_l_cut"),
    _redwood("redwoodtree_r", "redwoodtree_r_cut"),
]
