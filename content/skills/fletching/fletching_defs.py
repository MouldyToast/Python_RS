"""
content/skills/fletching/fletching_defs.py — the Fletching tables.

PURE DATA. No logic, no engine imports. Same contract as
cooking_defs.py / mining_defs.py / woodcutting_defs.py: reviewable
against the source table without reading any code.

Ported from OpenRune-Server (rsmod has no fletching):
    content/skills/fletching/FletchingDefinitions.java
    content/skills/fletching/actions/*.java
    _shared/dialogues/LogsFletchingD.java
    _shared/dialogues/AmmunitionFletchingD.java
    _shared/dialogues/BoltTipFletchingD.java
    _shared/dialogues/BowStringingD.java
    _shared/plugins/itemonitem/LogFletchingItemAction.java
    _shared/plugins/itemonitem/BowFletchingItemAction.java
    _shared/plugins/itemonitem/AmmunitionFletchingItemAction.java
    _shared/plugins/itemonitem/BoltTipFletchingItemAction.java

Every obj/seq ID below machine-checked against rev-239 osrs-dumps
(symbols/obj.sym, symbols/seq.sym) — zero missing.

Sym spelling notes the check surfaced (OpenRune names do not always
match the cache):
    * celastrus bark           -> celastrus_wood       (22935)
    * pearl (for bolt tips)    -> smalloysterpearls     (411)
    * flighted ogre arrow      -> ogre_headless_arrow   (2865)
    * crossbow stock (normal)  -> xbows_crossbow_stock_wood (9440)
    * broad arrows             -> slayer_broad_arrows   (4160)
    * broad bolts              -> slayer_broad_bolt     (11875)
    * broad bolt (unfinished)  -> slayer_broad_bolt_unfinished (11876)
    * amethyst dart            -> amethyst_dart         (25849)
    * amethyst dart tip        -> amethyst_dart_tip     (25853)

enum_1809 (skillmulti verb table, confirmed against rev-239
config/dump.enum):
    22 = "Make"   (default — logs, ammo)
    10 = "String" (bow/xbow stringing)
    12 = "Cut"    (bolt tip cutting)
"""

from dataclasses import dataclass
from enum import Enum

from api.config import refs


# ────────────────────────────────────────────────────────────────────
# 0. Constants
# ────────────────────────────────────────────────────────────────────

KNIFE        = 946    # knife
CHISEL       = 1755   # chisel
FEATHER      = 314    # feather
ARROW_SHAFT  = 52     # arrow_shaft
HEADLESS     = 53     # headless_arrow
BOW_STRING   = 1777   # bow_string
XBOW_STRING  = 9438   # xbows_crossbow_string
JAVELIN_SHAFT = 19584 # javelin_shaft
HAMMER       = 2347   # hammer (for dragon crossbow (u) assembly)

ANIM_FLETCH  = 1248   # human_fletching

# Skillmulti verb modes (enum_1809).
MODE_MAKE    = 22     # "Make"   — log cutting, ammunition
MODE_STRING  = 10     # "String" — bow / crossbow stringing
MODE_CUT     = 12     # "Cut"   — bolt tip cutting


# ────────────────────────────────────────────────────────────────────
# 1. Log cutting — knife + log → products
# ────────────────────────────────────────────────────────────────────
# Each log tier maps to a list of products the skillmulti menu shows.
# Slot order: arrow shafts, shortbow(u), longbow(u), xbow stock,
# shield. Not every tier has all five.

@dataclass(frozen=True)
class LogProduct:
    """One row in a log tier's product list."""
    product: int       # obj id of the output
    product_qty: int   # how many are made (arrow shafts: 15–105)
    material: int      # log obj id consumed
    material_qty: int  # how many logs consumed (shields: 2, rest: 1)
    level: int
    xp: float

