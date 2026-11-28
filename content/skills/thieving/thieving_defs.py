"""
content/skills/thieving/thieving_defs.py — the Thieving tables.

PURE DATA. No logic, no engine imports — same contract as
woodcutting_defs / mining_defs, so the generic table validator can run
over it and every row can be reviewed against the source without
reading code.

Ported from offline_play_skills_v4 skill_archive/thieving/ (a
Zenyte-based server):
    StallType.java + Stall.java   -> STALL_KINDS + STALLS
    PocketData.java               -> PICKPOCKETS
    CoinPouch.java                -> COIN_POUCHES
OpenRune and rsmod ship NO thieving, so the archive is the porting
source (mechanics) and the rev-239 cache is the id authority.

ID VERIFICATION. Every loc referenced below was machine-checked against
rev-239 dump.loc (all 29 archive placements resolve, plus the 18
rev-239 extensions), every obj against dump.obj, and every explicit
npc id against dump.npc. Numeric obj ids are kept rather than syms so
the big loot tables diff line-for-line against PocketData.java; each
carries its display name as a comment. Locs and pouches use sym names
(they are load-bearing for the swap/open mechanics).

CACHE-CORRECTED POUCH ASSIGNMENTS. Zenyte repurposed several real coin
pouches for its custom "home coin stalls" and gave the displaced NPCs a
shared generic pouch. dump.obj names the true owners, so five
assignments below diverge from CoinPouch.java deliberately:
    bearded Pollnivnian bandit -> pickpocket_coin_pouch_bandit2 (22529)
    Bandit (desert, lvl 53)    -> pickpocket_coin_pouch_desertbandit (22530)
    Pollnivnian bandit         -> pickpocket_coin_pouch_bandit (22532)
    Menaphite Thug             -> pickpocket_coin_pouch_menaphite (22534)
    Vyre                       -> pickpocket_coin_pouch_vyre (24703)
(Zenyte's HOME/LDI coin stalls themselves are custom content with no
rev-239 locs and are NOT ported.)

SEMANTICS KEPT VERBATIM FROM THE ARCHIVE (counter-intuitive but they
diff cleanly against the Java):
  * StallKind.time is the archive's raw `time` field; the plugin
    converts it exactly as StallThieving.spawnEmptyStall does:
    respawn_ticks = max(1, time // 5). (Zenyte's own numbers — the
    live game's respawn times differ; retune here later if wanted.)
  * Weighted STALL tables roll uniform 0..100 and accumulate over the
    item list in REVERSE; weighted POCKET tables roll an integer
    0..total_weight and accumulate FORWARD. Two different algorithms
    in the source, both preserved in thieving.py.
  * success_level can be NEGATIVE (Man is -40): it feeds Zenyte's
    Thieving.success() linear formula, not the rsmod low/high curve.
    Migrating pickpocket rates onto success_rate.py low/high pairs
    from the wiki is a flagged follow-up (see thieving.py header).
"""

from dataclasses import dataclass

MAX_POUCHES_PER_STACK = 28   # CoinPouch.MAX_POUCHES_PER_STACK


def _i(obj, lo=1, hi=None, w=0.0):
    """One loot row -> (obj, lo, hi, weight). Mirrors ImmutableItem:
    _i(x) = 1 of x; _i(x, n) = n of x; _i(x, lo, hi) = lo..hi of x;
    the 4th arg is the weight, read only by weighted tables."""
    return (obj, lo, (lo if hi is None else hi), w)


# ══════════════════════════════════════════════════════════════════
# Coin pouches — CoinPouch.java, cache-corrected (see header).
# {pouch obj sym: (min_coins, max_coins)} granted per pouch opened.
# All 19 syms verified against dump.obj; all stackable=yes.
# ══════════════════════════════════════════════════════════════════

COIN_POUCHES = {
    "pickpocket_coin_pouch_citizen":      (3, 3),      # Man / Woman
    "pickpocket_coin_pouch_farmer":       (9, 9),
    "pickpocket_coin_pouch_ham":          (1, 21),
    "pickpocket_coin_pouch_warrior":      (18, 18),
    "pickpocket_coin_pouch_rogue":        (25, 40),
    "pickpocket_coin_pouch_cavegoblin":   (11, 48),
    "pickpocket_coin_pouch_guard":        (30, 30),
    "pickpocket_coin_pouch_fremennik":    (30, 30),
    "pickpocket_coin_pouch_bandit2":      (40, 40),   # bearded Pollniv.
    "pickpocket_coin_pouch_desertbandit": (40, 40),
    "pickpocket_coin_pouch_knight":       (50, 50),
    "pickpocket_coin_pouch_bandit":       (40, 40),   # Pollnivnian
    "pickpocket_coin_pouch_watchman":     (60, 60),
    "pickpocket_coin_pouch_menaphite":    (40, 40),
    "pickpocket_coin_pouch_paladin":      (80, 80),
    "pickpocket_coin_pouch_gnome":        (300, 300),
    "pickpocket_coin_pouch_hero":         (200, 300),
    "pickpocket_coin_pouch_elf":          (280, 350),
    "pickpocket_coin_pouch_vyre":         (280, 350),  # Zenyte gave
                                                       # vyres the elf
                                                       # amounts
}

