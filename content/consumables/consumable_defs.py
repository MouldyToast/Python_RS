"""
content/consumable_defs.py — food & potion data tables (consumables port).

Ported from Near Reality (Zenyte) core:
  content/consumables/edibles/Food.java   (1,309 lines, rev ~231 ids)
  content/consumables/drinks/Potion.java  (629 lines)
  content/consumables/Consumable.java     (Boost/Restoration/Debuff/CappedBoost)
The simple/inedible food entries below are machine-extracted from
Food.java (tools note: balanced-paren enum parser, message-only bodies
folded into start/end/delay fields); the SPECIALS block and the potion
table are hand-ported from the enum bodies. Symbolic ids resolved from
Zenyte cache ItemId.java (grep-verified constants; TOA supplies
27315-27349, bastion 22461-70, forgotten brew 27629-38, extended
antivenom 29824-33, guthix rest 4417-23, empty cup 1980, blighted
24589-24605).

Data-only module: no engine imports. All behavior lives in
content/consumables.py (the plugin), which resolves `effect` /
`heal_fn` / `end_fn` / `gate` keys against its registries.

Boost tuple format (Consumable.java math, applied by the plugin):
  ("boost",   stat, perc, amt)  min(cur,base)+amt+int(base*perc), skip if lower
  ("restore", stat, perc, amt)  toward base, capped at base; prayer perc
                                +0.02 with holy wrench 6714 / RotG(i) 13202
  ("debuff",  stat, perc, amt)  cur - amt - floor(cur*perc), min 0
  ("capped",  stat, perc, amt, cap_perc, cap_amt)   ancient brew prayer
Stat ids mirror api/stats/stats.py (asserted at plugin startup).

Known divergences from NR, both flagged inline:
  - FORGOTTEN_BREW magic boost: NR has amount=30 (looks like a 10x
    typo); wiki says 3 + 8%%. Ported as 3.
  - Potions do NOT push the combat action delay (NR behavior; the wiki
    says sips do delay the next attack — toggle lives in the plugin).
"""

from dataclasses import dataclass, field

__all__ = [
    "DEFAULT", "FoodDef", "PotionDef", "FOODS", "INEDIBLE_FOODS",
    "POTIONS",
    "ATT", "DEF", "STR", "HP", "RNG", "PRAY", "MAG", "COOK", "WC",
    "FLE", "FISH", "FM", "CRA", "SMI", "MIN", "HERB", "AGI", "THI",
    "SLAY", "FARM", "RC", "HUNT", "CON",
]

# Stat ids — MUST match api/stats/stats.py (plugin asserts at startup).
ATT, DEF, STR, HP, RNG, PRAY, MAG = 0, 1, 2, 3, 4, 5, 6
COOK, WC, FLE, FISH, FM, CRA, SMI = 7, 8, 9, 10, 11, 12, 13
MIN, HERB, AGI, THI, SLAY, FARM, RC = 14, 15, 16, 17, 18, 19, 20
HUNT, CON = 21, 22

# Sentinel: "use the engine default message" (distinct from None =
# "no message at all" — Zenyte returns null to suppress).
DEFAULT = "\x00default"


@dataclass(frozen=True)
class FoodDef:
    """One edible. Zenyte Food enum entry -> data row."""
    heal: int = 0
    leftover: int = None      # obj id placed back in the SAME slot
    delay: int = 3            # eat-delay ticks (pizzas/cake halves: 1)
    start: str = DEFAULT      # default "You eat the %s." (%s = name.lower())
    end: str = DEFAULT        # default "It heals some health." if healed
    effect: str = None        # key into consumables.EFFECTS
    combo: bool = False       # karambwan-class: gates on karambwan clock
                              # only; sets karambwan(2) + potion(3) delays
    boosts: tuple = ()
    heal_range: tuple = None  # (lo, hi) inclusive random heal
    heal_pct: float = None    # heal = ceil(max_hp * pct)
    heal_fn: str = None       # key into consumables.HEAL_FNS
    end_fn: str = None        # key into consumables.END_FNS
    gate: str = None          # key into consumables.GATES
    name: str = ""            # Zenyte enum name, for logs only


@dataclass(frozen=True)
class PotionDef:
    """One drinkable chain. Zenyte Potion enum entry -> data row.
    ids ascend by dose: (1-dose, 2-dose, 3-dose, 4-dose) — NR order."""
    key: str
    ids: tuple
    boosts: tuple = ()
    effect: str = None
    gate: str = None
    start: str = DEFAULT      # default "You drink some of your %s."
    end: str = DEFAULT        # default "You have %d dose%s of potion left."
    empty: str = DEFAULT      # default "You have finished your potion."
    vial: int = 229           # leftover after the last dose; None = the
                              # TOA chain style (last dose leaves nothing)


F = FoodDef  # local shorthand for the tables below

# ---------------------------------------------------------------------------
# Foods — machine-extracted simple entries (Food.java, no enum body or a
# message-only body). Key = obj id.
# ---------------------------------------------------------------------------

