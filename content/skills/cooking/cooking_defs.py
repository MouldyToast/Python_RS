"""
content/skills/cooking/cooking_defs.py — the Cooking tables.

PURE DATA. No logic, no engine imports. Same contract as
woodcutting_defs.py / mining_defs.py: reviewable against the source
table without reading any code. The two frozen dataclasses below are
schema, not behaviour.

Ported from OpenRune-Server (rsmod has no cooking):
    or-cache .../dev/openrune/tables/skills/Cooking.kt  (dbtable
        cooking_foods — level, xp, stop_burn_fire, stop_burn_range,
        low/high success weights, gauntlet flag, burnt product)
    content/skills/cooking/.../CookingEvents.kt         (mechanics:
        per-surface stop-burn, cape/gauntlet/range reductions, the
        low/high interpolated roll, 4-tick cook cadence)

This is the wiki-faithful burn model — per-surface "level at which you
stop burning" minus equipment/surface reductions, then the SAME
interpolated (low, high) roll every gathering skill uses
(api/skills/success_rate.stat_random) — NOT the Zenyte zip's flat
`burnLevel - level` percentage. The zip (offline_play_skills_v4,
skill_archive/cooking/) was used for coverage cross-checks only; where
its data disagrees with OpenRune (karambwan xp 180 vs 190, its custom
burn cap of 34%), OpenRune wins per the project's ground-truth order.

Every obj/loc sym below was machine-checked against rev-239 osrs-dumps
dump.obj / dump.loc — zero missing. Non-obvious sym spellings the check
surfaced (OpenRune's names do not always match the cache):
    * cooked shrimps        -> shrimp        (not "shrimps")
    * slimy eel             -> mort_slimey_eel / mort_slimey_eel_cooked
    * rainbow fish          -> hunting_raw_fish_special /
                               hunting_fish_special /
                               hunting_raw_fish_special_burnt
    * generic "Burnt fish"  -> burntfish1..burntfish5 (per family)

Additions over OpenRune's table (standard low/high, stop levels from
the wiki): slimy eel (28, 95xp, stop 58) and rainbow fish (35, 110xp,
stop 60).

fire_ok=False marks the range-only products — bread, every pie, pizza
and cake cannot be cooked on an open fire in the live game (wiki).
OpenRune registers them on fires anyway; the flag is this port's
correction. Stew and karambwan cook on either.

byproduct: obj returned on EVERY cook attempt, success or burn. Only
the cake uses it (the cake tin comes back either way on live — the
Zenyte source returns it on burn only, which is wrong).

PHASE-1 ADDITIONS (roadmap 1a-1e, every sym re-verified against
rev-239 dump.obj — the Zenyte ids all match this cache 1:1): the misc
meats (yak/ugthanki/roast bird/snails/crab), the range-only misc
(baked potato, scrambled egg, sweetcorn, fishcake, fried onions and
mushrooms, pitta), the no-burn oven warmers (burnt=None + msg — hot
water, nettle tea, the two cocktail heat steps), sinew (sinew=True on
the eligible meats; the plugin offers meat-or-sinew on ranges only,
Zenyte isCooking skips SINEW on fires), and poison karambwan
(KARAMBWAN_POISON below — below 30 Cooking it is the ONLY offer, at
30+ the menu shows cooked and poison side by side; roadmap 1e).
Rev-239 sym spellings the verification pass surfaced: sweetcorn's raw
sym is plain `sweetcorn` (cooked is `sweetcorn_cooked`), pitta dough
is `uncooked_pitta_bread`, chopped onion is `bowl_onion`, sliced
mushrooms `bowl_mushroom_raw`, crab meat is the hundred_pirate_
giant_crab family (cooked = the _5 five-bite form), snails are
snail_corpse1/2/3 = thin/lean/fat, sinew is `xbows_sinew`, and the
cocktail heat steps are aluft_shaker_*_preheat -> _heated (saturday)
/ -> drunk_dragon (dragon).

Still deliberately NOT in the table: the raids fish/bats (instanced,
burnt drops to the floor — roadmap 1f, deferred with CoX), kebab
assembly, and everything item-on-item (dough, pies, stew, wine,
churning, cocktails proper — roadmap phases 2-5, different drivers).

The 1b/1c rows are fire_ok=False per the roadmap's "range-cookable" /
"oven warming" grouping. Two of them are arguable on live (wiki says
sweetcorn and nettle-water also cook on fires) — flip those two
fire_ok flags if fire fidelity is wanted; the rest are firmly
range-only (bowl foods, potato, pitta, the oven warmers).

SURFACES: every general-purpose rev-239 loc carrying op1=Cook (from a
full dump.loc sweep — 56 hits), minus instanced/minigame ones
(Gauntlet ranges, the Tempoross shrine's "Cook-at", POH stoves whose
Cook sits on op2, sailing facility). Plus the two fire locs: fire
(26186, the classic firemaking product — carries NO ops in rev 239, so
it is reachable only via use-item-on-loc) and fire_cook (43476, the
modern fire WITH op1=Cook). burn_reduction is in stop-burn levels:
Lumbridge's Cook-o-matic and the Hosidius kitchen ranges take 5 off
every food's stop level (OpenRune RangeType). The Lumbridge range on
live requires Cook's Assistant for its perk — no quest system here, so
the perk is unconditional.

Anims verified against rsmod .data/symbols/seq.sym:
    896 human_cooking       (range)
    897 human_firecooking   (fire)
"""