# Rogue outfit (Pickpocket.java): 1-in-ROGUE_FIND_DENOM per successful
# pickpocket finds the next missing piece (Utils.random(200) == 0).
# The archive's acquisition order is kept: boots, gloves, mask,
# trousers, top. Worn pieces also drive the double-loot roll in
# thieving.py (+20% chance per worn piece). Syms verified: the cache
# calls the set roguesden_*.
ROGUE_FIND_DENOM = 201
ROGUE_PIECES = (
    ("roguesden_boots",  "some rogue boots"),
    ("roguesden_gloves", "some rogue gloves"),
    ("roguesden_helm",   "a rogue mask"),
    ("roguesden_legs",   "some rogue trousers"),
    ("roguesden_body",   "a rogue top"),
)


# ══════════════════════════════════════════════════════════════════
# Stalls — StallType.java (+ Stall.java for placements)
# ══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class StallKind:
    """One StallType row. `time` is the archive's raw field — the
    plugin derives respawn ticks from it (max(1, time // 5)), exactly
    mirroring StallThieving.spawnEmptyStall. randomize=True picks a
    loot row uniformly; False runs the reverse-accumulate weighted
    roll. An empty items tuple (the archive's coin stalls) yields
    nothing — none of those survive the port, but the branch is kept
    so a future custom stall can use it."""
    name: str
    level: int
    xp: float
    time: int
    randomize: bool
    items: tuple = ()