# (log_id, name, [LogProduct, ...])
LOG_TIERS = (
    # ── Normal logs (1511) ──────────────────────────────────────
    (1511, "Logs", (
        LogProduct(52,   15, 1511, 1,  1,  5.0),    # arrow shafts ×15
        LogProduct(50,    1, 1511, 1,  5, 10.0),     # shortbow (u)
        LogProduct(48,    1, 1511, 1, 10, 10.0),     # longbow (u)
        LogProduct(9440,  1, 1511, 1,  9,  6.0),     # xbow stock (wood)
    )),
    # ── Oak logs (1521) ─────────────────────────────────────────
    (1521, "Oak logs", (
        LogProduct(52,   30, 1521, 1, 15, 10.0),     # arrow shafts ×30
        LogProduct(54,    1, 1521, 1, 20, 16.5),      # oak shortbow (u)
        LogProduct(56,    1, 1521, 1, 25, 25.0),      # oak longbow (u)
        LogProduct(9442,  1, 1521, 1, 24, 16.0),      # xbow stock (oak)
        LogProduct(22251, 1, 1521, 2, 27, 50.0),      # oak shield
    )),
    # ── Willow logs (1519) ──────────────────────────────────────
    (1519, "Willow logs", (
        LogProduct(52,   45, 1519, 1, 30, 15.0),
        LogProduct(60,    1, 1519, 1, 35, 33.3),      # willow shortbow (u)
        LogProduct(58,    1, 1519, 1, 40, 41.5),      # willow longbow (u)
        LogProduct(9444,  1, 1519, 1, 39, 22.0),      # xbow stock (willow)
        LogProduct(22254, 1, 1519, 2, 42, 83.0),      # willow shield
    )),
    # ── Maple logs (1517) ───────────────────────────────────────
    (1517, "Maple logs", (
        LogProduct(52,   60, 1517, 1, 45, 20.0),
        LogProduct(64,    1, 1517, 1, 50, 50.0),      # maple shortbow (u)
        LogProduct(62,    1, 1517, 1, 55, 58.3),      # maple longbow (u)
        LogProduct(9448,  1, 1517, 1, 54, 32.0),      # xbow stock (maple)
        LogProduct(22257, 1, 1517, 2, 57, 116.5),     # maple shield
    )),
    # ── Teak logs (6333) — xbow stock only ──────────────────────
    (6333, "Teak logs", (
        LogProduct(9446,  1, 6333, 1, 46, 27.0),      # xbow stock (teak)
    )),
    # ── Mahogany logs (6332) — xbow stock only ──────────────────
    (6332, "Mahogany logs", (
        LogProduct(9450,  1, 6332, 1, 61, 41.0),      # xbow stock (mahogany)
    )),
    # ── Yew logs (1515) ─────────────────────────────────────────
    (1515, "Yew logs", (
        LogProduct(52,   75, 1515, 1, 60, 25.0),
        LogProduct(68,    1, 1515, 1, 65, 67.5),      # yew shortbow (u)
        LogProduct(66,    1, 1515, 1, 70, 75.0),      # yew longbow (u)
        LogProduct(9452,  1, 1515, 1, 69, 50.0),      # xbow stock (yew)
        LogProduct(22260, 1, 1515, 2, 72, 150.0),     # yew shield
    )),
    # ── Magic logs (1513) ───────────────────────────────────────
    (1513, "Magic logs", (
        LogProduct(52,   90, 1513, 1, 75, 30.0),
        LogProduct(72,    1, 1513, 1, 80, 83.3),      # magic shortbow (u)
        LogProduct(70,    1, 1513, 1, 85, 91.5),      # magic longbow (u)
        LogProduct(21952, 1, 1513, 1, 78, 70.0),      # xbow stock (magic)
        LogProduct(22263, 1, 1513, 2, 87, 183.0),     # magic shield
    )),
    # ── Redwood logs (19669) ────────────────────────────────────
    (19669, "Redwood logs", (
        LogProduct(52,  105, 19669, 1, 90, 35.0),     # arrow shafts ×105
        LogProduct(22266, 1, 19669, 2, 92, 216.0),    # redwood shield
    )),
)

# Fast lookup: log_id → (name, products tuple).
LOG_BY_ID = {log_id: (name, prods) for log_id, name, prods in LOG_TIERS}