from dataclasses import dataclass

__all__ = ["ANIM_FIRE", "ANIM_RANGE", "CAPE_SYMS", "CookFood",
           "CookSurface", "FOODS", "GAUNTLETS_SYM",
           "KARAMBWAN_CHOICE_LEVEL", "KARAMBWAN_POISON", "SINEW_SYM",
           "SURFACES"]

ANIM_RANGE = 896        # seq.sym: human_cooking
ANIM_FIRE = 897         # seq.sym: human_firecooking

# Cooking gauntlets: -6 stop-burn levels on flagged foods when worn.
GAUNTLETS_SYM = "gauntlets_of_cooking"
# Cooking cape (either form): never burn anything.
CAPE_SYMS = ("skillcape_cooking", "skillcape_cooking_trimmed",
             "skillcape_max")
# Sinew (obj 9436): the alternative product every sinew=True meat
# offers when cooked on a RANGE (never a fire — Zenyte isCooking).
# Same level/xp/burn row as the normal cook; only the product differs.
SINEW_SYM = "xbows_sinew"
# At this Cooking level the karambwan menu offers cooked AND poison;
# below it, poison is the only path (roadmap 1e / live rushed-cook).
KARAMBWAN_CHOICE_LEVEL = 30


@dataclass(frozen=True)
class CookFood:
    """One raw -> cooked/burnt recipe.

    stop_fire / stop_range: the Cooking level at which this food stops
    burning on that surface, BEFORE reductions (gauntlets -6, Lumbridge
    / Hosidius ranges -5). Below the reduced stop level, one
    success_rate(low, high, level) roll decides cooked vs burnt.

    burnt=None marks a food that can NEVER burn (the oven warmers) —
    the plugin skips the roll entirely, and the stop levels are 0 as
    belt-and-braces. msg replaces the generic success line (Zenyte's
    per-food message column: "You boil the water." etc). sinew=True
    meats additionally offer the sinew product on ranges.
    """
    raw: str
    cooked: str
    burnt: str
    level: int
    xp: float
    stop_fire: int
    stop_range: int
    low: int = 50
    high: int = 256
    gauntlets: bool = False     # cooking gauntlets apply here
    fire_ok: bool = True        # False = range-only (bread/pies/...)
    byproduct: str = None       # returned every attempt (cake -> tin)
    msg: str = None             # custom success message (warmers)
    sinew: bool = False         # range menu also offers sinew


@dataclass(frozen=True)
class CookSurface:
    """One cookable loc. kind picks the anim and the stop-burn column;
    burn_reduction subtracts from every food's stop level here."""
    loc: str
    kind: str                   # "fire" | "range"
    burn_reduction: int = 0


# ── foods ──────────────────────────────────────────────────────────
# (raw, cooked, burnt, level, xp, stop_fire, stop_range, ...)
# Order = level order; the fire/range Cook-op menu lists in this order.