VEGETABLE = StallKind("vegetable", 2, 10.0, 3, True, (
    _i(1957),                       # Onion
    _i(1965),                       # Cabbage
    _i(1942),                       # Potato
    _i(1982),                       # Tomato
    _i(1550),                       # Garlic
))
BAKER = StallKind("baker's", 5, 16.0, 3, False, (
    _i(1891, 1, 1, 63),             # Cake
    _i(1901, 1, 1, 9),              # Chocolate slice
    _i(2309, 1, 1, 28),             # Bread
))
CRAFTING = StallKind("crafting", 5, 16.0, 12, True, (
    _i(1755),                       # Chisel
    _i(1952),                       # Ring mould
    _i(1957),                       # Onion (archive quirk, kept)
))
FOOD = StallKind("food", 5, 16.0, 12, True, (
    _i(1963),                       # Banana
))
GENERAL = StallKind("general", 5, 16.0, 12, True, (
    _i(1931),                       # Pot
    _i(2347),                       # Hammer
    _i(590),                        # Tinderbox
))
TEA = StallKind("tea", 5, 16.0, 12, True, (
    _i(1978),                       # Cup of tea
))
SILK = StallKind("silk", 20, 24.0, 8, True, (
    _i(950),                        # Silk
))
WINE = StallKind("wine", 22, 27.0, 27, True, (
    _i(1937),                       # Jug of water
    _i(1993),                       # Jug of wine
    _i(1987),                       # Grapes
    _i(3732),                       # Kebab
    _i(7919),                       # Bottle of wine
))
FRUIT = StallKind("fruit", 25, 28.5, 3, False, (
    _i(1955, 1, 1, 39),             # Cooking apple
    _i(5504, 1, 1, 3),              # Strawberry
    _i(1963, 1, 1, 17),             # Banana
    _i(1951, 1, 1, 7),              # Redberries
    _i(247, 1, 1, 10),              # Jangerberries
    _i(464, 1, 1, 3),               # Lemon
    _i(2120, 1, 1, 4),              # Strange fruit
    _i(2102, 1, 1, 8),              # Lime
    _i(2114, 1, 1, 6),              # Pineapple
    _i(5972, 1, 1, 1),              # Papaya fruit
    _i(19653, 1, 1, 2),             # Golovanova fruit top
))
SEED = StallKind("seed", 27, 10.0, 30, True, (
    _i(5318, 1, 3),                 # Potato seed
    _i(5319, 1, 3),                 # Onion seed
    _i(5322, 1, 2),                 # Tomato seed
    _i(5320),                       # Sweetcorn seed
    _i(5323),                       # Strawberry seed
    _i(5321),                       # Watermelon seed
    _i(5305),                       # Barley seed
    _i(5307),                       # Hammerstone seed
    _i(5308),                       # Asgarnian seed
    _i(5306),                       # Jute seed
    _i(5309),                       # Yanillian seed
    _i(5310),                       # Krandorian seed
    _i(5311),                       # Wildblood seed
    _i(5096),                       # Marigold seed
    _i(5097),                       # Rosemary seed
    _i(5098),                       # Nasturtium seed
))
FUR = StallKind("fur", 35, 36.0, 17, True, (
    _i(958),                        # Grey wolf fur
))
FISH = StallKind("fish", 42, 42.0, 17, False, (
    _i(331, 1, 1, 52),              # Raw salmon
    _i(359, 1, 1, 30),              # Raw tuna
    _i(377, 1, 1, 18),              # Raw lobster
))
CROSSBOW = StallKind("crossbow", 49, 52.0, 16, True, (
    _i(877, 1, 3),                  # Bronze bolts
    _i(9420),                       # Bronze limbs
    _i(9440),                       # Wooden stock
))
SILVER = StallKind("silver", 50, 54.0, 50, True, (
    _i(442),                        # Silver ore
))
SPICE = StallKind("spice", 65, 81.0, 133, True, (
    _i(2007),                       # Spice
))
MAGIC = StallKind("magic", 65, 100.0, 133, True, (
    _i(556, 1, 15),                 # Air rune
    _i(557, 1, 15),                 # Earth rune
    _i(554, 1, 15),                 # Fire rune
    _i(555, 1, 15),                 # Water rune
    _i(563),                        # Law rune
))
SCIMITAR = StallKind("scimitar", 65, 100.0, 133, True, (
    _i(1323),                       # Iron scimitar
))
GEM = StallKind("gem", 75, 160.0, 300, False, (
    _i(1623, 1, 1, 44),             # Uncut sapphire
    _i(1621, 1, 1, 30),             # Uncut emerald
    _i(1619, 1, 1, 20),             # Uncut ruby
    _i(1617, 1, 1, 6),              # Uncut diamond
))
TZHAAR_GEM = StallKind("gem", 75, 160.0, 300, False, (
    _i(1623, 1, 1, 23),             # Uncut sapphire
    _i(1621, 1, 1, 12),             # Uncut emerald
    _i(1619, 1, 1, 10),             # Uncut ruby
    _i(1617, 1, 1, 6),              # Uncut diamond
    _i(1607, 1, 1, 23),             # Sapphire
    _i(1605, 1, 1, 12),             # Emerald
    _i(1603, 1, 1, 10),             # Ruby
    _i(1601, 1, 1, 6),              # Diamond
    _i(1631, 1, 1, 3),              # Uncut dragonstone
    _i(6573, 1, 1, 0.02),           # Onyx
))
TZHAAR_ORE = StallKind("ore", 82, 180.0, 100, False, (
    _i(440, 1, 1, 30),              # Iron ore
    _i(453, 1, 1, 25),              # Coal
    _i(442, 1, 1, 15),              # Silver ore
    _i(444, 1, 1, 12),              # Gold ore
    _i(447, 1, 1, 10),              # Mithril ore
    _i(449, 1, 1, 6),               # Adamantite ore
    _i(451, 1, 1, 2),               # Runite ore
))


@dataclass(frozen=True)
class StallNode:
    """One placeable stall: the live loc sym, its empty (depleted)
    counterpart sym, and the StallKind it serves."""
    loc: str
    empty: str
    kind: StallKind