# ────────────────────────────────────────────────────────────────────
# 2. Bow / crossbow stringing
# ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class BowString:
    """One bow/crossbow stringing recipe."""
    product: int       # strung bow / crossbow obj id
    unstrung: int      # unstrung bow / crossbow (u)
    string: int        # bow_string (1777) or xbow_string (9438)
    level: int
    xp: float
    anim: int          # per-type stringing animation seq id

BOW_STRINGING = (
    # ── Bows (bow_string 1777) ──────────────────────────────────
    # Sym: stringing_shortbow 6678 .. stringing_magic_longbow 6689
    BowString(841,  50,   1777,  5,  5.0, 6678),   # shortbow
    BowString(839,  48,   1777, 10, 10.0, 6684),   # longbow
    BowString(843,  54,   1777, 20, 16.5, 6679),   # oak shortbow
    BowString(845,  56,   1777, 25, 25.0, 6685),   # oak longbow
    BowString(849,  60,   1777, 35, 33.3, 6680),   # willow shortbow
    BowString(847,  58,   1777, 40, 41.5, 6686),   # willow longbow
    BowString(853,  64,   1777, 50, 50.0, 6681),   # maple shortbow
    BowString(851,  62,   1777, 55, 58.3, 6687),   # maple longbow
    BowString(857,  68,   1777, 65, 67.5, 6682),   # yew shortbow
    BowString(855,  66,   1777, 70, 75.0, 6688),   # yew longbow
    BowString(861,  72,   1777, 80, 83.3, 6683),   # magic shortbow
    BowString(859,  70,   1777, 85, 91.5, 6689),   # magic longbow
    # ── Crossbows (xbow_string 9438) ────────────────────────────
    # Sym: xbows_stringing_crossbow_bronze 6671 .. _dragon 7961
    BowString(9174, 9454, 9438,  9,  6.0, 6671),   # bronze crossbow
    BowString(9176, 9456, 9438, 24, 16.0, 6672),   # blurite crossbow
    BowString(9177, 9457, 9438, 39, 22.0, 6673),   # iron crossbow
    BowString(9179, 9459, 9438, 46, 27.0, 6674),   # steel crossbow
    BowString(9181, 9461, 9438, 54, 32.0, 6675),   # mithril crossbow
    BowString(9183, 9463, 9438, 61, 41.0, 6676),   # adamant crossbow
    BowString(9185, 9465, 9438, 69, 50.0, 6677),   # rune crossbow
    BowString(21902, 21921, 9438, 78, 70.0, 7961),  # dragon crossbow
)

# Fast lookup: unstrung_id → BowString.
BOWSTRING_BY_UNSTRUNG = {b.unstrung: b for b in BOW_STRINGING}


# ────────────────────────────────────────────────────────────────────
# 3. Crossbow assembly — stock + limbs → unstrung crossbow
# ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class XbowAssembly:
    """One crossbow stock + metal limbs → unstrung crossbow."""
    product: int       # unstrung crossbow (u) obj id
    stock: int         # xbow stock obj id
    limbs: int         # metal limbs obj id
    level: int
    xp: float
    needs_hammer: bool  # True only for dragon

XBOW_ASSEMBLY = (
    #                            product  stock  limbs  lvl   xp     hammer
    XbowAssembly(9454,  9440, 9420,  9, 12.0,  False),  # bronze
    XbowAssembly(9456,  9442, 9422, 24, 32.0,  False),  # blurite
    XbowAssembly(9457,  9444, 9423, 39, 44.0,  False),  # iron
    XbowAssembly(9459,  9446, 9425, 46, 54.0,  False),  # steel
    XbowAssembly(9461,  9448, 9427, 54, 64.0,  False),  # mithril
    XbowAssembly(9463,  9450, 9429, 61, 82.0,  False),  # adamant
    XbowAssembly(9465,  9452, 9431, 69, 100.0, False),  # rune
    XbowAssembly(21921, 21952, 21918, 78, 135.0, True),  # dragon
)

# Fast lookup: frozenset({stock, limbs}) → XbowAssembly.
XBOW_BY_PAIR = {frozenset((x.stock, x.limbs)): x for x in XBOW_ASSEMBLY}


# ────────────────────────────────────────────────────────────────────
# 4. Ammunition
# ────────────────────────────────────────────────────────────────────

