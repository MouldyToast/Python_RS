"""
content/skills/mining/mining_defs.py — the Mining tables.

PURE DATA. No logic, no engine imports. Same contract as
woodcutting_defs.py: reviewable against the source table without
reading any code.

Ported from OpenRune-Server (rsmod has no mining):
    or-cache .../dev/openrune/tables/skills/Mining.kt   (the rock table)
    content/skills/mining/scripts/Mining.kt             (mechanics)
OpenRune stores XP in fine precision (x10, PlayerStatMap
.XP_FINE_PRECISION = 10); every xp below is already divided out, e.g.
copper 175 -> 17.5. All values spot-check against the wiki (iron 35,
coal 50, runite 125, amethyst 240).

Every loc/obj sym was machine-checked against rev-239 osrs-dumps
(loc.sym / obj.sym / dump.loc): 95 rock locs, 22 depleted forms, 22
pickaxes — zero missing. dump.loc confirms every rock in this table
carries its gather verb on op1 ("Mine", except the Dense runestone's
"Chip"), so op1-only registration covers the whole table. rev-239 has
NO Prospect op on rocks (removed from the live game) — there is no op2
to support.

Additions over OpenRune's table, found by sweeping all 233 op1=Mine
locs in rev-239 dump.loc (each is a plain variant of a family already
in the table — same product, level, xp):
    * prif_mine_* — the eight Trahaearn (Prifddinas) mine rocks
    * lotr_mine_wall_* — the 28 Dorgeshuun ore veins, each mapped to
      its positional depleted form (_l/_mid/_r/_single)
    * newbie*/tut2_* — the Lumbridge-tutor and Tutorial Island rocks
    * the four Varlamore infernal-shale rocks are mapped 1:1 to their
      OWN numbered empties (51485->51486 ... 51491->51492); OpenRune
      collapses all four onto one empty, which the rev-239 id pairing
      shows is wrong.

Deliberately NOT in the table (deferred, will surface in ::skillgaps):
gem rocks (random product needs a product-roll hook), Motherlode Mine,
Guardians of the Rift, shooting stars, Zalcano, Camdozaal barronite,
the Gauntlet, and quest rubble/blockages. Content layers deferred with
them: gem side-drops on ore rolls, mining gloves, Varrock armour,
celestial ring, sulphur facemask requirement.

Pickaxe level requirements are NOT listed here: they come from the
cache. param_23 on dump.obj is the level requirement, verified present
on ALL 22 pickaxes (bronze/iron 0->1, steel 6, black 11, mithril 21,
adamant 31, rune 41, gilded 41, dragon-tier 61, crystal-tier 71) — no
override needed anywhere, unlike Woodcutting's blessed axe.

Mining anims verified against rev-239 seq.sym one-for-one
(human_mining_<pickaxe> entries). Wall-mining variants
(human_mining_*_wall, sang_mining_wall_*) exist in the cache but are a
cosmetic layer this table skips: one anim per pickaxe.
"""

from api.skills.gathering_loc import GatherNode, GatherTool

# ── pickaxes ───────────────────────────────────────────────────────
# (sym, mining_anim). Level requirement is read from obj param_23 at
# registration. Anim ids are the rev-239 human_mining_* seqs.
# Ornament/empty variants share their base pickaxe's anim id family;
# each id below is that variant's OWN seq (e.g. dragon 7139 vs
# dragon (or kit) 642 vs dragon (or, Zalcano) 8346).
PICKAXES = [
    GatherTool("bronze_pickaxe",       anim=625),
    GatherTool("iron_pickaxe",         anim=626),
    GatherTool("steel_pickaxe",        anim=627),
    GatherTool("black_pickaxe",        anim=3873),
    GatherTool("mithril_pickaxe",      anim=629),
    GatherTool("adamant_pickaxe",      anim=628),
    GatherTool("rune_pickaxe",         anim=624),
    GatherTool("trail_gilded_pickaxe", anim=8313),   # gilded (rune tier)
    GatherTool("dragon_pickaxe",       anim=7139),
    GatherTool("dragon_pickaxe_pretty", anim=642),   # dragon (or kit)
    GatherTool("zalcano_pickaxe",      anim=8346),   # dragon (or, Zalcano)
    GatherTool("trailblazer_pickaxe_no_infernal",    # dragon (trailblazer)
                                       anim=8887),
    GatherTool("trailblazer_reloaded_pickaxe_no_infernal",
                                       anim=11833),
    GatherTool("3a_pickaxe",           anim=7283),   # 3rd age
    GatherTool("infernal_pickaxe",     anim=4482),
    GatherTool("infernal_pickaxe_empty", anim=4482), # uncharged, still
                                                     # dragon-tier speed
    GatherTool("trailblazer_pickaxe",  anim=11831),  # infernal (or)
    GatherTool("trailblazer_pickaxe_empty", anim=11831),
    GatherTool("trailblazer_reloaded_pickaxe", anim=11832),
    GatherTool("trailblazer_reloaded_pickaxe_empty", anim=11832),
    GatherTool("crystal_pickaxe",      anim=8347),
    GatherTool("crystal_pickaxe_inactive", anim=8347),
]