# 47 stalls. The first block is Stall.java one-for-one (every id
# re-verified as a rev-239 sym); the second block is rev-239 coverage
# the archive predates — every entry there carries op2=Steal-from in
# dump.loc and maps to an existing StallKind by its stall name.
# NOT ported: the 6 custom Zenyte coin stalls (no rev-239 locs), the
# Icthlarin's/Contact! quest-instance tea stalls, the Warrens fish
# stall (no verified empty counterpart), and the Port Roberts
# cannonball stall (no archetype) — the last two will surface in
# ::skillgaps when clicked, which is the intended worklist.
STALLS = [
    # --- Stall.java placements -----------------------------------
    StallNode("tea_stall", "market", TEA),                  # 635/634
    StallNode("viking_fish_market", "viking_market", FISH), # 4277/4276
    StallNode("viking_fur_market", "viking_market", FUR),   # 4278
    StallNode("misc_fish_market", "market", FISH),          # 4705
    StallNode("misc_veg_market", "market", VEGETABLE),      # 4706
    StallNode("etc_fish_market", "market", FISH),           # 4707
    StallNode("etc_veg_market", "market", VEGETABLE),       # 4708
    StallNode("mm_stall_food", "mm_desk", FOOD),            # 4875/4797
    StallNode("mm_stall_general", "mm_desk", GENERAL),      # 4876
    StallNode("mm_stall_magic", "mm_desk", MAGIC),          # 4877
    StallNode("mm_stall_scimitar", "mm_desk", SCIMITAR),    # 4878
    StallNode("mm_stall_crafting", "mm_desk", CRAFTING),    # 4874
    StallNode("dwarf_market_gems",                          # 6162/6984
              "dwarf_market_empty_stall", GEM),
    StallNode("dwarf_market_bakery",
              "dwarf_market_empty_stall", BAKER),           # 6163
    StallNode("dwarf_market_silver",
              "dwarf_market_empty_stall", SILVER),          # 6164
    StallNode("dwarf_market_clothes",
              "dwarf_market_empty_stall", SILK),            # 6165
    StallNode("dwarf_market_crafting",
              "dwarf_market_empty_stall", CRAFTING),        # 6166
    StallNode("xbows_dwarf_market",
              "dwarf_market_empty_stall", CROSSBOW),        # 17031
    StallNode("seed_stall", "market", SEED),                # 7053/634
    # Zenyte paired the Draynor wine stall with generic 634; rev-239
    # ships a dedicated empty (rag_market_stall_empty) — used instead.
    StallNode("rag_market_stall", "rag_market_stall_empty",
              WINE),                                        # 14011/14012
    StallNode("silkthiefstall", "market", SILK),            # 11729/634
    StallNode("cakethiefstall", "market", BAKER),           # 11730
    StallNode("gemthiefstall", "market", GEM),              # 11731
    StallNode("furthiefstall", "market", FUR),              # 11732
    StallNode("spicethiefstall", "market", SPICE),          # 11733
    StallNode("silverthiefstall", "market", SILVER),        # 11734
    StallNode("tzhaar_shopcounter_ore",
              "tzhaar_shopcounter_empty", TZHAAR_ORE),      # 30279/30278
    StallNode("tzhaar_shopcounter_gem",
              "tzhaar_shopcounter_empty", TZHAAR_GEM),      # 30280
    StallNode("hos_fruit_stall_02", "hos_fruit_stall",
              FRUIT),                                       # 28823/27537
    # --- rev-239 coverage beyond the archive ---------------------
    StallNode("hos_stall_bread", "hos_stall_empty", BAKER), # 6945/6944
    StallNode("prif_marketstall_silk",
              "prif_marketstall_empty", SILK),              # 36569/36568
    StallNode("prif_marketstall_silver",
              "prif_marketstall_empty", SILVER),            # 36570
    StallNode("prif_marketstall_gem",
              "prif_marketstall_empty", GEM),               # 36571
    StallNode("prif_marketstall_spice",
              "prif_marketstall_empty", SPICE),             # 36572
    StallNode("fortis_market_stall_silk",
              "fortis_market_stall", SILK),                 # 51933/51932
    StallNode("fortis_market_stall_fur",
              "fortis_market_stall", FUR),                  # 51934
    StallNode("fortis_market_stall_gems",
              "fortis_market_stall", GEM),                  # 51935
    StallNode("fortis_market_stall_spice",
              "fortis_market_stall", SPICE),                # 51936
    StallNode("fortis_market_stall_bakers",
              "fortis_market_stall", BAKER),                # 51937
    StallNode("port_roberts_market_stall_veg",
              "port_roberts_market_stall", VEGETABLE),      # 58100/58099
    StallNode("port_roberts_market_stall_silk",
              "port_roberts_market_stall", SILK),           # 58101
    StallNode("port_roberts_market_stall_fur",
              "port_roberts_market_stall", FUR),            # 58102
    StallNode("port_roberts_market_stall_fish",
              "port_roberts_market_stall", FISH),           # 58103
    StallNode("port_roberts_market_stall_silver",
              "port_roberts_market_stall", SILVER),         # 58104
    StallNode("port_roberts_market_stall_spice",
              "port_roberts_market_stall", SPICE),          # 58105
    StallNode("port_roberts_market_stall_gems",
              "port_roberts_market_stall", GEM),            # 58106
    StallNode("port_roberts_market_stall_ore",
              "port_roberts_market_stall", TZHAAR_ORE),     # 58107 —
              # closest archetype for an "Ore stall"; retune if the
              # real table surfaces
]