class AmmoType(Enum):
    """Batch behaviour.
    sets  — how many items are made/consumed per production unit.
    instant — True means the entire batch fires on one tick with no
              animation delay; False means one batch per tick with
              the fletching animation.
    """
    ARROW       = (15, False)
    BOLT        = (10, True)
    DART        = (10, True)
    JAVELIN     = (15, False)
    TIPPED_BOLT = (10, True)

    def __init__(self, sets, instant):
        self.sets = sets
        self.instant = instant


@dataclass(frozen=True)
class Ammo:
    """One ammunition recipe.
    materials is ((obj_id, qty_per_set), ...) — e.g. headless arrows
    need one arrowhead and one headless arrow per unit.
    """
    type: AmmoType
    product: int
    product_qty: int          # per-set output (usually 1)
    materials: tuple          # ((obj_id, qty_per_set), ...)
    level: int
    xp: float                 # per single item produced

# ── 4a. Standard arrows (type ARROW, sets=15, timed) ────────────

ARROWS = (
    Ammo(AmmoType.ARROW,   53, 1, ((52, 1), (314, 1)),        1,  1.0),    # headless
    Ammo(AmmoType.ARROW,  882, 1, ((39, 1), (53, 1)),         1,  1.333),  # bronze
    Ammo(AmmoType.ARROW,  884, 1, ((40, 1), (53, 1)),        15,  2.5),    # iron
    Ammo(AmmoType.ARROW,  886, 1, ((41, 1), (53, 1)),        30,  5.0),    # steel
    Ammo(AmmoType.ARROW,  888, 1, ((42, 1), (53, 1)),        45,  7.5),    # mithril
    Ammo(AmmoType.ARROW,  890, 1, ((43, 1), (53, 1)),        60, 10.0),    # adamant
    Ammo(AmmoType.ARROW, 4160, 1, ((11874, 1), (53, 1)),     52, 10.0),    # broad
    Ammo(AmmoType.ARROW,  892, 1, ((44, 1), (53, 1)),        75, 12.5),    # rune
    Ammo(AmmoType.ARROW, 21326, 1, ((21350, 1), (53, 1)),    82, 13.5),    # amethyst
    Ammo(AmmoType.ARROW, 11212, 1, ((11237, 1), (53, 1)),    90, 15.0),    # dragon
)

# ── 4b. Bolts — feathered (type BOLT, sets=10, instant) ─────────

BOLTS = (
    Ammo(AmmoType.BOLT,   877, 1, ((9375, 1), (314, 1)),      9,  0.5),   # bronze
    Ammo(AmmoType.BOLT,  9139, 1, ((9376, 1), (314, 1)),     24,  1.0),   # blurite
    Ammo(AmmoType.BOLT,  9140, 1, ((9377, 1), (314, 1)),     39,  1.5),   # iron
    Ammo(AmmoType.BOLT,  9145, 1, ((9382, 1), (314, 1)),     43,  2.5),   # silver
    Ammo(AmmoType.BOLT,  9141, 1, ((9378, 1), (314, 1)),     46,  3.5),   # steel
    Ammo(AmmoType.BOLT,   881, 1, ((47, 1), (314, 1)),       51,  9.5),   # barbed
    Ammo(AmmoType.BOLT,  9142, 1, ((9379, 1), (314, 1)),     54,  5.0),   # mithril
    Ammo(AmmoType.BOLT, 11875, 1, ((11876, 1), (314, 1)),    55,  3.0),   # broad
    Ammo(AmmoType.BOLT,  9143, 1, ((9380, 1), (314, 1)),     61,  7.0),   # adamantite
    Ammo(AmmoType.BOLT,  9144, 1, ((9381, 1), (314, 1)),     69, 10.0),   # runite
    Ammo(AmmoType.BOLT, 21905, 1, ((21930, 1), (314, 1)),    84, 12.0),   # dragon
)

# ── 4c. Tipped bolts (type TIPPED_BOLT, sets=10, instant) ───────
# tip + base bolt → tipped bolt