FOODS = [
    # -- fish --
    CookFood("raw_shrimp", "shrimp", "burnt_shrimp", 1, 30, 34, 34),
    CookFood("raw_anchovies", "anchovies", "burntfish1", 1, 30, 34, 34),
    CookFood("raw_sardine", "sardine", "burntfish1", 1, 40, 38, 38),
    CookFood("raw_herring", "herring", "burntfish2", 5, 50, 41, 41),
    CookFood("raw_mackerel", "mackerel", "burntfish3", 10, 60, 45, 45),
    CookFood("raw_trout", "trout", "burntfish3", 15, 70, 49, 49),
    CookFood("raw_cod", "cod", "burntfish3", 18, 75, 52, 52),
    CookFood("raw_pike", "pike", "burntfish3", 20, 80, 64, 64),
    CookFood("raw_salmon", "salmon", "burntfish3", 25, 90, 58, 58),
    # Added over OpenRune — wiki: 28, 95xp, stops ~58.
    CookFood("mort_slimey_eel", "mort_slimey_eel_cooked", "burnt_eel",
             28, 95, 58, 58),
    CookFood("raw_tuna", "tuna", "burntfish4", 30, 100, 63, 63),
    # The proper cook, 30+. The rushed poison path is
    # KARAMBWAN_POISON below (same raw, so it cannot live in this
    # dict-keyed table); the plugin merges the two into one menu.
    CookFood("tbwt_raw_karambwan", "tbwt_cooked_karambwan",
             "tbwt_burnt_karambwan", 30, 190, 99, 99),
    # Added over OpenRune — wiki: 35, 110xp, stops 60.
    CookFood("hunting_raw_fish_special", "hunting_fish_special",
             "hunting_raw_fish_special_burnt", 35, 110, 60, 60),
    CookFood("raw_cave_eel", "cave_eel", "burnt_cave_eel", 38, 115, 74, 74),
    CookFood("raw_lobster", "lobster", "burnt_lobster", 40, 120, 74, 68,
             gauntlets=True),
    CookFood("raw_bass", "bass", "burntfish5", 43, 130, 80, 80),
    CookFood("raw_swordfish", "swordfish", "burnt_swordfish", 45, 140,
             86, 81, gauntlets=True),
    # stop == level: lava eels can never burn (OpenRune, matches live).
    CookFood("raw_lava_eel", "lava_eel", "burnt_eel", 53, 30, 53, 53),
    CookFood("raw_monkfish", "monkfish", "burnt_monkfish", 62, 150,
             92, 90, gauntlets=True),
    CookFood("raw_shark", "shark", "burnt_shark", 80, 210, 99, 94,
             gauntlets=True),
    CookFood("raw_seaturtle", "seaturtle", "burnt_seaturtle", 82, 211,
             99, 99, gauntlets=True),
    CookFood("raw_anglerfish", "anglerfish", "burnt_anglerfish", 84, 230,
             99, 99, gauntlets=True),
    CookFood("raw_dark_crab", "dark_crab", "burnt_dark_crab", 90, 215,
             99, 99, gauntlets=True),
    CookFood("raw_mantaray", "mantaray", "burnt_mantaray", 91, 216,
             99, 99, gauntlets=True),

    # -- meats -- (sinew=True: a range also offers sinew, roadmap 1d)
    CookFood("raw_chicken", "cooked_chicken", "burnt_chicken", 1, 30, 34, 34,
             sinew=True),
    CookFood("raw_beef", "cooked_meat", "burnt_meat", 1, 30, 34, 34,
             sinew=True),
    CookFood("raw_bear_meat", "cooked_meat", "burnt_meat", 1, 30, 34, 34,
             sinew=True),
    CookFood("raw_rat_meat", "cooked_meat", "burnt_meat", 1, 30, 34, 34,
             sinew=True),
    CookFood("raw_rabbit", "cooked_rabbit", "burnt_meat", 1, 30, 34, 34,
             sinew=True),
    # Same cooked product as beef (roadmap 1a). No sinew on yak.
    CookFood("yak_meat_raw", "cooked_meat", "burnt_meat", 1, 40, 30, 30),
    # stop 99: ugthanki never stops burning outright (Zenyte).
    CookFood("raw_ugthanki_meat", "cooked_ugthanki_meat", "burnt_meat",
             1, 40, 99, 99, sinew=True),
    CookFood("spit_raw_bird_meat", "spit_roasted_bird_meat",
             "spit_burned_bird_meat", 11, 66, 40, 40, sinew=True),
    # snail_corpse1/2/3 = thin/lean/fat (dump.obj names).
    CookFood("snail_corpse1", "snail_corpse_cooked1", "burnt_snail",
             12, 70, 42, 42, sinew=True),
    CookFood("snail_corpse2", "snail_corpse_cooked2", "burnt_snail",
             17, 80, 51, 51, sinew=True),
    CookFood("snail_corpse3", "snail_corpse_cooked3", "burnt_snail",
             22, 95, 63, 63, sinew=True),
    # Cooked crab is the _5 form (five-bite food family).
    CookFood("hundred_pirate_giant_crab_meat",
             "hundred_pirate_giant_crab_meat_5",
             "hundred_pirate_burned_giant_crab_meat",
             21, 100, 65, 65, sinew=True),

    # -- pots --
    CookFood("uncooked_stew", "stew", "burnt_stew", 25, 117, 58, 58),

    # -- range-only misc (roadmap 1b; sweetcorn's fire_ok is the one
    #    arguable flag here — see the header note) --
    CookFood("potato", "potato_baked", "potato_burnt", 7, 15, 33, 33,
             fire_ok=False),
    CookFood("bowl_egg_raw", "bowl_egg_scrambled", "bowl_egg_burnt",
             13, 50, 41, 41, fire_ok=False),
    CookFood("sweetcorn", "sweetcorn_cooked", "sweetcorn_burnt",
             28, 104, 58, 58, fire_ok=False),
    CookFood("hundred_pirate_raw_fishcake", "hundred_pirate_fishcake",
             "hundred_pirate_burned_fishcake", 31, 100, 70, 70,
             fire_ok=False),
    CookFood("bowl_onion", "bowl_onion_fried", "bowl_onion_burnt",
             42, 60, 80, 80, fire_ok=False),
    CookFood("bowl_mushroom_raw", "bowl_mushroom_fried",
             "bowl_mushroom_burnt", 46, 60, 81, 81, fire_ok=False),
    CookFood("uncooked_pitta_bread", "pitta_bread", "burnt_pitta_bread",
             58, 40, 75, 75, fire_ok=False),

    # -- oven warmers (roadmap 1c): burnt=None = can never burn;
    #    msg replaces the generic success line. The two cocktail heat
    #    steps are unreachable until Phase 5 makes the preheat shakers
    #    obtainable — harmless to carry now. --
    CookFood("bowl_water", "bowl_hot_water", None, 1, 0, 0, 0,
             fire_ok=False, msg="You boil the water."),
    CookFood("bowl_nettlewater", "bowl_nettletea", None, 20, 52, 0, 0,
             fire_ok=False,
             msg="You boil the water to make some nettle tea."),
    CookFood("aluft_shaker_drunk_dragon_preheat", "drunk_dragon", None,
             32, 0, 0, 0, fire_ok=False,
             msg="You briefly warm the drink in the oven."),
    CookFood("aluft_shaker_choc_saturday_preheat",
             "aluft_shaker_choc_saturday_heated", None,
             33, 0, 0, 0, fire_ok=False,
             msg="You briefly warm the drink in the oven."),

    # -- range-only: bread, pies, pizza, cake --
    CookFood("bread_dough", "bread", "burnt_bread", 1, 40, 34, 34,
             fire_ok=False),
    CookFood("uncooked_redberry_pie", "redberry_pie", "burnt_pie",
             10, 78, 50, 50, fire_ok=False),
    CookFood("uncooked_meat_pie", "meat_pie", "burnt_pie",
             20, 110, 50, 50, fire_ok=False),
    CookFood("uncooked_mud_pie", "mud_pie", "burnt_pie",
             29, 128, 50, 50, fire_ok=False),
    CookFood("uncooked_apple_pie", "apple_pie", "burnt_pie",
             30, 130, 50, 50, fire_ok=False),
    CookFood("uncooked_garden_pie", "garden_pie", "burnt_pie",
             34, 138, 68, 68, fire_ok=False),
    CookFood("uncooked_pizza", "plain_pizza", "burnt_pizza",
             35, 143, 68, 68, fire_ok=False),
    # Cake: the one food with its own success curve in OpenRune's
    # table (low 38, high 332), and the one byproduct user — the tin
    # comes back on success AND burn.
    CookFood("uncooked_cake", "cake", "burnt_cake", 40, 180, 74, 74,
             low=38, high=332, fire_ok=False, byproduct="cake_tin"),
    CookFood("uncooked_fish_pie", "fish_pie", "burnt_pie",
             47, 164, 80, 80, fire_ok=False),
    CookFood("uncooked_botanical_pie", "botanical_pie", "burnt_pie",
             52, 180, 85, 85, fire_ok=False),
    CookFood("uncooked_mushroom_pie", "mushroom_pie", "burnt_pie",
             60, 200, 90, 90, fire_ok=False),
    CookFood("uncooked_admiral_pie", "admiral_pie", "burnt_pie",
             70, 210, 94, 94, fire_ok=False),
    CookFood("uncooked_dragonfruit_pie", "dragonfruit_pie", "burnt_pie",
             73, 210, 97, 97, fire_ok=False),
    CookFood("uncooked_wild_pie", "wild_pie", "burnt_pie",
             85, 240, 99, 99, fire_ok=False),
    CookFood("uncooked_summer_pie", "summer_pie", "burnt_pie",
             95, 260, 99, 99, fire_ok=False),
]