_PICKAXE_ORDER = [tool.obj for tool in PICKAXES]


# ── success rates ──────────────────────────────────────────────────
# UNLIKE Woodcutting, mining success rates are per-ROCK, not
# per-pickaxe: OpenRune's table carries one (low, high) pair per rock
# (Mining.kt successRateLow/High) and rolls it regardless of pickaxe.
# The dict-per-node shape is kept so a future per-pickaxe upgrade (the
# wiki lists differentiated curves) is a pure table edit.
#
# NOTE low may legitimately be NEGATIVE (nickel -1, amethyst -18) —
# it is the interpolation anchor at level 1, and these rocks are only
# minable from level 74/92 where the interpolated rate is positive.
# 256/256 (soft clay, essence) saturates to always-succeed. A
# validator asserting 0 <= low or high <= 255 would false-fail here.

def _rates(low, high):
    """One (low, high) pair fanned out to every pickaxe."""
    return {sym: (low, high) for sym in _PICKAXE_ORDER}


RATE_CLAY       = _rates(128, 400)
RATE_COPPER_TIN = _rates(100, 350)
RATE_BLURITE    = _rates(90, 350)
RATE_IRON       = _rates(96, 350)
RATE_SILVER     = _rates(25, 200)
RATE_LEAD       = _rates(110, 255)
RATE_COAL       = _rates(16, 100)
RATE_GOLD       = _rates(7, 75)
RATE_MITHRIL    = _rates(4, 50)
RATE_LOVAKITE   = _rates(2, 50)
RATE_ADAMANT    = _rates(2, 25)
RATE_NICKEL     = _rates(-1, 25)
RATE_RUNITE     = _rates(1, 18)
RATE_AMETHYST   = _rates(-18, 10)
RATE_ALWAYS     = _rates(256, 256)      # soft clay, essence
RATE_LIMESTONE  = _rates(100, 350)
RATE_ASH        = _rates(50, 200)
RATE_SANDSTONE  = _rates(50, 200)
RATE_SULPHUR    = _rates(40, 180)
RATE_GRANITE    = _rates(40, 180)
RATE_RUBIUM     = _rates(30, 150)
RATE_LUNAR      = _rates(50, 150)
RATE_DAEYALT    = _rates(50, 200)
RATE_GEODE      = _rates(20, 100)
RATE_SALT       = _rates(50, 200)
RATE_ANCIENT    = _rates(20, 100)
RATE_SHALE      = _rates(15, 80)


# ── tiers ──────────────────────────────────────────────────────────
# One function per rock family, exactly as OpenRune's table rows.
# Each rock below is then one line.
#
# Depletion models (see GatherNode):
#   deplete_chance=0    OpenRune deplete mechanic 1 — every rock but
#                       the two below always depletes on success.
#   deplete_range       mechanic 2 — amethyst yields 2-3 before
#                       depleting.
#   deplete_chance=255  mechanic 3 (infinite) — essence never
#                       depletes; randint(1, 255) > 255 never fires.
#                       These nodes are their own `depleted` form.

def _clay(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=1, xp=5.0,
                      product="clay", respawn=2,
                      deplete_chance=0, rates=RATE_CLAY)

def _copper(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=1, xp=17.5,
                      product="copper_ore", respawn=4,
                      deplete_chance=0, rates=RATE_COPPER_TIN)

def _tin(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=1, xp=17.5,
                      product="tin_ore", respawn=4,
                      deplete_chance=0, rates=RATE_COPPER_TIN)

def _blurite(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=10, xp=17.5,
                      product="blurite_ore", respawn=42,
                      deplete_chance=0, rates=RATE_BLURITE)

def _limestone(loc, empty="limestone_rock_noore"):
    return GatherNode(loc=loc, depleted=empty, level=10, xp=26.5,
                      product="limestone", respawn=6,
                      deplete_chance=0, rates=RATE_LIMESTONE)

def _iron(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=15, xp=35.0,
                      product="iron_ore", respawn=9,
                      deplete_chance=0, rates=RATE_IRON)