TIPPED_BOLTS = (
    Ammo(AmmoType.TIPPED_BOLT,  879, 1, ((45, 1), (877, 1)),     11, 1.6),   # opal
    Ammo(AmmoType.TIPPED_BOLT, 9335, 1, ((9187, 1), (9139, 1)),  26, 2.4),   # jade
    Ammo(AmmoType.TIPPED_BOLT,  880, 1, ((46, 1), (9140, 1)),    41, 3.2),   # pearl
    Ammo(AmmoType.TIPPED_BOLT, 9336, 1, ((9188, 1), (9141, 1)),  48, 3.9),   # red topaz
    Ammo(AmmoType.TIPPED_BOLT, 9337, 1, ((9189, 1), (9142, 1)),  56, 4.7),   # sapphire
    Ammo(AmmoType.TIPPED_BOLT, 9338, 1, ((9190, 1), (9142, 1)),  58, 5.5),   # emerald
    Ammo(AmmoType.TIPPED_BOLT, 9339, 1, ((9191, 1), (9143, 1)),  63, 6.3),   # ruby
    Ammo(AmmoType.TIPPED_BOLT, 9340, 1, ((9192, 1), (9143, 1)),  65, 7.0),   # diamond
    Ammo(AmmoType.TIPPED_BOLT, 9341, 1, ((9193, 1), (9144, 1)),  71, 8.2),   # dragonstone
    Ammo(AmmoType.TIPPED_BOLT, 9342, 1, ((9194, 1), (9144, 1)),  73, 9.4),   # onyx
    Ammo(AmmoType.TIPPED_BOLT, 21316, 1, ((21338, 1), (11875, 1)), 76, 10.6), # amethyst broad
)

# ── 4d. Dragon tipped bolts (same as 4c but base = dragon bolt) ─

DRAGON_TIPPED_BOLTS = (
    Ammo(AmmoType.TIPPED_BOLT, 21955, 1, ((45, 1), (21905, 1)),   11, 1.6),  # opal dragon
    Ammo(AmmoType.TIPPED_BOLT, 21957, 1, ((9187, 1), (21905, 1)), 26, 1.6),  # jade dragon
    Ammo(AmmoType.TIPPED_BOLT, 21959, 1, ((46, 1), (21905, 1)),   41, 3.2),  # pearl dragon
    Ammo(AmmoType.TIPPED_BOLT, 21961, 1, ((9188, 1), (21905, 1)), 48, 3.9),  # topaz dragon
    Ammo(AmmoType.TIPPED_BOLT, 21963, 1, ((9189, 1), (21905, 1)), 56, 4.7),  # sapphire dragon
    Ammo(AmmoType.TIPPED_BOLT, 21965, 1, ((9190, 1), (21905, 1)), 58, 5.5),  # emerald dragon
    Ammo(AmmoType.TIPPED_BOLT, 21967, 1, ((9191, 1), (21905, 1)), 63, 6.3),  # ruby dragon
    Ammo(AmmoType.TIPPED_BOLT, 21969, 1, ((9192, 1), (21905, 1)), 65, 7.0),  # diamond dragon
    Ammo(AmmoType.TIPPED_BOLT, 21971, 1, ((9193, 1), (21905, 1)), 71, 9.4),  # dragonstone dragon
    Ammo(AmmoType.TIPPED_BOLT, 21973, 1, ((9194, 1), (21905, 1)), 73, 10.6), # onyx dragon
)

# ── 4e. Darts (type DART, sets=10, instant) ─────────────────────

DARTS = (
    Ammo(AmmoType.DART,   806, 1, ((819, 1), (314, 1)),  10,  1.8),   # bronze
    Ammo(AmmoType.DART,   807, 1, ((820, 1), (314, 1)),  22,  3.8),   # iron
    Ammo(AmmoType.DART,   808, 1, ((821, 1), (314, 1)),  37,  7.5),   # steel
    Ammo(AmmoType.DART,   809, 1, ((822, 1), (314, 1)),  52, 11.2),   # mithril
    Ammo(AmmoType.DART,   810, 1, ((823, 1), (314, 1)),  67, 15.0),   # adamant
    Ammo(AmmoType.DART,   811, 1, ((824, 1), (314, 1)),  81, 18.8),   # rune
    Ammo(AmmoType.DART, 25849, 1, ((25853, 1), (314, 1)), 90, 21.0),  # amethyst
    Ammo(AmmoType.DART, 11230, 1, ((11232, 1), (314, 1)), 95, 25.0),  # dragon
)