FOODS = {
    315: F(3, name="SHRIMP"),
    319: F(1, name="ANCHOVIES"),
    325: F(4, name="SARDINE"),
    329: F(9, name="SALMON"),
    333: F(7, name="TROUT"),
    337: F(6, name="GIANT_CARP"),
    339: F(7, name="COD"),
    347: F(5, name="HERRING"),
    351: F(8, name="PIKE"),
    355: F(6, name="MACKEREL"),
    361: F(10, name="TUNA"),
    365: F(13, name="BASS"),
    373: F(14, name="SWORDFISH"),
    379: F(12, name="LOBSTER"),
    385: F(20, name="SHARK"),
    391: F(22, name="MANTA_RAY"),
    397: F(21, name="SEA_TURTLE"),
    403: F(4, name="EDIBLE_SEAWEED"),
    1861: F(3, name="UGTHANKI_MEAT"),
    1869: F(2, leftover=1923, name="CHOPPED_TOMATO"),
    1891: F(4, leftover=1893, start='You eat part of the %s.', name="CAKE"),
    1893: F(4, leftover=1895, start='You eat some more of the %s.', name="TWO_THIRDS_OF_A_CAKE"),
    1895: F(4, start='You eat the slice of %s.', name="SLICE_OF_CAKE"),
    1897: F(5, leftover=1899, start='You eat part of the %s.', name="CHOCOLATE_CAKE"),
    1899: F(5, leftover=1901, start='You eat some more of the %s.', name="TWO_THIRDS_OF_A_CHOCOLATE_CAKE"),
    1901: F(5, start='You eat the slice of %s.', name="CHOCOLATE_SLICE"),
    1942: F(1, name="POTATO"),
    1959: F(14, name="PUMPKIN"),
    1961: F(14, name="EASTER_EGG"),
    1963: F(2, name="BANANA"),
    1965: F(1, start='You eat the %s. Yuck!', name="CABBAGE"),
    1967: F(1, start='You eat the %s. Yuck!', name="ALT_CABBAGE"),
    1969: F(2, name="SPINACH_ROLL"),
    1973: F(3, name="CHOCOLATE_BAR"),
    1982: F(2, name="TOMATO"),
    1985: F(2, name="CHEESE"),
    2003: F(11, leftover=1923, name="STEW"),
    2011: F(19, leftover=1923, name="CURRY"),
    2102: F(2, name="LEMON"),
    2104: F(2, name="LEMON_CHUNKS"),
    2106: F(2, name="LEMON_SLICES"),
    2108: F(2, name="ORANGE"),
    2110: F(2, name="ORANGE_CHUNKS"),
    2112: F(2, name="ORANGE_SLICES"),
    2116: F(2, name="PINEAPPLE_CHUNKS"),
    2118: F(2, name="PINEAPPLE_RING"),
    2120: F(2, name="LIME"),
    2122: F(2, name="LIME_CHUNKS"),
    2124: F(2, name="LIME_SLICES"),
    2126: F(2, name="DWELLBERRIES"),
    2128: F(1, start='You eat the leaves; chewy but tasty.', name="EQUA_LEAVES"),
    2130: F(1, start='You eat the cream. You get some on your nose.', name="POT_OF_CREAM"),
    2140: F(3, name="CHICKEN"),
    2142: F(3, name="MEAT"),
    2149: F(11, name="LAVA_EEL"),
    2152: F(3, start="You eat the %s. They're a bit chewy.", end=None, name="TOADS_LEGS"),
    2154: F(0, name="EQUA_TOADS_LEGS"),
    2156: F(0, name="SPICY_TOADS_LEGS"),
    2158: F(0, name="SEASONED_LEGS"),
    2160: F(0, name="SPICY_WORM"),
    2162: F(2, name="KING_WORM"),
    2185: F(15, name="CHOCOLATE_BOMB"),
    2187: F(15, name="TANGLED_TOADS_LEGS"),
    2191: F(12, name="WORM_HOLE"),
    2195: F(12, name="VEG_BALL"),
    2205: F(8, name="WORM_CRUNCHIES"),
    2209: F(7, name="CHOCCHIP_CRUNCHIES"),
    2213: F(7, name="SPICY_CRUNCHIES"),
    2217: F(8, name="TOAD_CRUNCHIES"),
    2219: F(11, name="PREMADE_WM_BATTA"),
    2221: F(11, name="PREMADE_TD_BATTA"),
    2223: F(11, name="PREMADE_CT_BATTA"),
    2225: F(11, name="PREMADE_FRT_BATTA"),
    2227: F(11, name="PREMADE_VEG_BATTA"),
    2229: F(15, name="PREMADE_CHOC_BOMB"),
    2231: F(15, name="PREMADE_TTL"),
    2233: F(12, name="PREMADE_WORM_HOLE"),
    2235: F(12, name="PREMADE_VEG_BALL"),
    2237: F(8, name="PREMADE_WM_CRUN"),
    2239: F(7, name="PREMADE_CH_CRUNCH"),
    2241: F(7, name="PREMADE_SY_CRUNCH"),
    2243: F(7, name="PREMADE_TD_CRUNCH"),
    2253: F(11, name="WORM_BATTA"),
    2255: F(11, name="TOAD_BATTA"),
    2259: F(11, name="CHEESE_TOM_BATTA"),
    2277: F(11, name="FRUIT_BATTA"),
    2281: F(11, name="VEGETABLE_BATTA"),
    2289: F(7, leftover=2291, delay=1, start='You eat half of the %s.', name="PLAIN_PIZZA"),
    2291: F(7, delay=1, start='You eat the remaining plain pizza.', name="HALF_OF_A_PLAIN_PIZZA"),
    2293: F(8, leftover=2295, delay=1, start='You eat half of the %s.', name="MEAT_PIZZA"),
    2295: F(8, delay=1, start='You eat the remaining meat pizza.', name="HALF_OF_A_MEAT_PIZZA"),
    2297: F(9, leftover=2299, delay=1, start='You eat half of the %s.', name="ANCHOVY_PIZZA"),
    2299: F(9, delay=1, start='You eat the remaining anchovy pizza.', name="HALF_OF_AN_ANCHOVY_PIZZA"),
    2301: F(11, leftover=2303, delay=1, start='You eat half of the %s.', name="PINEAPPLE_PIZZA"),
    2303: F(11, delay=1, start='You eat the remaining pineapple pizza.', name="HALF_OF_A_PINEAPPLE_PIZZA"),
    2309: F(5, name="BREAD"),
    2323: F(7, leftover=2335, name="APPLE_PIE"),
    2325: F(5, leftover=2333, name="REDBERRY_PIE"),
    2327: F(6, leftover=2331, name="MEAT_PIE"),
    2331: F(6, name="HALF_OF_A_MEAT_PIE"),
    2333: F(5, leftover=2313, name="HALF_A_REDBERRY_PIE"),
    2335: F(7, leftover=2313, name="HALF_AN_APPLE_PIE"),
    2343: F(0, start='You eat the %s; it tastes very gamy.', name="OOMLIE_WRAP"),
    2878: F(10, name="COOKED_CHOMPY"),
    3162: F(2, name="SLICED_BANANA"),
    3228: F(5, name="COOKED_RABBIT"),
    3371: F(8, name="LEAN_SNAIL_MEAT"),
    4012: F(4, name="MONKEY_NUTS"),
    4014: F(4, name="MONKEY_BAR"),
    4016: F(11, leftover=1923, name="BANANA_STEW"),
    4291: F(1, name="UNDEAD_COOKED_CHICKEN"),
    4293: F(1, name="UNDEAD_COOKED_MEAT"),
    4485: F(2, leftover=4486, start="You eat the %s and spit out the seed when you're done. Mmm, tasty.", end=None, name="WHITE_PEARL"),
    4517: F(0, name="GIANT_FROG_LEGS"),
    4558: F(0, name="BLUE_SWEETS"),
    4559: F(0, name="DEEP_BLUE_SWEETS"),
    4560: F(0, name="WHITE_SWEETS"),
    4561: F(0, name="PURPLE_SWEETS"),
    4562: F(0, name="RED_SWEETS"),
    4563: F(0, name="GREEN_SWEETS"),
    4564: F(0, name="PINK_SWEETS"),
    4608: F(0, name="SUPER_KEBAB"),
    4620: F(0, start='Eugh! It tastes horrible, and stains your fingers black.', end=None, name="BLACK_MUSHROOM"),
    6701: F(4, name="BAKED_POTATO"),
    6703: F(14, name="POTATO_WITH_BUTTER"),
    6705: F(16, name="POTATO_WITH_CHEESE"),
    6794: F(6, name="CHOC_ICE"),
    6883: F(8, name="PEACH"),
    6961: F(6, name="BAGUETTE"),
    6962: F(6, name="TRIANGLE_SANDWICH"),
    6963: F(6, name="ROLL"),
    6965: F(6, name="SQUARE_SANDWICH"),
    6969: F(20, name="ALT_SHARK"),
    7054: F(14, name="CHILLI_POTATO"),
    7056: F(16, name="EGG_POTATO"),
    7058: F(20, name="MUSHROOM_POTATO"),
    7060: F(22, name="TUNA_POTATO"),
    7062: F(0, leftover=1923, name="CHILLI_CON_CARNE"),
    7064: F(8, leftover=1923, name="EGG_AND_TOMATO"),
    7066: F(0, leftover=1923, name="MUSHROOM_AND_ONION"),
    7068: F(13, leftover=1923, name="TUNA_AND_CORN"),
    7070: F(0, leftover=1923, name="MINCED_MEAT"),
    7072: F(0, leftover=1923, name="SPICY_SAUCE"),
    7078: F(5, leftover=1923, name="SCRAMBLED_EGG"),
    7082: F(5, leftover=1923, name="FRIED_MUSHROOMS"),
    7084: F(0, leftover=1923, name="FRIED_ONIONS"),
    7086: F(10, leftover=1923, name="CHOPPED_TUNA"),
    7088: F(0, name="SWEETCORN"),
    7223: F(7, name="ROAST_RABBIT"),
    7228: F(10, name="ROASTED_CHOMPY"),
    7479: F(0, leftover=1923, name="SPICY_STEW"),
    7521: F(2, leftover=7523, name="COOKED_CRAB_MEAT1"),
    7523: F(2, leftover=7524, name="COOKED_CRAB_MEAT2"),
    7524: F(2, leftover=7525, name="COOKED_CRAB_MEAT3"),
    7525: F(2, leftover=7526, name="COOKED_CRAB_MEAT4"),
    7526: F(2, name="COOKED_CRAB_MEAT5"),
    7530: F(11, name="COOKED_FISHCAKE"),
    7568: F(15, name="COOKED_JUBBLY"),
    7572: F(5, name="RED_BANANA"),
    7573: F(5, name="TCHIKI_MONKEY_NUTS"),
    7574: F(2, start='You eat the sliced red banana. Yum.', end=None, name="SLICED_RED_BANANA"),
    7575: F(5, start='You eat the Tchiki monkey nut paste. It sticks to the roof of your mouth.', end=None, name="TCHIKI_NUT_PASTE"),
    7579: F(20, name="STUFFED_SNAKE"),
    7934: F(10, name="FIELD_RATION"),
    7943: F(1, name="FRESH_MONKFISH"),
    7946: F(16, name="MONKFISH"),
    9052: F(3, start="Juices spurt into your mouth as you chew. It's tastier than it looks.", end=None, name="LOCUST_MEAT"),
    9527: F(11, name="ALT_FRUIT_BATTA"),
    9529: F(11, name="ALT_TOAD_BATTA"),
    9531: F(11, name="ALT_WORM_BATTA"),
    9533: F(11, name="ALT_VEGETABLE_BATTA"),
    9535: F(11, name="ALT_CHEESE_TOM_BATTA"),
    9538: F(8, name="ALT_TOAD_CRUNCHIES"),
    9540: F(7, name="ALT_SPICY_CRUNCHIES"),
    9542: F(8, name="ALT_WORM_CRUNCHIES"),
    9544: F(7, name="ALT_CHOCCHIP_CRUNCHIES"),
    9547: F(12, name="ALT_WORM_HOLE"),
    9549: F(12, name="ALT_VEG_BALL"),
    9551: F(15, name="ALT_TANGLED_TOADS_LEGS"),
    9553: F(15, name="ALT_CHOCOLATE_BOMB"),
    9980: F(6, name="ROAST_BIRD_MEAT"),
    9988: F(8, name="ROAST_BEAST_MEAT"),
    9994: F(0, leftover=1923, name="SPICY_TOMATO"),
    9996: F(0, leftover=1923, name="SPICY_MINCED_MEAT"),
    10136: F(11, name="RAINBOW_FISH"),
    10960: F(2, name="GREEN_GLOOP_SOUP"),
    10962: F(2, name="FROGBURGER"),
    10963: F(2, name="COATED_FROGS_LEGS"),
    10964: F(2, name="BAT_SHISH"),
    10965: F(2, name="FINGERS"),
    10966: F(2, name="GRUBS_A_LA_MODE"),
    10967: F(2, name="ROAST_FROG"),
    10968: F(2, name="MUSHROOMS"),
    10969: F(2, name="FILLETS"),
    10971: F(10, name="EEL_SUSHI"),
    11205: F(0, name="SHRUNK_OGLEROOT"),
    11324: F(3, name="ROE"),
    11326: F(3, name="CAVIAR"),
    11910: F(2, name="CHOCOLATE_STRAWBERRY"),
    11936: F(22, name="DARK_CRAB"),
    13339: F(0, name="SACRED_EEL"),
    13403: F(0, name="SERVERY_MEAT_PIE"),
    13409: F(0, name="SERVERY_PLAIN_PIZZA"),
    13412: F(0, name="SERVERY_PINEAPPLE_PIZZA"),
    13413: F(0, name="SERVERY_COOKED_MEAT"),
    13414: F(0, name="SERVERY_POTATO"),
    13418: F(0, name="SERVERY_STEW"),
    13426: F(0, name="GOLOVANOVA_FRUIT"),
    13427: F(0, name="BOLOGANO_FRUIT"),
    13428: F(0, name="LOGAVANO_FRUIT"),
    20390: F(20, name="ALT_2_SHARK"),
    20547: F(16, name="ALT_MONKFISH"),
    20856: F(5, name="PYSK_FISH"),
    20858: F(8, name="SUPHI_FISH"),
    20860: F(11, name="LECKISH_FISH"),
    20862: F(14, name="BRAWK_FISH"),
    20864: F(17, name="MYCIL_FISH"),
    20866: F(20, name="ROQED_FISH"),
    20868: F(23, name="KYREN_FISH"),
    20873: F(8, name="PRAEL_BAT"),
    20875: F(11, name="GIRAL_BAT"),
    20877: F(14, name="PHLUXIA_BAT"),
    20879: F(17, name="KRYKET_BAT"),
    20881: F(20, name="MURNG_BAT"),
    22929: F(10, name="DRAGONFRUIT"),
    23874: F(20, start='You eat the food.', end='It heals some health.', name="PADDLEFISH"),
    24782: F(5, start='It heals some health, and tastes concerningly nice.', name="MYSTERY_MEAT"),
    # -----------------------------------------------------------------
    # SPECIALS — hand-ported from Food.java enum bodies (all 55 read).
    # -----------------------------------------------------------------
    # Jangerberries: pure boost berry (att +2, str +1, prayer +1, def -1)
    247: F(0, boosts=(("boost", ATT, 0, 2), ("boost", STR, 0, 1),
                      ("restore", PRAY, 0, 1), ("debuff", DEF, 0, 1)),
           name="JANGERBERRIES"),
    # Strange fruit: +30 run energy, cures poison
    464: F(0, effect="run_30_cure", name="STRANGE_FRUIT"),
    # Ugthanki kebabs: heal 19, "Yum!" when it actually healed
    1883: F(19, effect="yum", name="SMELLY_UGTHANKI_KEBAB"),
    1885: F(19, effect="yum", name="FRESH_UGTHANKI_KEBAB"),
    # Onion family: tearful end message (gender fixed male — appearance
    # block hardcodes gender 0, player_info.py:1013)
    1957: F(1, end_fn="onion", name="ONION"),
    1871: F(1, leftover=1923, end_fn="onion", name="CHOPPED_ONION"),
    1875: F(3, leftover=1923, end_fn="onion", name="ONION_AND_TOMATO"),
    # Kebab: random outcome table (Food.java KEBAB body, roll 1-100)
    1971: F(0, effect="kebab", end=None, name="KEBAB"),
    # Rotten apple: no heal, spit it out
    1984: F(0, start="It's rotten, you spit it out.", end=None,
            effect="yuck", name="ROTTEN_APPLE"),
    # Rock cake: ForceTalk + ceil(10% of CURRENT hp) self-hit (hp > 1)
    2379: F(0, end=None, effect="rock_cake", name="ROCK_CAKE"),
    # Cave nightshade: ForceTalk + min(hp-1, 15) self-hit
    2398: F(0, end=None, effect="cave_nightshade", name="CAVE_NIGHTSHADE"),
    # Cooked karambwan: the combo food (karambwan clock only)
    3144: F(18, combo=True, name="COOKED_KARAMBWAN"),
    # Poison karambwan: min(hp-1, 5) poison-splat self-hit
    3146: F(0, end=None, effect="poison_karambwan", name="POISON_KARAMBWAN"),
    # Random-range heals
    3369: F(0, heal_range=(5, 7), name="THIN_SNAIL_MEAT"),
    3373: F(0, heal_range=(7, 9), name="FAT_SNAIL_MEAT"),
    3381: F(0, heal_range=(6, 10), name="COOKED_SLIMY_EEL"),
    5003: F(0, heal_range=(8, 12), name="CAVE_EEL"),
    5004: F(0, heal_range=(3, 6), start="You eat the frogspawn. Yuck!",
            end=None, name="FROG_SPAWN"),
    6297: F(0, heal_range=(7, 10), effect="spider_stick",
            name="SPIDER_ON_STICK"),
    6299: F(0, heal_range=(7, 10), name="SPIDER_ON_SHAFT"),
    # %-of-max heals (ceil)
    5504: F(0, heal_pct=0.06, name="STRAWBERRY"),
    5984: F(0, heal_pct=0.05, name="WATERMELON_SLICE"),
    5988: F(0, heal_pct=0.10, name="COOKED_SWEETCORN"),
    # Run-energy foods
    5972: F(8, effect="run_5", name="PAPAYA_FRUIT"),
    6311: F(12, effect="run_50", name="GOUT_TUBER"),
    6469: F(3, effect="run_rnd_5_10", name="WHITE_TREE_FRUIT"),
    9475: F(0, effect="run_50", name="MINT_CAKE"),
    # Stackable purple sweets: heal 1-3 + 10 run energy (Inferno wrapper
    # gate dropped — no Inferno area exists)
    10476: F(0, heal_range=(1, 3), effect="run_10",
             name="STACKABLE_PURPLE_SWEETS"),
    # Loach: heal 3, cooking +1
    10970: F(3, boosts=(("boost", COOK, 0, 1),), name="LOACH"),
    # Skill pies (full -> half -> pie dish 2313)
    7178: F(6, leftover=7180, boosts=(("boost", FARM, 0, 3),),
            name="GARDEN_PIE"),
    7180: F(6, leftover=2313, boosts=(("boost", FARM, 0, 3),),
            name="HALF_A_GARDEN_PIE"),
    7188: F(6, leftover=7190, boosts=(("boost", FISH, 0, 3),),
            name="FISH_PIE"),
    7190: F(6, leftover=2313, boosts=(("boost", FISH, 0, 3),),
            name="HALF_A_FISH_PIE"),
    7198: F(8, leftover=7200, boosts=(("boost", FISH, 0, 5),),
            name="ADMIRAL_PIE"),
    7200: F(8, leftover=2313, boosts=(("boost", FISH, 0, 5),),
            name="HALF_AN_ADMIRAL_PIE"),
    7208: F(11, leftover=7210, boosts=(("boost", SLAY, 0, 5),
                                       ("boost", RNG, 0, 4)),
            name="WILD_PIE"),
    7210: F(11, leftover=2313, boosts=(("boost", SLAY, 0, 5),
                                       ("boost", RNG, 0, 4)),
            name="HALF_A_WILD_PIE"),
    7218: F(11, leftover=7220, boosts=(("boost", AGI, 0, 5),),
            effect="run_10", name="SUMMER_PIE"),
    7220: F(11, leftover=2313, boosts=(("boost", AGI, 0, 5),),
            effect="run_10", name="HALF_A_SUMMER_PIE"),
    19662: F(7, leftover=19659, boosts=(("boost", HERB, 0, 4),),
             name="BOTANICAL_PIE"),
    19659: F(7, leftover=2313, boosts=(("boost", HERB, 0, 4),),
             name="HALF_A_BOTANICAL_PIE"),
    21690: F(8, leftover=21687, boosts=(("boost", CRA, 0, 4),),
             name="MUSHROOM_PIE"),
    21687: F(8, leftover=2313, boosts=(("boost", CRA, 0, 4),),
             name="HALF_A_MUSHROOM_PIE"),
    22795: F(20, leftover=22792, boosts=(("boost", FLE, 0, 4),),
             name="DRAGONFRUIT_PIE"),
    22792: F(20, leftover=2313, boosts=(("boost", FLE, 0, 4),),
             name="HALF_A_DRAGONFRUIT_PIE"),
    # Anglerfish: tiered overheal (heal_fn owns cap AND amount)
    13441: F(0, heal_fn="anglerfish", end_fn="anglerfish",
             name="ANGLERFISH"),
    # Psykk bat: heal 23 (CoX psykk raid effect out of scope — flagged)
    20883: F(23, name="PSYKK_BAT"),
    # Cooked mystery meat
    24785: F(5, end="It heals some health, and tastes concerningly nice.",
             name="COOKED_MYSTERY_MEAT"),
    # Gauntlet paddlefish: karambwan-class combo foods
    25958: F(16, combo=True, name="CORRUPTED_PADDLEFISH"),
    25960: F(16, combo=True, name="CRYSTAL_PADDLEFISH"),
    # Honey locust: heal 20, may overheal to base+20
    27351: F(20, heal_fn="overheal_flat", name="HONEY_LOCUST"),
    # Silk dressing: heal-over-time, 100 ticks (Zenyte TickVariable
    # SILK_DRESSING; implemented as +1 hp/tick while active — flagged
    # approximation)
    27323: F(0, leftover=27325, start=None,
             end="You consume the silk dressing.",
             heal_fn="silk_dressing", name="SILK_DRESSING_2"),
    27325: F(0, start=None, end="You consume the silk dressing.",
             heal_fn="silk_dressing", name="SILK_DRESSING_1"),
    # Blighted foods: wilderness-only (GATES["wilderness"], default deny)
    24589: F(22, gate="wilderness", name="BLIGHTED_MANTA_RAY"),
    24592: F(0, heal_fn="anglerfish", end_fn="anglerfish",
             gate="wilderness", name="BLIGHTED_ANGLERFISH"),
    24595: F(18, combo=True, gate="wilderness",
             name="BLIGHTED_KARAMBWAN"),
}