# ══════════════════════════════════════════════════════════════════
# Pickpocketing — PocketData.java
# ══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class PocketNode:
    """One pickpocket archetype.

    Resolution (thieving.py): explicit `npc_ids` claim their type ids
    first; then every rev-239 npc def carrying a Pickpocket op whose
    display name exact-matches an entry in `names` joins that
    archetype. That is the Zenyte DATA_BY_ID / DATA_BY_NAME design
    made cache-driven — the 92 Guard and 19 Man variants all route
    with two table lines.

    success_level feeds the archive's linear success formula (may be
    negative — see the module header). stun_ticks / dmg are the fail
    penalty; pre_rolls are 1-in-denominator special drops checked
    before the main table ((denominator, obj, amount), archive
    randomBoolean semantics: random(n) == 0 -> 1/(n+1))."""
    key: str
    level: int
    success_level: int
    xp: float
    pouch: str = None
    randomize: bool = True
    stun_ticks: int = 5
    dmg: tuple = (1, 1)
    say: tuple = ("What do you think you're doing?",)
    loot: tuple = ()
    names: tuple = ()
    npc_ids: tuple = ()
    pre_rolls: tuple = ()


# H.A.M. members share one table (uniform pick). The archive's 1/50
# easy-clue scroll-box pre-roll is NOT ported — no clue system exists
# yet; restore it as a pre_roll when one lands. TODO(thieving-clues)
_HAM_LOOT = (
    _i("pickpocket_coin_pouch_ham"),
    _i(688),                        # Buttons
    _i(686),                        # Rusty sword
    _i(687),                        # Damaged armour
    _i(314, 1, 7),                  # Feather
    _i(882, 1, 15),                 # Bronze arrow
    _i(886, 1, 15),                 # Steel arrow
    _i(1351),                       # Bronze axe
    _i(1349),                       # Iron axe
    _i(1353),                       # Steel axe
    _i(1205),                       # Bronze dagger
    _i(1203),                       # Iron dagger
    _i(1207),                       # Steel dagger
    _i(1265),                       # Bronze pickaxe
    _i(1267),                       # Iron pickaxe
    _i(1269),                       # Steel pickaxe
    _i(1129),                       # Leather body
    _i(4298),                       # H.A.M. shirt
    _i(4300),                       # H.A.M. robe
    _i(4302),                       # H.A.M. hood
    _i(4304),                       # H.A.M. cloak
    _i(4306),                       # H.A.M. logo
    _i(4308),                       # H.A.M. gloves
    _i(4310),                       # H.A.M. boots
    _i(946),                        # Knife
    _i(1511),                       # Logs
    _i(1733),                       # Needle
    _i(321, 1, 3),                  # Anchovies
    _i(2138),                       # Cooked chicken
    _i(1734, 2, 10),                # Thread
    _i(590),                        # Tinderbox
    _i(1625),                       # Uncut opal
    _i(1627),                       # Uncut jade
    _i(453),                        # Coal
    _i(440),                        # Iron ore
    _i(1739),                       # Cowhide
    _i(199),                        # Grimy guam leaf
    _i(201),                        # Grimy marrentill
    _i(203),                        # Grimy tarromin
)

