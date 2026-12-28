"""content/pets/pet_skilling_defs.py — Skilling pet drop-rate tables.

Pure data, frozen dataclasses. No engine imports.

Product rates include the pinned OpenRune Heron and skilling pet tables.
See Python_RS-Skills-Refactor.md for the reference revision.

Core formula:  1 / (BaseChance - (Level * 25))
    Level = unboosted base level, capped at 99.
    At 200M XP the BaseChance is divided by 15 BEFORE subtraction.

KEY TYPES — each skill uses whatever identifier it already has:
    Mining / WC:    product obj_id (int)  — from GatherNode
    Fishing:        product obj_id (int)  — from Fish dataclass
    Runecrafting:   rune obj_id (int)     — from RC defs
    Hunter:         caught item obj_id    — from hunter catch
    Thieving:       PocketNode.key (str)  — from thieving_defs
    Agility:        course key (str)      — from agility plugin
    Farming:        produce/patch key (str) — from farming_defs
    Firemaking:     activity key (str)    — "wintertodt_crate"
    Sailing:        activity key (str)    — from sailing plugin

Flat exceptions (flat=True):
    Fishing Trawler, minnows, Hallowed Sepulchre, Phoenix, all of Soup.

Source: OSRS Wiki BaseChance tables, August 2026 revision.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Union


# ── Dataclasses ────────────────────────────────────────────────────────

@dataclass(frozen=True)
class SkillingPetChance:
    """One action → BaseChance entry.

    base_chance:  the B value from the wiki.
    flat:         if True, use 1/base_chance with no level subtraction.
    flat_no_200m: if True, the 200M XP 15× reduction does NOT apply.
    """
    base_chance:  int
    flat:         bool = False
    flat_no_200m: bool = False


@dataclass(frozen=True)
class SkillingPetDef:
    """Maps a skill to its pet item/sym."""
    skill_id:  int
    item_id:   int
    item_sym:  str


# ── Helpers ────────────────────────────────────────────────────────────

def _c(b: int, *, flat=False, no200m=False) -> SkillingPetChance:
    return SkillingPetChance(b, flat, no200m)

def _spread(keys, chance: SkillingPetChance) -> dict:
    """Map multiple keys to the same chance."""
    return {k: chance for k in keys}

# XP threshold: session.stats[skill_id][1] stores centi-xp.
XP_200M_CENTI = 200_000_000 * 100


# =====================================================================
#  Pet definitions (skill_id → item_id, item_sym)
# =====================================================================

PET_DEFS: dict[int, SkillingPetDef] = {
    14: SkillingPetDef(14, 13321, "skillpetmining"),             # Rock Golem
    10: SkillingPetDef(10, 13320, "skillpetfish"),               # Heron
     8: SkillingPetDef( 8, 13322, "skillpetwc"),                 # Beaver
    21: SkillingPetDef(21, 13324, "skillpethunter_grey"),        # Baby Chinchompa
    17: SkillingPetDef(17, 20663, "skillpetthieving"),           # Rocky
    16: SkillingPetDef(16, 20659, "skillpetagility"),            # Giant Squirrel
    20: SkillingPetDef(20, 20665, "skillpetrunecrafting_fire"),  # Rift Guardian
    19: SkillingPetDef(19, 20661, "skillpetfarming"),            # Tangleroot
    23: SkillingPetDef(23, 31283, "skillpetsailing"),            # Soup
    11: SkillingPetDef(11, 20693, "phoenixpet"),                 # Phoenix
}


# =====================================================================
#  Unified chance table: (skill_id, key) → SkillingPetChance
#
#  key is int (product obj_id) for gathering skills,
#  str (action name) for everything else.
# =====================================================================

CHANCES: dict[tuple[int, Union[int, str]], SkillingPetChance] = {}


# ─────────────────────────────────────────────────────────────────────
#  1. ROCK GOLEM — Mining (skill 14)
#     Key: product obj_id from GatherNode.product_id
#     Roll: per resource gathered
# ─────────────────────────────────────────────────────────────────────
_S = 14
_741K = _c(741_600)
CHANCES.update({
    # 741,600 tier — clay through ash pile
    (_S, 434):   _741K,   # clay
    (_S, 436):   _741K,   # copper_ore
    (_S, 438):   _741K,   # tin_ore
    (_S, 668):   _741K,   # blurite_ore
    (_S, 3211):  _741K,   # limestone
    (_S, 440):   _741K,   # iron_ore
    (_S, 442):   _741K,   # silver_ore
    (_S, 25676): _741K,   # camdozaal_barronite_shard (barronite rocks)
    (_S, 29088): _741K,   # calcified_deposit (calcified rocks)
    (_S, 31716): _741K,   # lead_ore
    (_S, 6971):  _741K,   # enakh_sandstone_tiny (sandstone)
    (_S, 6979):  _741K,   # enakh_granite_tiny (granite)
    (_S, 21622): _741K,   # fossil_volcanic_ash (ash pile)
    # Individual tiers
    (_S, 13571): _c(710_000),   # lovakengj_sulphur (volcanic sulphur)
    (_S, 25527): _c(521_550),   # star_dust (crashed star)
    (_S, 453):   _c(290_640),   # coal
    (_S, 444):   _c(296_640),   # gold_ore
    (_S, 12011): _c(247_200),   # paydirt (motherlode mine)
    (_S, 31719): _c(247_200),   # nickel_ore
    (_S, 13356): _c(245_562),   # lovakite_ore
    # gem_rocks deferred — random product needs product-roll hook
    (_S, 447):   _c(148_320),   # mithril_ore
    (_S, 13575): _c(123_600),   # lovakengj_blasted_ore (blast mine)
    # volcanic_mine deferred — ore fragments, needs minigame hook
    (_S, 449):   _c( 59_328),   # adamantite_ore
    (_S, 21347): _c( 46_350),   # amethyst
    (_S, 451):   _c( 42_377),   # runite_ore
})


# ─────────────────────────────────────────────────────────────────────
#  2. HERON — Fishing (skill 10)
#     Key: product obj_id from Fish.product resolved id
#     Roll: per fish caught.  Minnows/karambwanji roll once per XP drop.
# ─────────────────────────────────────────────────────────────────────
_S = 10
_257K = _c(257_770)
CHANCES.update({
    (_S, 33621):  _c(1_847_827),  # leechfin
    (_S, 11328):  _c(1_280_862),  # brut_spawning_trout
    (_S, 11330):  _c(1_280_862),  # brut_spawning_salmon
    (_S, 11332):  _c(1_280_862),  # brut_sturgeon
    # big_net covers mackerel/cod/bass — one roll per catch
    (_S, 353):    _c(1_147_827),  # raw_mackerel  (big net)
    (_S, 341):    _c(1_147_827),  # raw_cod       (big net)
    (_S, 363):    _c(1_147_827),  # raw_bass      (big net)
    (_S, 327):    _c(1_056_000),  # raw_sardine
    (_S, 345):    _c(1_056_000),  # raw_herring
    (_S, 21356):  _c(977_778, flat=True),  # minnow (flat, no level)
    (_S, 335):    _c(923_616),    # raw_trout
    (_S, 331):    _c(923_616),    # raw_salmon
    (_S, 317):    _c(870_330),    # raw_shrimp
    (_S, 321):    _c(870_330),    # raw_anchovies
    (_S, 25652):  _c(820_330),    # raw_guppy
    (_S, 22826):  _c(636_833),    # aerial_fishing_bluegill (aerial)
    (_S, 3150):   _c(443_697),    # tbwt_raw_karambwanji
    (_S, 349):    _c(305_792),    # raw_pike
    (_S, 25658):  _c(300_792),    # raw_cavefish (fossil island)
    (_S, 359):    _257K,          # raw_tuna
    (_S, 371):    _257K,          # raw_swordfish
    (_S, 5001):   _257K,          # raw_cave_eel
    (_S, 25664):  _257K,          # raw_tetra
    (_S, 31553):  _257K,          # raw_swordtip_squid
    (_S, 31561):  _257K,          # raw_jumbo_squid
    (_S, 32309):  _257K,          # raw_giant_krill
    (_S, 32317):  _c(247_770),    # raw_haddock
    (_S, 32325):  _c(237_770),    # raw_yellowfin
    (_S, 32333):  _c(227_770),    # raw_halibut
    (_S, 32341):  _c(217_770),    # raw_bluefin
    (_S, 32349):  _c(207_770),    # raw_marlin
    (_S, 3142):   _c(170_874),    # tbwt_raw_karambwan
    (_S, 21293):  _c(165_000),    # infernal_eel
    (_S, 25670):  _c(152_120),    # raw_catfish (fossil island)
    (_S, 11934):  _c(149_434),    # raw_dark_crab
    (_S, 7944):   _c(138_583),    # raw_monkfish
    # rainbow_fish — product sym not found in rev-239, deferred
    (_S, 377):    _c(116_129),    # raw_lobster
    (_S, 13339):  _c( 99_000),    # snakeboss_eel (sacred eel)
    (_S, 383):    _c( 82_243),    # raw_shark
    (_S, 13439):  _c( 78_649),    # raw_anglerfish
    # Fishing Trawler — flat, no level, no 200M
    (_S, "fishing_trawler"): _c(5_000, flat=True, no200m=True),
})


# ─────────────────────────────────────────────────────────────────────
#  3. BEAVER — Woodcutting (skill 8)
#     Key: product obj_id from GatherNode.product_id
#     Roll: per log received
# ─────────────────────────────────────────────────────────────────────
_S = 8
_72K = _c(72_321)
CHANCES.update({
    # bloodwood_chop deferred — 969,283 — needs special bloodwood hook
    (_S, 13355):  _c(360_000),   # juniper_logs
    (_S, 1521):   _c(361_146),   # oak_logs
    (_S, 21626):  _c(343_000),   # fossil_sulliuscep_cap (sulliusceps)
    # engorged_bloodwood_afk deferred — 319,283
    (_S, 1511):   _c(317_647),   # logs (normal trees)
    (_S, 2862):   _c(317_647),   # achey_tree_logs
    (_S, 1519):   _c(289_286),   # willow_logs
    (_S, 24691):  _c(289_286),   # blisterwood_logs
    (_S, 6333):   _c(264_336),   # teak_logs
    (_S, 32902):  _c(264_336),   # jatoba_logs
    (_S, 1517):   _c(221_918),   # maple_logs
    (_S, 6332):   _c(220_623),   # mahogany_logs
    (_S, 3239):   _c(214_367),   # hollow_bark (hollow trees)
    (_S, 10810):  _c(145_758),   # arctic_pine_log
    (_S, 1515):   _c(145_013),   # yew_logs
    (_S, 32904):  _c(145_013),   # camphor_logs
    (_S, 1513):   _72K,          # magic_logs
    (_S, 32907):  _72K,          # ironwood_logs
    (_S, 19669):  _72K,          # redwood_logs
    (_S, 32910):  _72K,          # rosewood_logs
})


# ─────────────────────────────────────────────────────────────────────
#  4. BABY CHINCHOMPA — Hunter (skill 21)
#     Key: caught item obj_id
#     Roll: per chinchompa caught
# ─────────────────────────────────────────────────────────────────────
_S = 21
CHANCES.update({
    (_S, 10033): _c(131_395),    # chinchompa_captured (grey)
    (_S, 10034): _c( 98_373),    # chinchompa_big_captured (red)
    (_S, 11959): _c( 82_758),    # chinchompa_black
})


# ─────────────────────────────────────────────────────────────────────
#  5. ROCKY — Thieving (skill 17)
#     Key: PocketNode.key (str) for pickpockets,
#          str key for stalls / PP rooms / Sorceress
#     Roll: per successful pickpocket / stall / chest action
# ─────────────────────────────────────────────────────────────────────
_S = 17
_PP_BASE = _c(257_211)  # all standard pickpockets
CHANCES.update(_spread([
    (_S, k) for k in (
        "man", "farmer", "ham_female", "ham_male", "warrior",
        "al_kharid_warrior", "villager", "rogue", "cave_goblin",
        "master_farmer", "guard", "fremennik",
        "bearded_pollnivnian_bandit", "bandit",
        "knight_of_ardougne", "pirate", "pollnivnian_bandit",
        "menaphite_thug", "wealthy_citizen",
    )], _PP_BASE))
CHANCES.update({
    (_S, "tzhaar_hur"):   _c(176_743),
    (_S, "watchman"):     _c(134_625),
    (_S, "paladin"):      _c(127_056),
    (_S, "gnome"):        _c(108_718),
    (_S, "hero"):         _c( 99_175),
    (_S, "elf"):          _c( 99_175),
    (_S, "elf_prifddinas"): _c(99_175),
    (_S, "vyre"):         _c( 99_175),
    # ── Stalls (keyed by stall kind from thieving_defs) ──────────
    (_S, "stealing_valuables"): _c(206_777),
    (_S, "vegetable_stall"):         _c(206_777),
    (_S, "bakers_stall"):      _c(124_066),
    (_S, "fruit_stall"):       _c(124_066),
    (_S, "silk_stall"):        _c( 68_926),
    (_S, "tea_stall"):         _c( 68_926),
    (_S, "crafting_stall"):    _c( 47_718),
    (_S, "food_stall"):        _c( 47_718),
    (_S, "general_stall"):     _c( 36_490),
    (_S, "cannonball_stall"):  _c( 36_490),
    (_S, "wine_stall"):        _c( 36_490),
    (_S, "seed_stall"):        _c( 36_490),
    (_S, "fur_stall"):         _c( 36_490),
    (_S, "fish_stall"):        _c( 36_490),
    (_S, "crossbow_stall"):    _c( 36_490),
    (_S, "silver_stall"):      _c( 36_490),
    (_S, "magic_stall"):       _c( 36_490),
    (_S, "scimitar_stall"):    _c( 36_490),
    (_S, "spice_stall"):       _c( 36_490),
    (_S, "gem_stall"):         _c( 36_490),
    (_S, "ore_stall"):         _c( 36_490),
    # ── Pyramid Plunder grand gold chests ────────────────────────
    (_S, "grand_gold_chest_r1"): _c(41_355),
    (_S, "grand_gold_chest_r2"): _c(29_540),
    (_S, "grand_gold_chest_r3"): _c(25_847),
    (_S, "grand_gold_chest_r4"): _c(20_678),
    (_S, "grand_gold_chest_r5"): _c(20_678),
    (_S, "grand_gold_chest_r6"): _c(20_678),
    (_S, "grand_gold_chest_r7"): _c(10_339),
    (_S, "grand_gold_chest_r8"): _c( 6_893),
    # ── Sorceress's Garden ───────────────────────────────────────
    (_S, "sqirk_tree"):          _c(10_339),
})


# ─────────────────────────────────────────────────────────────────────
#  6. GIANT SQUIRREL — Agility (skill 16)
#     Key: course name (str)
#     Roll: per completed lap / arena ticket / Sepulchre run
# ─────────────────────────────────────────────────────────────────────
_S = 16
CHANCES.update({
    (_S, "agility_pyramid"):        _c(  9_901),
    (_S, "penguin_agility_course"): _c(  9_779),
    (_S, "dorgesh_kaan"):           _c( 10_561),
    (_S, "varrock_rooftop"):        _c( 24_410),
    (_S, "prifddinas"):             _c( 25_146),
    (_S, "colossal_wyrm_advanced"): _c( 25_406),
    (_S, "brimhaven_agility_arena"):_c( 26_404),
    (_S, "alkharid"):               _c( 26_648),
    (_S, "falador_rooftop"):        _c( 26_806),
    (_S, "colossal_wyrm_basic"):    _c( 28_503),
    (_S, "shayzien_advanced"):      _c( 29_738),
    (_S, "rellekka_rooftop"):       _c( 31_063),
    (_S, "shayzien_basic"):         _c( 31_804),
    (_S, "werewolf"):               _c( 32_597),
    (_S, "draynor"):                _c( 33_005),
    (_S, "pollnivneach_rooftop"):   _c( 33_422),
    (_S, "ardougne_rooftop"):       _c( 34_440),
    (_S, "wilderness_course"):      _c( 34_666),
    (_S, "seers_village_rooftop"):  _c( 35_205),
    (_S, "gnome"):                  _c( 35_609),
    (_S, "canifis_rooftop"):        _c( 36_842),
    (_S, "ape_atoll"):              _c( 37_720),
    (_S, "barbarian_outpost"):      _c( 44_376),
    # Hallowed Sepulchre — flat, level-independent
    (_S, "hallowed_sepulchre_f1"):  _c(35_000, flat=True),
    (_S, "hallowed_sepulchre_f2"):  _c(16_000, flat=True),
    (_S, "hallowed_sepulchre_f3"):  _c( 8_000, flat=True),
    (_S, "hallowed_sepulchre_f4"):  _c( 4_000, flat=True),
    (_S, "hallowed_sepulchre_f5"):  _c( 2_000, flat=True),
})


# ─────────────────────────────────────────────────────────────────────
#  7. RIFT GUARDIAN — Runecrafting (skill 20)
#     Key: rune obj_id (int)
#     Roll: per ESSENCE crafted (not per rune)
#     The same BaseChance applies regardless of which rune, except
#     blood (Arceuus), soul, and Ourania.
# ─────────────────────────────────────────────────────────────────────
_S = 20
_RC_STD = _c(1_795_758)
CHANCES.update({
    # blood runes via Arceuus altar
    (_S, "blood_runes_arceuus"): _c(804_984),
    # soul runes
    (_S, 566):    _c(782_999),   # soulrune
    # Ourania / ZMI altar
    (_S, "ourania_altar"):       _c(1_487_213),
    # Everything else — all standard rune products
    (_S, 556):    _RC_STD,   # airrune
    (_S, 558):    _RC_STD,   # mindrune
    (_S, 555):    _RC_STD,   # waterrune
    (_S, 557):    _RC_STD,   # earthrune
    (_S, 554):    _RC_STD,   # firerune
    (_S, 559):    _RC_STD,   # bodyrune
    (_S, 564):    _RC_STD,   # cosmicrune
    (_S, 562):    _RC_STD,   # chaosrune
    (_S, 561):    _RC_STD,   # naturerune
    (_S, 563):    _RC_STD,   # lawrune
    (_S, 560):    _RC_STD,   # deathrune
    (_S, 565):    _RC_STD,   # bloodrune (standard altar, not Arceuus)
    (_S, 9075):   _RC_STD,   # astralrune
    (_S, 21880):  _RC_STD,   # wrathrune
})


# ─────────────────────────────────────────────────────────────────────
#  8. TANGLEROOT — Farming (skill 19)
#     Key: produce/patch name (str) — from farming plugin
#     Roll: on check-health or final harvest
# ─────────────────────────────────────────────────────────────────────
_S = 19
CHANCES.update({
    # ── Collapsed families (one pet_key per family) ──────────────
    (_S, "herb"):            _c(98_364),   # all 16 herbs + goutweed + huasca
    (_S, "coral"):           _c(98_364),   # elkhorn / pillar / umbral
    (_S, "fruit_tree"):      _c( 9_000),   # all 8 fruit trees + crystal + celastrus
    (_S, "hardwood"):        _c( 5_000),   # teak/mahogany/camphor/ironwood/rosewood
    (_S, "spirit_tree"):     _c( 5_000),
    (_S, "redwood_tree"):    _c( 5_000),
    (_S, "flower"):          _c(281_040),  # all 6 base flowers (incl. white lily)
    # ── Allotments (different rates per crop) ────────────────────
    (_S, "potato"):          _c(281_040),
    (_S, "onion"):           _c(281_040),
    (_S, "cabbage"):         _c(281_040),
    (_S, "tomato"):          _c(281_040),
    (_S, "sweetcorn"):       _c(224_832),
    (_S, "strawberry"):      _c(187_360),
    (_S, "snape_grass"):     _c(173_977),
    (_S, "watermelon"):      _c(160_594),
    # ── Hops (different rates per hop) ───────────────────────────
    (_S, "barley"):          _c(112_416),
    (_S, "hammerstone"):     _c(112_416),
    (_S, "asgarnian"):       _c( 89_933),
    (_S, "jute"):            _c( 89_933),
    (_S, "flax"):            _c( 89_933),
    (_S, "yanillian"):       _c( 74_944),
    (_S, "krandorian"):      _c( 64_238),
    (_S, "wildblood"):       _c( 56_208),
    (_S, "hemp"):            _c( 56_208),
    (_S, "cotton"):          _c( 56_208),
    # ── Trees (different rates per tree) ─────────────────────────
    (_S, "oak_tree"):        _c( 22_483),
    (_S, "willow_tree"):     _c( 16_059),
    (_S, "maple_tree"):      _c( 14_052),
    (_S, "yew_tree"):        _c( 11_242),
    (_S, "magic_tree"):      _c(  9_368),
    # ── Bushes (different rates per bush) ────────────────────────
    (_S, "redberry_bush"):   _c( 44_966),
    (_S, "cadavaberry_bush"): _c( 37_472),
    (_S, "dwellberry_bush"): _c( 32_119),
    (_S, "jangerberry_bush"):_c( 28_104),
    (_S, "whiteberry_bush"): _c( 28_104),
    (_S, "poison_ivy_bush"): _c( 28_104),
    # ── Special patches ──────────────────────────────────────────
    (_S, "giant_seaweed"):   _c(  7_500),
    (_S, "bittercap"):       _c(  7_500),
    (_S, "cactus"):          _c(  7_000),
    (_S, "hespori"):         _c(  7_000),
    (_S, "potato_cactus"):   _c(160_594),
    (_S, "belladonna"):      _c(  8_000),
    (_S, "calquat"):         _c(  6_000),
    (_S, "grapes"):          _c(385_426),
    (_S, "tithe_farm"):      _c(7_494_389),
})


# ─────────────────────────────────────────────────────────────────────
#  9. SOUP — Sailing (skill 23)
#     Key: activity name (str)
#     Only port tasks scale with level. Soup ignores the 200M bonus.
# ─────────────────────────────────────────────────────────────────────
_S = 23
_FLAT_SOUP = dict(flat=True, no200m=True)
CHANCES.update({
    (_S, "port_task"):                   _c(6_000,   **_FLAT_SOUP),
    (_S, "trimming_sails"):              _c(120_000, **_FLAT_SOUP),
    (_S, "sea_charting"):                _c(30_000,  **_FLAT_SOUP),
    (_S, "tempor_tantrum_swordfish"):    _c(16_000,  **_FLAT_SOUP),
    (_S, "tempor_tantrum_shark"):        _c(8_000,   **_FLAT_SOUP),
    (_S, "tempor_tantrum_marlin"):       _c(5_334,   **_FLAT_SOUP),
    (_S, "jubbly_jive_swordfish"):       _c(11_500,  **_FLAT_SOUP),
    (_S, "jubbly_jive_shark"):           _c(5_750,   **_FLAT_SOUP),
    (_S, "jubbly_jive_marlin"):          _c(3_834,   **_FLAT_SOUP),
    (_S, "gwenith_glide_swordfish"):     _c(9_000,   **_FLAT_SOUP),
    (_S, "gwenith_glide_shark"):         _c(4_500,   **_FLAT_SOUP),
    (_S, "gwenith_glide_marlin"):        _c(3_000,   **_FLAT_SOUP),
    (_S, "shipwreck_small"):             _c(800_000, **_FLAT_SOUP),
    (_S, "shipwreck_fisherman"):         _c(500_000, **_FLAT_SOUP),
    (_S, "shipwreck_barracuda"):         _c(300_000, **_FLAT_SOUP),
    (_S, "shipwreck_large"):             _c(280_000, **_FLAT_SOUP),
    (_S, "shipwreck_pirate"):            _c(275_000, **_FLAT_SOUP),
    (_S, "shipwreck_mercenary"):         _c(260_000, **_FLAT_SOUP),
    (_S, "shipwreck_fremennik"):         _c(230_000, **_FLAT_SOUP),
    (_S, "shipwreck_merchant"):          _c(160_000, **_FLAT_SOUP),
    (_S, "deep_sea_trawling"):           _c(360_000, **_FLAT_SOUP),
    (_S, "salvage_sorting"):             _c(800_000, **_FLAT_SOUP),
})


# ─────────────────────────────────────────────────────────────────────
#  10. PHOENIX — Firemaking (skill 11)
#      Key: activity name (str)
#      Flat 1/5000 per crate roll. 200M XP bonus DOES apply.
# ─────────────────────────────────────────────────────────────────────
CHANCES[(11, "wintertodt_crate")] = _c(5_000, flat=True)


# ── Cleanup temp names ─────────────────────────────────────────────
del _S, _741K, _257K, _72K, _PP_BASE, _RC_STD, _FLAT_SOUP