def _silver(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=20, xp=40.0,
                      product="silver_ore", respawn=100,
                      deplete_chance=0, rates=RATE_SILVER)

def _volcanic_ash(loc, empty="fossil_ashpile_empty"):
    return GatherNode(loc=loc, depleted=empty, level=22, xp=10.0,
                      product="fossil_volcanic_ash", respawn=50,
                      deplete_chance=0, rates=RATE_ASH)

def _lead(loc, empty="leadrock1_empty"):
    return GatherNode(loc=loc, depleted=empty, level=25, xp=40.5,
                      product="lead_ore", respawn=10,
                      deplete_chance=0, rates=RATE_LEAD)

def _coal(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=30, xp=50.0,
                      product="coal", respawn=50,
                      deplete_chance=0, rates=RATE_COAL)

def _sandstone(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=35, xp=30.0,
                      product="enakh_sandstone_tiny", respawn=6,
                      deplete_chance=0, rates=RATE_SANDSTONE)

def _gold(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=40, xp=65.0,
                      product="gold_ore", respawn=100,
                      deplete_chance=0, rates=RATE_GOLD)

def _sulphur(loc, empty="rocks2"):
    # TODO(mining-sulphur): the live game deals gas damage without
    # face protection; that check is a deferred content layer.
    return GatherNode(loc=loc, depleted=empty, level=42, xp=25.0,
                      product="lovakengj_sulphur", respawn=20,
                      deplete_chance=0, rates=RATE_SULPHUR)

def _granite(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=45, xp=50.0,
                      product="enakh_granite_tiny", respawn=6,
                      deplete_chance=0, rates=RATE_GRANITE)

def _rubium(loc, empty="rubiumrock1_empty"):
    return GatherNode(loc=loc, depleted=empty, level=48, xp=30.0,
                      product="rubium_splinters", respawn=50,
                      deplete_chance=0, rates=RATE_RUBIUM)

def _mithril(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=55, xp=80.0,
                      product="mithril_ore", respawn=200,
                      deplete_chance=0, rates=RATE_MITHRIL)

def _lunar(loc, empty="rocks2"):
    # Lunar Diplomacy stalagmites. xp=0 in OpenRune's table too;
    # stat_advance no-ops on xp <= 0.
    return GatherNode(loc=loc, depleted=empty, level=60, xp=0.0,
                      product="quest_lunar_magic_ore", respawn=100,
                      deplete_chance=0, rates=RATE_LUNAR)

def _daeyalt(loc, empty="daeyalt_stone_top"):
    return GatherNode(loc=loc, depleted=empty, level=60, xp=5.0,
                      product="daeyalt_shard", respawn=10,
                      deplete_chance=0, rates=RATE_DAEYALT)

def _lovakite(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=65, xp=60.0,
                      product="lovakite_ore", respawn=59,
                      deplete_chance=0, rates=RATE_LOVAKITE)

def _rubium_geode(loc, empty="rubiumdeposit1_empty"):
    return GatherNode(loc=loc, depleted=empty, level=68, xp=55.0,
                      product="rubium_geode", respawn=50,
                      deplete_chance=0, rates=RATE_GEODE)

def _adamantite(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=70, xp=95.0,
                      product="adamantite_ore", respawn=400,
                      deplete_chance=0, rates=RATE_ADAMANT)

def _softclay(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=70, xp=5.0,
                      product="softclay", respawn=2,
                      deplete_chance=0, rates=RATE_ALWAYS)

def _salt(loc, product):
    return GatherNode(loc=loc, depleted="my2arm_saltrock_empty",
                      level=72, xp=5.0, product=product, respawn=20,
                      deplete_chance=0, rates=RATE_SALT)

def _nickel(loc, empty="nickelrock1_empty"):
    return GatherNode(loc=loc, depleted=empty, level=74, xp=80.5,
                      product="nickel_ore", respawn=200,
                      deplete_chance=0, rates=RATE_NICKEL)

def _ancient_essence(loc, empty="ancient_essence_rock_empty"):
    return GatherNode(loc=loc, depleted=empty, level=75, xp=13.5,
                      product="ancient_essence", respawn=40,
                      deplete_chance=0, rates=RATE_ANCIENT)

def _infernal_shale(loc, empty):
    return GatherNode(loc=loc, depleted=empty, level=78, xp=55.0,
                      product="infernal_shale", respawn=40,
                      deplete_chance=0, rates=RATE_SHALE)

def _runite(loc, empty="rocks2"):
    return GatherNode(loc=loc, depleted=empty, level=85, xp=125.0,
                      product="runite_ore", respawn=1200,
                      deplete_chance=0, rates=RATE_RUNITE)