# Master Farmer weighted seed table — PocketData.java one-for-one
# (their tuned weights, not the wiki's; total 16,250).
_MASTER_FARMER_LOOT = (
    _i(5280, 1, 1, 1000),           # Cactus seed
    _i(5318, 1, 4, 650),            # Potato seed
    _i(5291, 1, 1, 600),            # Guam seed
    _i(5292, 1, 1, 550),            # Marrentill seed
    _i(5319, 1, 3, 550),            # Onion seed
    _i(5324, 1, 3, 500),            # Cabbage seed
    _i(5293, 1, 1, 450),            # Tarromin seed
    _i(5322, 1, 2, 450),            # Tomato seed
    _i(5100, 1, 1, 400),            # Limpwurt seed
    _i(5307, 1, 10, 400),           # Hammerstone seed
    _i(5308, 1, 10, 400),           # Asgarnian seed
    _i(5294, 1, 1, 400),            # Harralander seed
    _i(5320, 1, 2, 350),            # Sweetcorn seed
    _i(5305, 1, 12, 350),           # Barley seed
    _i(5306, 1, 10, 340),           # Jute seed
    _i(5096, 1, 1, 300),            # Marigold seed
    _i(5101, 1, 1, 300),            # Redberry seed
    _i(5296, 1, 1, 300),            # Toadflax seed
    _i(5312, 1, 1, 300),            # Acorn
    _i(5103, 1, 1, 300),            # Dwellberry seed
    _i(22879, 1, 1, 300),           # Snape grass seed
    _i(5323, 1, 1, 300),            # Strawberry seed
    _i(5099, 1, 1, 250),            # Woad seed
    _i(5282, 1, 1, 250),            # Mushroom spore
    _i(5281, 1, 1, 250),            # Belladonna seed
    _i(5313, 1, 1, 250),            # Willow seed
    _i(5098, 1, 1, 250),            # Nasturtium seed
    _i(5309, 1, 10, 250),           # Yanillian seed
    _i(5283, 1, 1, 250),            # Apple tree seed
    _i(5106, 1, 1, 250),            # Poison ivy seed
    _i(5310, 1, 10, 250),           # Krandorian seed
    _i(5321, 1, 1, 250),            # Watermelon seed
    _i(5297, 1, 1, 250),            # Irit seed
    _i(5097, 1, 1, 230),            # Rosemary seed
    _i(5302, 1, 1, 230),            # Lantadyme seed
    _i(5298, 1, 1, 230),            # Avantoe seed
    _i(5102, 1, 1, 225),            # Cadavaberry seed
    _i(22873, 1, 1, 225),           # Potato cactus seed
    _i(5303, 1, 1, 210),            # Dwarf weed seed
    _i(5299, 1, 1, 210),            # Kwuarm seed
    _i(5301, 1, 1, 200),            # Cadantine seed
    _i(5284, 1, 1, 200),            # Banana tree seed
    _i(5311, 1, 10, 200),           # Wildblood seed
    _i(5295, 1, 1, 200),            # Ranarr seed
    _i(5104, 1, 1, 190),            # Jangerberry seed
    _i(5105, 1, 1, 175),            # Whiteberry seed
    _i(5300, 1, 1, 175),            # Snapdragon seed
    _i(5285, 1, 1, 175),            # Orange tree seed
    _i(5290, 1, 1, 150),            # Calquat tree seed
    _i(5287, 1, 1, 150),            # Pineapple seed
    _i(5286, 1, 1, 150),            # Curry tree seed
    _i(5314, 1, 1, 125),            # Maple seed
    _i(5304, 1, 1, 110),            # Torstol seed
    _i(5288, 1, 1, 95),             # Papaya tree seed
    _i(5315, 1, 1, 70),             # Yew seed
    _i(5289, 1, 1, 55),             # Palm tree seed
    _i(5316, 1, 1, 30),             # Magic seed
)

# The Vyres (30 named vampyre citizens of Darkmeyer) and the
# Prifddinas elves (48 named Tolkien-flavoured citizens). All 78
# names verified present in rev-239 dump.npc with a Pickpocket op.
_VYRE_NAMES = (
    "Alek Constantine", "Caninelle Draynar", "Carnivus Belamorta",
    "Crimsonette van Marr", "Diphylla Bechstein", "Draconis Sanguine",
    "Episcula Helsing", "Grigor Rasputin", "Haemas Lamescus",
    "Lasenna Rasputin", "Misdrievus Shadum", "Mort Nightshade",
    "Mortina Daubenton", "Nakasa Jovkai", "Natalidae Shadum",
    "Noctillion Lugosi", "Pipistrelle Draynar", "Remus Kaninus",
    "Valentin Rasputin", "Valentina Diaemus", "Vallessia Dracyula",
    "Vallessia von Pitt", "Vampyressa van Von", "Vampyrus Diaemus",
    "Violetta Sanguine", "Vlad Bechstein", "Vlad Diaemus",
    "Von van Von", "Vonnetta Varnis", "Vormar Vakan",
)
_PRIF_ELF_NAMES = (
    "Anaire", "Aranwe", "Aredhel", "Caranthir", "Celebrian",
    "Celegorm", "Cirdan", "Curufin", "Earwen", "Edrahil", "Elenwe",
    "Elladan", "Enel", "Enelye", "Enerdhil", "Erestor", "Feanor",
    "Findis", "Finduilas", "Fingolfin", "Fingon", "Galathil",
    "Gelmir", "Glorfindel", "Guilin", "Hendor", "Idril", "Imin",
    "Iminye", "Indis", "Ingwe", "Ingwion", "Lenwe", "Lindir",
    "Maeglin", "Mahtan", "Miriel", "Mithrellas", "Nellas",
    "Nerdanel", "Nimloth", "Oropher", "Orophin", "Saeros",
    "Salgant", "Tatie", "Thingol", "Turgon", "Vaire",
)
_ELF_LOOT = (
    _i("pickpocket_coin_pouch_elf", 1, 1, 105),
    _i(560, 2, 2, 8),               # Death rune
    _i(1993, 1, 1, 6),              # Jug of wine
    _i(561, 3, 3, 5),               # Nature rune
    _i(569, 1, 2),                  # Fire orb (archive weight 0 —
                                    #   unreachable there, kept as-is)
    _i(1601, 1, 1, 1),              # Diamond
    _i(444, 1, 1, 1),               # Gold ore
)