# ── 4f. Javelins (type JAVELIN, sets=15, timed) ────────────────

JAVELINS = (
    Ammo(AmmoType.JAVELIN,   825, 1, ((19570, 1), (19584, 1)),  3,  1.0),   # bronze
    Ammo(AmmoType.JAVELIN,   826, 1, ((19572, 1), (19584, 1)), 17,  2.0),   # iron
    Ammo(AmmoType.JAVELIN,   827, 1, ((19574, 1), (19584, 1)), 32,  5.0),   # steel
    Ammo(AmmoType.JAVELIN,   828, 1, ((19576, 1), (19584, 1)), 47,  8.0),   # mithril
    Ammo(AmmoType.JAVELIN,   829, 1, ((19578, 1), (19584, 1)), 62, 10.0),   # adamant
    Ammo(AmmoType.JAVELIN,   830, 1, ((19580, 1), (19584, 1)), 77, 12.4),   # rune
    Ammo(AmmoType.JAVELIN, 21318, 1, ((21352, 1), (19584, 1)), 84, 13.5),   # amethyst
    Ammo(AmmoType.JAVELIN, 19484, 1, ((19582, 1), (19584, 1)), 92, 15.0),   # dragon
)

# All ammunition, single flat tuple for iteration during registration.
ALL_AMMO = ARROWS + BOLTS + TIPPED_BOLTS + DRAGON_TIPPED_BOLTS + DARTS + JAVELINS

# Fast lookup: frozenset of material obj ids → [Ammo, ...].
# Multiple recipes can share a material pair (e.g. opal tips attach
# to both bronze bolts and dragon bolts), so the value is a list.
AMMO_BY_PAIR = {}
for _a in ALL_AMMO:
    _key = frozenset(m[0] for m in _a.materials)
    AMMO_BY_PAIR.setdefault(_key, []).append(_a)

# Broad ammo obj ids — these require the "Broader fletching" slayer
# unlock. The check is in the plugin (fletching.py), not here.
BROAD_AMMO_IDS = frozenset((4160, 11875, 21316))


# ────────────────────────────────────────────────────────────────────
# 5. Bolt tip cutting — chisel + gem → bolt tips
# ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class BoltTipCut:
    """One bolt tip cutting recipe."""
    product: int       # bolt tip obj id
    product_qty: int   # how many tips per gem
    gem: int           # source gem obj id
    level: int
    xp: float
    anim: int          # gem-cutting animation

BOLT_TIP_CUTTING = (
    BoltTipCut(   45, 12, 1609, 11,  1.6,  890),  # opal
    BoltTipCut( 9187, 12, 1611, 26,  2.4,  891),  # jade
    BoltTipCut(   46,  6,  411, 41,  4.0,  890),  # pearl (smalloysterpearls)
    BoltTipCut( 9188, 12, 1613, 48,  4.0,  892),  # red topaz
    BoltTipCut( 9189, 12, 1607, 56,  4.0,  888),  # sapphire
    BoltTipCut( 9190, 12, 1605, 58,  5.5,  889),  # emerald
    BoltTipCut( 9191, 12, 1603, 63,  6.0,  887),  # ruby
    BoltTipCut( 9192, 12, 1601, 65,  7.5,  886),  # diamond
    BoltTipCut( 9193, 12, 1615, 71,  8.2,  885),  # dragonstone
    BoltTipCut( 9194, 24, 6573, 73, 33.6, 2717),  # onyx
)

# Fast lookup: gem_id → BoltTipCut.
BOLT_TIP_BY_GEM = {b.gem: b for b in BOLT_TIP_CUTTING}


# ────────────────────────────────────────────────────────────────────
# 6. Celastrus bark → battlestaff
# ────────────────────────────────────────────────────────────────────

CELASTRUS_BARK  = 22935   # celastrus_wood
BATTLESTAFF     = 1391    # battlestaff
CELASTRUS_LEVEL = 40
CELASTRUS_XP    = 80.0