# ---------------------------------------------------------------------------
# Inedible foods — Food.java canConsume()->false entries. Eat op prints
# the deny line and consumes nothing. None = generic fallback.
# ---------------------------------------------------------------------------

INEDIBLE_FOODS = {
    1851: "You can't consume the pineapple whole!",  # TENTI_PINEAPPLE
    2114: "You can't consume the pineapple whole!",  # PINEAPPLE
    2173: "This gnomebowl doesn't look very appetising.",  # ODD_GNOMEBOWL
    2179: 'I should finish the bowl first.',  # UNFINISHED_CHOCOLATE_BOWL_1
    2181: 'I should finish the bowl first.',  # UNFINISHED_CHOCOLATE_BOWL_2
    2183: 'I should finish the bowl first.',  # UNFINISHED_CHOCOLATE_BOWL_3
    2189: 'I should finish the bowl first.',  # UNFINISHED_WORMHOLE_BOWL
    2193: 'I should finish the bowl first.',  # UNFINISHED_VEG_BOWL
    2197: "These crunchies doesn't look very appetising.",  # ODD_CRUNCHIES
    2207: 'I should finish these crunchies first.',  # UNFINISHED_CHOCO_CRUNCHY
    2211: 'I should finish these crunchies first.',  # UNFINISHED_SPICY_CRUNCHIES
    2215: 'I should finish these crunchies first.',  # UNFINISHED_TOAD_CRUNCHIES
    2245: "This batta doesn't look very appetising.",  # ODD_BATTA
    2251: 'I should finish this batta first.',  # UNFINISHED_WORM_BATTA
    2257: 'I should finish this batta first.',  # UNFINISHED_CHEESE_TOM_BATTA
    2261: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA1
    2263: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA2
    2265: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA3
    2267: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA4
    2269: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA5
    2271: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA6
    2273: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA7
    2275: 'I should finish this batta first.',  # UNFINISHED_FRUIT_BATTA8
    2279: 'I should finish this batta first.',  # UNFINISHED_VEGETABLE_BATTA
    3168: 'You really, really do not want to eat that.',  # SEAWEED_SANDWICH
    5982: "You can't consume the watermelon whole!",  # WATERMELON
    6202: "It looks vile and smells even worse. You're not eating that!",  # FISHLIKE_THING
    6206: "It looks vile and smells even worse. You're not eating that!",  # ALT_FISHLIKE_THING
    6768: 'Ummm... let me think about this one.....No! That would be stupid.',  # POISONED_CHEESE
    21293: "Removing the eel from the lava has caused it to harden. You don't want to test your teeth against one of these.",  # INFERNAL_EEL
}