def _amethyst(loc):
    # OpenRune deplete mechanic 2: 2-3 amethysts, then the crystal
    # depletes. Wall loc; ReachStrategy handles wall shapes already.
    return GatherNode(loc=loc, depleted="amethystrock_empty",
                      level=92, xp=240.0, product="amethyst",
                      respawn=125, deplete_range=(2, 3),
                      rates=RATE_AMETHYST)

def _essence(loc, level, xp, product):
    # OpenRune deplete mechanic 3: infinite. Own-depleted +
    # deplete_chance=255 is the driver's never-depletes idiom.
    return GatherNode(loc=loc, depleted=loc, level=level, xp=xp,
                      product=product, respawn=0,
                      deplete_chance=255, rates=RATE_ALWAYS)


# ── the table ──────────────────────────────────────────────────────
# 95 rocks. Adding one is a single line; no code changes anywhere.
ROCKS = [
    # --- clay ----------------------------------------------------
    _clay("clayrock1"),
    _clay("clayrock2"),
    _clay("lotr_mine_wall_clay_l",      "lotr_mine_wall_depleted_l"),
    _clay("lotr_mine_wall_clay_mid",    "lotr_mine_wall_depleted_mid"),
    _clay("lotr_mine_wall_clay_r",      "lotr_mine_wall_depleted_r"),
    _clay("lotr_mine_wall_clay_single", "lotr_mine_wall_depleted_single"),
    # --- copper --------------------------------------------------
    _copper("copperrock1"),
    _copper("copperrock2"),
    _copper("newbiecopperrock", "newbierocks1"),
    _copper("tut2_copperrock",  "tut2_empty_rock"),
    _copper("lotr_mine_wall_copper_l",      "lotr_mine_wall_depleted_l"),
    _copper("lotr_mine_wall_copper_mid",    "lotr_mine_wall_depleted_mid"),
    _copper("lotr_mine_wall_copper_r",      "lotr_mine_wall_depleted_r"),
    _copper("lotr_mine_wall_copper_single", "lotr_mine_wall_depleted_single"),
    # --- tin -----------------------------------------------------
    _tin("tinrock1"),
    _tin("tinrock2"),
    _tin("newbietinrock", "newbierocks1"),
    _tin("tut2_tinrock",  "tut2_empty_rock"),
    _tin("lotr_mine_wall_tin_l",      "lotr_mine_wall_depleted_l"),
    _tin("lotr_mine_wall_tin_mid",    "lotr_mine_wall_depleted_mid"),
    _tin("lotr_mine_wall_tin_r",      "lotr_mine_wall_depleted_r"),
    _tin("lotr_mine_wall_tin_single", "lotr_mine_wall_depleted_single"),
    # --- blurite -------------------------------------------------
    _blurite("blurite_rock_1"),
    _blurite("blurite_rock_2"),
    # --- limestone -----------------------------------------------
    _limestone("limestone_rock1"),
    _limestone("limestone_rock2"),
    _limestone("limestone_rock3"),
    # --- iron ----------------------------------------------------
    _iron("ironrock1"),
    _iron("ironrock2"),
    _iron("prif_mine_ironrock1", "prif_mine_rocks1_empty"),
    _iron("lotr_mine_wall_iron_l",      "lotr_mine_wall_depleted_l"),
    _iron("lotr_mine_wall_iron_mid",    "lotr_mine_wall_depleted_mid"),
    _iron("lotr_mine_wall_iron_r",      "lotr_mine_wall_depleted_r"),
    _iron("lotr_mine_wall_iron_single", "lotr_mine_wall_depleted_single"),
    # --- silver --------------------------------------------------
    _silver("silverrock1"),
    _silver("silverrock2"),
    _silver("prif_mine_silverrock1", "prif_mine_rocks1_empty"),
    # --- volcanic ash --------------------------------------------
    _volcanic_ash("fossil_ashpile"),
    # --- lead ----------------------------------------------------
    _lead("leadrock1"),
    # --- coal ----------------------------------------------------
    _coal("coalrock1"),
    _coal("coalrock2"),
    _coal("prif_mine_coalrock1", "prif_mine_rocks1_empty"),
    _coal("lotr_mine_wall_coal_l",      "lotr_mine_wall_depleted_l"),
    _coal("lotr_mine_wall_coal_mid",    "lotr_mine_wall_depleted_mid"),
    _coal("lotr_mine_wall_coal_r",      "lotr_mine_wall_depleted_r"),
    _coal("lotr_mine_wall_coal_single", "lotr_mine_wall_depleted_single"),
    # --- sandstone -----------------------------------------------
    _sandstone("enakh_sandstone_rocks"),
    # --- gold ----------------------------------------------------
    _gold("goldrock1"),
    _gold("goldrock2"),
    _gold("prif_mine_goldrock1", "prif_mine_rocks1_empty"),
    # --- volcanic sulphur ----------------------------------------
    _sulphur("sulphur_rock_01"),
    _sulphur("sulphur_rock_02"),
    _sulphur("sulphur_rock_03"),
    # --- granite -------------------------------------------------
    _granite("enakh_granite_rocks"),
    # --- rubium --------------------------------------------------
    _rubium("rubiumrock1"),
    # --- mithril -------------------------------------------------
    _mithril("mithrilrock1"),
    _mithril("mithrilrock2"),
    _mithril("prif_mine_mithrilrock1", "prif_mine_rocks1_empty"),
    _mithril("lotr_mine_wall_mithril_l",      "lotr_mine_wall_depleted_l"),
    _mithril("lotr_mine_wall_mithril_mid",    "lotr_mine_wall_depleted_mid"),
    _mithril("lotr_mine_wall_mithril_r",      "lotr_mine_wall_depleted_r"),
    _mithril("lotr_mine_wall_mithril_single", "lotr_mine_wall_depleted_single"),
    # --- lunar (quest) -------------------------------------------
    _lunar("lunar_mine_stalagmite_twin"),
    _lunar("lunar_mine_stalagmite_small"),
    # --- daeyalt -------------------------------------------------
    _daeyalt("daeyalt_stone_top_active"),
    # --- lovakite ------------------------------------------------
    _lovakite("lovakite_rock1"),
    _lovakite("lovakite_rock2"),
    # --- rubium geode --------------------------------------------
    _rubium_geode("rubiumdeposit1"),
    # --- adamantite ----------------------------------------------
    _adamantite("adamantiterock1"),
    _adamantite("adamantiterock2"),
    _adamantite("prif_mine_adamantiterock1", "prif_mine_rocks1_empty"),
    _adamantite("lotr_mine_wall_adamant_l",      "lotr_mine_wall_depleted_l"),
    _adamantite("lotr_mine_wall_adamant_mid",    "lotr_mine_wall_depleted_mid"),
    _adamantite("lotr_mine_wall_adamant_r",      "lotr_mine_wall_depleted_r"),
    _adamantite("lotr_mine_wall_adamant_single", "lotr_mine_wall_depleted_single"),
    # --- soft clay -----------------------------------------------
    _softclay("softclayrock1"),
    _softclay("softclayrock2"),
    _softclay("prif_mine_softclayrock1", "prif_mine_rocks1_empty"),
    # --- salt ----------------------------------------------------
    _salt("my2arm_saltrock_red",     "red_salt"),
    _salt("my2arm_saltrock_blue",    "blue_salt"),
    _salt("my2arm_saltrock_green",   "green_salt"),
    _salt("my2arm_saltrock_special", "basalt"),
    # --- nickel --------------------------------------------------
    _nickel("nickelrock1"),
    # --- ancient essence -----------------------------------------
    _ancient_essence("ancient_essence_rock_active"),
    # --- infernal shale (per-rock numbered empties) --------------
    _infernal_shale("varlamore_mining_rock",   "varlamore_mining_rock_empty"),
    _infernal_shale("varlamore_mining_rock02", "varlamore_mining_rock_empty02"),
    _infernal_shale("varlamore_mining_rock03", "varlamore_mining_rock_empty03"),
    _infernal_shale("varlamore_mining_rock04", "varlamore_mining_rock_empty04"),
    # --- runite --------------------------------------------------
    _runite("runiterock1"),
    _runite("runiterock2"),
    _runite("prif_mine_runiterock1", "prif_mine_rocks1_empty"),
    # --- amethyst ------------------------------------------------
    _amethyst("amethystrock1"),
    _amethyst("amethystrock2"),
    # --- essence (infinite) --------------------------------------
    # Rune essence. blankrune = the rune essence obj.
    _essence("blankrunestone", level=1, xp=5.0, product="blankrune"),
    # Dense runestone. The ONLY minable loc in rev-239 carrying its
    # gather verb is arceuus_runestone_base_mine, and the verb is
    # op1="Chip" (the middle/top locs have no ops at all — OpenRune's
    # row targets arceuus_runestone_top_mine, which is unclickable in
    # rev-239). Infinite per OpenRune, so the base/middle/top visual
    # stack never needs a coordinated swap.
    _essence("arceuus_runestone_base_mine", level=38, xp=12.0,
             product="arceuus_essence_block"),
]