# ────────────────────────────────────────────────────────────────────
# 7. Ogre / brutal ammunition + composite ogre bow
# ────────────────────────────────────────────────────────────────────
# Ported from OpenRune: OgreAmmunitionFletching, CompOgreBow*.java
# Ogre shafts and wolfbone tips yield a random 2–6 per craft; the
# plugin handles the random roll, not the data table.
#
# Quest gate: Zogre Flesh Eaters grants access to the MATERIALS
# (achey logs, wolf bones, ogre bellows, etc.), not to the crafting
# action itself.  OpenRune does not check quest state in the
# fletching handler.  Neither do we.

ACHEY_LOGS      = 2862    # achey_tree_logs
WOLF_BONES      = 2859    # wolf_bones
OGRE_SHAFT      = 2864    # ogre_arrow_shaft
FLIGHTED_OGRE   = 2865    # ogre_headless_arrow  (cache: "Flighted ogre arrow")
WOLFBONE_TIPS   = 2861    # wolfbone_arrowheads
OGRE_ARROW      = 2866    # ogre_arrow
UNSTRUNG_COMP   = 4825    # unstrung_zogre_bow
COMP_OGRE_BOW   = 4827    # zogre_bow

OGRE_SHAFT_LEVEL = 5
OGRE_SHAFT_XP    = 6.4
WOLFBONE_LEVEL   = 5
WOLFBONE_XP      = 10.0
COMP_OGRE_LEVEL  = 30
COMP_OGRE_XP     = 45.0
COMP_OGRE_STRING_ANIM = 6685   # stringing_oak_longbow (OpenRune reuses this)

# Ogre arrow + brutal arrow recipes (all ARROW type, timed).
# Flighted ogre arrows use 4 feathers per shaft (not 1).
OGRE_AMMO = (
    # flighted ogre arrow: ogre shaft + 4× feather
    Ammo(AmmoType.ARROW, 2865, 1, ((2864, 1), (314, 4)),   5, 0.9),
    # ogre arrow: flighted + wolfbone tips
    Ammo(AmmoType.ARROW, 2866, 1, ((2865, 1), (2861, 1)),  5, 1.0),
    # brutal arrows: flighted + nails
    Ammo(AmmoType.ARROW, 4773, 1, ((2865, 1), (4819, 1)),  7, 1.4),    # bronze
    Ammo(AmmoType.ARROW, 4778, 1, ((2865, 1), (4820, 1)), 18, 2.6),    # iron
    Ammo(AmmoType.ARROW, 4783, 1, ((2865, 1), (1539, 1)), 33, 5.1),    # steel (1539 = nails)
    Ammo(AmmoType.ARROW, 4788, 1, ((2865, 1), (4821, 1)), 38, 6.5),    # black
    Ammo(AmmoType.ARROW, 4793, 1, ((2865, 1), (4822, 1)), 49, 7.5),    # mithril
    Ammo(AmmoType.ARROW, 4798, 1, ((2865, 1), (4823, 1)), 62, 10.2),   # adamant
    Ammo(AmmoType.ARROW, 4803, 1, ((2865, 1), (4824, 1)), 77, 12.5),   # rune
)

# Extend the master ammo tables.
ALL_AMMO = ALL_AMMO + OGRE_AMMO

# Rebuild AMMO_BY_PAIR to include ogre entries.
for _a in OGRE_AMMO:
    _key = frozenset(m[0] for m in _a.materials)
    AMMO_BY_PAIR.setdefault(_key, []).append(_a)

# Random-yield ogre item IDs (2–6 per craft instead of fixed qty).
RANDOM_YIELD_PRODUCTS = frozenset((OGRE_SHAFT, WOLFBONE_TIPS))


# ────────────────────────────────────────────────────────────────────
# 8. Broad ammo — slayer reward gate
# ────────────────────────────────────────────────────────────────────
# varbit 3208 (slayer_ammo_unlocked): bit 7 of varp 1076
# (slayer_rewards_unlocks).  0 = locked, 1 = unlocked.

VARBIT_BROADER_FLETCHING = refs.varbits.slayer_ammo_unlocked