_FAIL_SAY = ("What do you think you're doing?",)
_FARMER_SAY = ("Cor blimey mate, what are ye doing in me pockets?",)

PICKPOCKETS = [
    PocketNode("man", 1, -40, 8.0,
               pouch="pickpocket_coin_pouch_citizen",
               stun_ticks=5, dmg=(1, 1), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_citizen"),),
               names=("Man", "Woman")),
    PocketNode("farmer", 10, -30, 14.5,
               pouch="pickpocket_coin_pouch_farmer",
               stun_ticks=5, dmg=(1, 1), say=_FARMER_SAY,
               loot=(_i("pickpocket_coin_pouch_farmer"),
                     _i(5318)),                  # Potato seed
               names=("Farmer",)),
    PocketNode("ham_female", 15, -25, 18.5,
               pouch="pickpocket_coin_pouch_ham",
               stun_ticks=4, dmg=(1, 3), say=_FAIL_SAY,
               loot=_HAM_LOOT,
               npc_ids=(2541,)),    # favour_female_ham_civilian
    PocketNode("ham_male", 20, -20, 22.5,
               pouch="pickpocket_coin_pouch_ham",
               stun_ticks=4, dmg=(1, 3), say=_FAIL_SAY,
               loot=_HAM_LOOT,
               npc_ids=(2540,)),    # favour_male_ham_civilian
    # "Warrior woman" was renamed plain "Warrior" in the live game —
    # rev-239 has warrior_woman/warrior_man 3260 + 11925-11929 all
    # displaying "Warrior"; the name match covers every one.
    PocketNode("warrior", 25, -15, 26.0,
               pouch="pickpocket_coin_pouch_warrior",
               stun_ticks=5, dmg=(2, 2), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_warrior"),),
               names=("Al Kharid warrior", "Warrior")),
    PocketNode("rogue", 32, -8, 35.5,
               pouch="pickpocket_coin_pouch_rogue",
               stun_ticks=5, dmg=(2, 2), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_rogue"),
                     _i(1523),                   # Lockpick
                     _i(1219),                   # Iron dagger(p)
                     _i(1993),                   # Jug of wine
                     _i(556, 8, 8)),             # Air rune
               names=("Rogue",)),
    PocketNode("cave_goblin", 36, -4, 40.0,
               pouch="pickpocket_coin_pouch_cavegoblin",
               stun_ticks=5, dmg=(1, 1), say=_FAIL_SAY,
               loot=(_i(10964),                  # Swamp toad (Dorgesh)
                     _i(10963),                  # Green gloop soup
                     _i(10965),                  # Frogburger
                     _i(10962),                  # Frogspawn gumbo
                     _i(10961),                  # Coated frogs' legs
                     _i(10960),                  # Bat shish
                     _i("pickpocket_coin_pouch_cavegoblin"),
                     _i(4548),                   # Bone club
                     _i(10981),                  # Swamp weed
                     _i(440, 1, 4),              # Iron ore
                     _i(4537),                   # Unlit bug lantern
                     _i(1939),                   # Swamp tar
                     _i(590),                    # Tinderbox
                     _i(595)),                   # Torch
               names=("Cave goblin",)),
    PocketNode("master_farmer", 38, 38, 43.0,
               randomize=False,
               stun_ticks=5, dmg=(3, 3), say=_FARMER_SAY,
               loot=_MASTER_FARMER_LOOT,
               names=("Master Farmer", "Martin the Master Gardener")),
    PocketNode("guard", 40, 40, 46.8,
               pouch="pickpocket_coin_pouch_guard",
               stun_ticks=5, dmg=(2, 2), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_guard"),),
               names=("Guard",)),
    # Zenyte keys these on rev-181 ids 3937-3946; the ten Rellekka
    # citizens carry stable personal names, matched here instead.
    PocketNode("fremennik", 45, 40, 65.0,
               pouch="pickpocket_coin_pouch_fremennik",
               stun_ticks=5, dmg=(2, 2), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_fremennik"),),
               names=("Agnar", "Anja", "Borrokar", "Freidir",
                      "Hengel", "Inga", "Jennella", "Lanzig",
                      "Lensa", "Pontak")),
    # All four bandit-family archetypes display "Bandit" in rev-239;
    # the Pollnivneach pairs are pinned by id (verified: 736/737
    # feud_arabian_guard2_*, 734/735 feud_arabian_guard1_*) and the
    # desert Bandit Camp bandits (690/695) fall through to the name.
    PocketNode("bearded_pollnivnian_bandit", 45, 45, 65.0,
               pouch="pickpocket_coin_pouch_bandit2",
               stun_ticks=5, dmg=(5, 5), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_bandit2"),),
               npc_ids=(736, 737)),
    PocketNode("bandit", 53, 53, 79.5,
               pouch="pickpocket_coin_pouch_desertbandit",
               stun_ticks=5, dmg=(3, 3), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_desertbandit"),
                     _i(175),                    # Antipoison(3)
                     _i(1523)),                  # Lockpick
               names=("Bandit",)),
    PocketNode("knight_of_ardougne", 55, 48, 84.3,
               pouch="pickpocket_coin_pouch_knight",
               stun_ticks=5, dmg=(3, 3), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_knight"),),
               names=("Knight of Ardougne",)),
    PocketNode("pollnivnian_bandit", 55, 55, 84.3,
               pouch="pickpocket_coin_pouch_bandit",
               stun_ticks=5, dmg=(5, 5), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_bandit"),),
               npc_ids=(734, 735)),
    PocketNode("watchman", 65, 65, 137.5,
               pouch="pickpocket_coin_pouch_watchman",
               stun_ticks=5, dmg=(3, 3), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_watchman"),
                     _i(2309)),                  # Bread
               names=("Watchman",)),
    PocketNode("menaphite_thug", 65, 65, 137.5,
               pouch="pickpocket_coin_pouch_menaphite",
               stun_ticks=5, dmg=(5, 5), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_menaphite"),),
               names=("Menaphite Thug",)),
    PocketNode("paladin", 70, 70, 151.75,
               pouch="pickpocket_coin_pouch_paladin",
               stun_ticks=5, dmg=(3, 3), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_paladin"),
                     _i(562, 2, 2)),             # Chaos rune
               names=("Paladin",)),
    # "Gnome child" added beyond the archive — pickpocketable in the
    # live game with the same tier as adult gnomes.
    PocketNode("gnome", 75, 75, 198.5,
               pouch="pickpocket_coin_pouch_gnome",
               stun_ticks=5, dmg=(1, 1), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_gnome"),
                     _i(557),                    # Earth rune
                     _i(444),                    # Gold ore
                     _i(569),                    # Fire orb
                     _i(2150),                   # Swamp toad
                     _i(2162)),                  # King worm
               names=("Gnome", "Gnome woman", "Gnome child")),
    PocketNode("hero", 80, 80, 275.0,
               pouch="pickpocket_coin_pouch_hero",
               stun_ticks=6, dmg=(4, 4), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_hero"),
                     _i(565),                    # Blood rune
                     _i(1601),                   # Diamond
                     _i(1993),                   # Jug of wine
                     _i(560, 2, 2),              # Death rune
                     _i(569),                    # Fire orb
                     _i(444)),                   # Gold ore
               names=("Hero",)),
    PocketNode("vyre", 82, 82, 306.9,
               pouch="pickpocket_coin_pouch_vyre",
               stun_ticks=6, dmg=(4, 4), say=_FAIL_SAY,
               loot=(_i("pickpocket_coin_pouch_vyre"),
                     _i(995, 250, 315),          # Coins
                     _i(560, 2, 2),              # Death rune
                     _i(24774),                  # Blood pint
                     _i(1619),                   # Uncut ruby
                     _i(565, 4, 4),              # Blood rune
                     _i(1601),                   # Diamond
                     _i(24785)),                 # Cooked mystery meat
               names=_VYRE_NAMES,
               pre_rolls=((3001, 24777, 1),     # Blood shard
                          (1001, 1450, 1))),    # Blood talisman
    PocketNode("elf", 85, 85, 353.0,
               pouch="pickpocket_coin_pouch_elf",
               randomize=False,
               stun_ticks=6, dmg=(5, 5), say=_FAIL_SAY,
               loot=_ELF_LOOT,
               names=("Arvel", "Mawrth", "Goreu", "Kelyn")),
    PocketNode("elf_prifddinas", 85, 85, 353.0,
               pouch="pickpocket_coin_pouch_elf",
               randomize=False,
               stun_ticks=6, dmg=(5, 5), say=_FAIL_SAY,
               loot=_ELF_LOOT,
               names=_PRIF_ELF_NAMES,
               pre_rolls=((35, 23962, 1),       # Crystal shard
                          (1024, 23959, 1))),   # Enh. crystal
                                                #   teleport seed
    PocketNode("tzhaar_hur", 90, 90, 103.5,
               stun_ticks=5, dmg=(4, 4), say=_FAIL_SAY,
               loot=(_i(6529, 3, 14),            # Tokkul
                     _i(1623),                   # Uncut sapphire
                     _i(1621),                   # Uncut emerald
                     _i(1619),                   # Uncut ruby
                     _i(1617)),                  # Uncut diamond
               names=("TzHaar-Hur",)),
]