# The rushed karambwan (roadmap 1e / Zenyte POISON_KARAMBWAN: level 1,
# 80 xp, burn column 99). Shares FOODS' karambwan raw, so it lives
# outside the dict-keyed table; the plugin resolves it separately and
# merges it into the menu — the ONLY offer below
# KARAMBWAN_CHOICE_LEVEL, the second offer at 30+.
KARAMBWAN_POISON = CookFood(
    "tbwt_raw_karambwan", "tbwt_poorly_cooked_karambwan",
    "tbwt_burnt_karambwan", 1, 80, 99, 99)


# ── surfaces ───────────────────────────────────────────────────────
# Every general-purpose op1=Cook loc in rev-239 dump.loc, plus the
# op-less classic fire. bind_verb only ever routes the ones that carry
# the op; the op-less fire is reached via use-item-on-loc (OPLOCT).

SURFACES = [
    # fires
    CookSurface("fire", "fire"),                    # 26186 — no ops
    CookSurface("fire_cook", "fire"),               # 43476 — op1=Cook
    CookSurface("tempoross_lobby_fire", "fire"),    # 41317 — op1=Cook

    # perked ranges — OpenRune RangeType.LUMBRIDGE / HOSIDIUS, -5.
    CookSurface("cooksquestrange", "range", burn_reduction=5),
    CookSurface("hos_cooking_range", "range", burn_reduction=5),
    CookSurface("hos_cooking_range_02", "range", burn_reduction=5),

    # standard ranges / stoves / ovens / cooking pots
    CookSurface("range", "range"),                  # 26182 — THE range
    CookSurface("fai_varrock_range", "range"),
    CookSurface("fai_varrock_range_with_pipe", "range"),
    CookSurface("fai_varrock_posh_stove", "range"),
    CookSurface("elf_village_range", "range"),
    CookSurface("rimmington_poor_range", "range"),
    CookSurface("newbierange", "range"),
    CookSurface("tut2_range", "range"),
    CookSurface("elid_clay_oven", "range"),
    CookSurface("fairy_range", "range"),
    CookSurface("100_dave_stove", "range"),
    CookSurface("swan_stove", "range"),
    CookSurface("ahoy_range", "range"),
    CookSurface("lunar_moonclan_cooker_small", "range"),
    CookSurface("lunar_pirate_cooking_range", "range"),
    CookSurface("aluft_gnome_cooker", "range"),
    CookSurface("iznot_clay_range", "range"),
    CookSurface("sorceress_range", "range"),
    CookSurface("dorgesh_cooking_range1", "range"),
    CookSurface("dorgesh_cooking_range2", "range"),
    CookSurface("kr_sin_range", "range"),
    CookSurface("piscarilius_range", "range"),
    CookSurface("fossil_range_built", "range"),
    CookSurface("ds2_guild_cooking_range", "range"),
    CookSurface("slp_poor_stove", "range"),
    CookSurface("slp_stove", "range"),
    CookSurface("darkm_poor_range", "range"),
    CookSurface("darkm_middle_range", "range"),
    CookSurface("darkm_rich_range", "range"),
    CookSurface("con_contract_falador_south_range_fixed", "range"),
    CookSurface("range_lassar01_default01", "range"),
    CookSurface("range_lassar01_default01_shadow", "range"),
    CookSurface("mah3_base_range", "range"),
    CookSurface("pmoon_range", "range"),
    CookSurface("cam_torum_stove", "range"),
    CookSurface("fortis_stove", "range"),
    CookSurface("luc2_mov_kitchen_range", "range"),
    CookSurface("furnace_clay01_twilight", "range"),
    CookSurface("stove_clay01_talkasti01", "range"),
    CookSurface("pandemonium_cooking_pot", "range"),
    CookSurface("amenity_cooking_pot_built", "range"),
]