# ---------------------------------------------------------------------------
# Potions — Potion.java, in-scope set (skipped: DivinePotion.kt,
# GourdPotion/Ale/KegAle/BarbarianMix/Drink — follow-up wave; EGNIOL —
# needs the Gauntlet).
# ---------------------------------------------------------------------------

P, B, R, D = PotionDef, "boost", "restore", "debuff"
_5CMB = (ATT, STR, DEF, MAG, RNG)      # the 5 overload/salt skills
_FOUL = "You drink some of the foul liquid."
_TANGY = "You drink some of your %s. It's a little tangy."
_NMZ_OVL = "You can only sip an overload while in the Nightmare zone."
_NMZ_POT = "You can only sip the potion while in the Nightmare zone."

# restore-all helper (Skills.getAllSkillsExcluding ports)
def _restore_all(perc, amt, *exclude):
    return tuple((R, s, perc, amt) for s in range(23) if s not in exclude)

POTIONS = (
    P("strength", (119, 117, 115, 113), ((B, STR, 0.10, 3),)),
    P("attack", (125, 123, 121, 2428), ((B, ATT, 0.10, 3),)),
    P("defence", (137, 135, 133, 2432), ((B, DEF, 0.10, 3),)),
    P("super_attack", (149, 147, 145, 2436), ((B, ATT, 0.15, 5),)),
    P("fishing", (155, 153, 151, 2438), ((B, FISH, 0, 3),)),
    P("super_strength", (161, 159, 157, 2440), ((B, STR, 0.15, 5),)),
    P("super_defence", (167, 165, 163, 2442), ((B, DEF, 0.15, 5),)),
    P("ranging", (173, 171, 169, 2444), ((B, RNG, 0.10, 4),)),
    # Zamorak brew: boosts + 12%-of-current-hp self hit
    P("zamorak_brew", (193, 191, 189, 2450),
      ((B, ATT, 0.20, 2), (B, STR, 0.12, 2), (D, DEF, 0.10, 2),
       (R, PRAY, 0.10, 0)),
      effect="zamorak_damage", start=_FOUL),
    P("agility", (3038, 3036, 3034, 3032), ((B, AGI, 0, 3),)),
    P("magic", (3046, 3044, 3042, 3040), ((B, MAG, 0, 4),)),
    # Saradomin brew: hp/def up, everything offensive down
    P("saradomin_brew", (6691, 6689, 6687, 6685),
      ((B, HP, 0.15, 2), (B, DEF, 0.20, 2), (D, STR, 0.10, 2),
       (D, ATT, 0.10, 2), (D, MAG, 0.10, 2), (D, RNG, 0.10, 2)),
      start=_FOUL),
    P("magic_essence", (9024, 9023, 9022, 9021), ((B, MAG, 0, 3),)),
    P("combat", (9745, 9743, 9741, 9739),
      ((B, ATT, 0.10, 3), (B, STR, 0.10, 3))),
    P("hunter", (10004, 10002, 10000, 9998), ((B, HUNT, 0, 3),)),
    P("super_ranging", (11725, 11724, 11723, 11722),
      ((B, RNG, 0.15, 5),), gate="nmz_overload"),
    P("super_magic", (11729, 11728, 11727, 11726),
      ((B, MAG, 0.15, 5),), gate="nmz_overload"),
    P("ancient_brew", (26346, 26344, 26342, 26340),
      ((B, MAG, 0.05, 2), ("capped", PRAY, 0.10, 2, 0.05, 0),
       (D, ATT, 0.10, 2), (D, STR, 0.10, 2), (D, DEF, 0.10, 2))),
    P("super_combat", (12701, 12699, 12697, 12695),
      ((B, ATT, 0.15, 5), (B, STR, 0.15, 5), (B, DEF, 0.15, 5))),
    P("alt_prayer", (20396, 20395, 20394, 20393), ((R, PRAY, 0.25, 7),)),
    P("battlemage", (22458, 22455, 22452, 22449),
      ((B, MAG, 0, 4), (B, DEF, 0.15, 5)), start=_TANGY),
    P("bastion", (22470, 22467, 22464, 22461),
      ((B, RNG, 0.10, 4), (B, DEF, 0.15, 5)), start=_TANGY),
    P("prayer", (143, 141, 139, 2434), ((R, PRAY, 0.25, 7),)),
    P("antipoison", (179, 177, 175, 2446), effect="antipoison_150"),
    P("superantipoison", (185, 183, 181, 2448), effect="antipoison_600"),
    P("antifire", (2458, 2456, 2454, 2452), effect="antifire_600"),
    P("energy", (3014, 3012, 3010, 3008), effect="run_10"),
    P("super_energy", (3022, 3020, 3018, 3016), effect="run_20"),
    P("relicyms_balm", (4848, 4846, 4844, 4842), effect="relicym"),
    P("antidote_plus", (5949, 5947, 5945, 5943), effect="antipoison_900"),
    P("antidote_plus_plus", (5958, 5956, 5954, 5952),
      effect="antidote_pp"),
    P("extended_antifire", (11957, 11955, 11953, 11951),
      effect="antifire_1200"),
    P("stamina", (12631, 12629, 12627, 12625), effect="stamina"),
    P("anti_venom", (12911, 12909, 12907, 12905), effect="anti_venom"),
    P("anti_venom_plus", (12919, 12917, 12915, 12913),
      effect="anti_venom_plus"),
    P("extended_anti_venom", (29833, 29830, 29827, 29824),
      effect="ext_anti_venom"),
    P("alt_super_energy", (20551, 20550, 20549, 20548), effect="run_20"),
    P("super_antifire", (21987, 21984, 21981, 21978),
      effect="super_antifire_300"),
    P("extended_super_antifire", (22218, 22215, 22212, 22209),
      effect="super_antifire_600"),
    P("restore", (131, 129, 127, 2430),
      tuple((R, s, 0.30, 10) for s in (DEF, ATT, STR, MAG, RNG))),
    P("super_restore", (3030, 3028, 3026, 3024), _restore_all(0.25, 8, HP)),
    P("sanfew_serum", (10931, 10929, 10927, 10925),
      _restore_all(0.25, 8, HP), effect="sanfew",
      start="You drink some of your Sanfew serum."),
    P("overload", (11733, 11732, 11731, 11730), gate="nmz_overload"),
    # Guthix rest: tea cup chain, +5 hp boost, +5 run, eases toxins
    P("guthix_rest", (4423, 4421, 4419, 4417), ((B, HP, 0, 5),),
      effect="guthix_rest", vial=1980,
      start="You drink the herbal tea.",
      end="The potion restores some energy.",
      empty="You have finished your potion."),
    P("absorption", (11737, 11736, 11735, 11734), gate="nmz_potion"),
    # Forgotten brew — NR Boost(MAGIC, 0.08F, 30): the 30 looks like a
    # 10x typo (wiki: 3 + 8%). Ported as 3.
    P("forgotten_brew", (27638, 27635, 27632, 27629),
      ((R, PRAY, 0.25, 8), (B, MAG, 0.08, 3), (D, STR, 0.10, 2),
       (D, ATT, 0.10, 2), (D, DEF, 0.10, 2))),
    # --- TOA supplies: 2-4 dose chains that end with NOTHING (vial=None),
    #     gated on GATES["toa"] (deny until the ToA module registers it)
    P("toa_nectar", (27321, 27319, 27317, 27315),
      ((B, HP, 0.15, 3), (D, DEF, 0.05, 5), (D, STR, 0.05, 5),
       (D, ATT, 0.05, 5), (D, MAG, 0.05, 5), (D, RNG, 0.05, 5)),
      gate="toa", vial=None,
      start="You drink some of the nectar. It hurts! This was not made"
            " for mortals."),
    P("toa_tears", (27333, 27331, 27329, 27327),
      _restore_all(0.25, 3, HP, PRAY), effect="toa_tears", gate="toa",
      vial=None),
    P("toa_ambrosia", (27349, 27347), effect="toa_ambrosia", gate="toa",
      vial=None, start="You drink the ambrosia. You feel reinvigorated."),
    P("toa_salt", (27345, 27343), effect="toa_salt", gate="toa",
      vial=None, start="You crush the salts. Your heart rate increases.",
      end="You have 1 dose left.",
      empty="You've used all of the remaining salt."),
    P("blessed_crystal_scarab", (27337, 27335), effect="toa_scarab",
      gate="toa", vial=None,
      start="You consume the blessed crystal scarab.",
      end="You have 1 dose left.", empty="There is nothing left."),
    P("toa_adrenaline", (27341, 27339), effect="toa_adrenaline",
      gate="toa", vial=None,
      start="You drink some of the potion, reducing the energy cost of"
            " your special attacks."),
    # Blighted super restore: wilderness-gated, prayer-scaled restore
    P("blighted_super_restore", (24605, 24603, 24601, 24598),
      effect="blighted_super_restore", gate="wilderness"),
)
