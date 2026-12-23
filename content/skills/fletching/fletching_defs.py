"""
content/skills/fletching/fletching_defs.py — the Fletching tables.

Each table builds the same recipe. Registration and payment use its inputs.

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

enum_1809 (skillmulti verb table):
    22 = "Make"   (default — logs, ammo)
    10 = "String" (bow/xbow stringing)
    12 = "Cut"    (bolt tip cutting)
"""

import random
from dataclasses import dataclass
from enum import Enum, auto

from api.config import refs
from api.skills.recipe_definitions import item_name, positive_quantity, units_available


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


class AmmoType(Enum):
    # Equal batch sizes must not turn distinct recipe types into Enum aliases.
    ARROW = auto()
    OGRE_ARROW = auto()
    BOLT = auto()
    DART = auto()
    JAVELIN = auto()
    TIPPED_BOLT = auto()

    @property
    def instant(self):
        return self in (AmmoType.BOLT, AmmoType.DART, AmmoType.TIPPED_BOLT)

    @property
    def set_size(self):
        if self is AmmoType.OGRE_ARROW:
            return 6
        return 10 if self.instant else 15


@dataclass(frozen=True)
class FletchingRecipe:
    product: int
    materials: tuple[tuple[int, int], ...]
    level: int
    xp: float  # Per ammunition item or per base yield for other recipes.
    product_qty: int = 1
    tool: int | None = None  # Held, never consumed.
    anim: int | None = None
    ammo_type: AmmoType | None = None
    output_max: int | None = None

    def batch(self, units):
        """Ammo consumes inputs per unit. A variable yield still costs one recipe."""
        if self.ammo_type is not None:
            costs = tuple((item, count * units) for item, count in self.materials)
            return costs, self.product_qty * units
        if self.output_max is not None:
            return self.materials, random.randint(self.product_qty, self.output_max)
        return self.materials, self.product_qty

    def xp_for(self, made):
        if self.ammo_type is not None:
            return self.xp * made
        if self.output_max is not None:
            return self.xp * made / self.product_qty
        return self.xp

    def makes_available(self, inv):
        units = units_available(inv, self.materials)
        if self.ammo_type is None:
            return units
        size = self.ammo_type.set_size
        return (units + size - 1) // size


def pairs_for(server, recipes):
    """Resolve a table before binding. Group alternatives in menu order."""
    groups = {}
    for recipe in recipes:
        source = f"Fletching {recipe.product}"
        item_name(server, recipe.product)
        positive_quantity(recipe.product_qty, source)
        if recipe.output_max is not None:
            if positive_quantity(recipe.output_max, source) < recipe.product_qty:
                raise ValueError(f"{source} maximum yield is below its base yield")
        if recipe.tool is not None:
            item_name(server, recipe.tool)
        for item, count in recipe.materials:
            item_name(server, item)
            positive_quantity(count, f"{source} cost for {item}")

        pair = tuple(item for item, _ in recipe.materials)
        # Two materials form their own pair even when a tool is also required.
        if len(pair) == 1 and recipe.tool is not None:
            pair = (recipe.tool, pair[0])
        if len(pair) != 2 or pair[0] == pair[1]:
            raise ValueError(f"{source} needs two distinct trigger items")
        # HeldOpScript tries both orders. Keep the first row's slot order.
        key = frozenset(pair)
        _, choices = groups.setdefault(key, (pair, []))
        choices.append(recipe)
    return groups.values()


# ────────────────────────────────────────────────────────────────────
# 1. Log cutting — knife + log → products
# ────────────────────────────────────────────────────────────────────
# Rows for the same log appear in menu order.
def _log(product, log, level, xp, *, logs=1, yield_count=1):
    return FletchingRecipe(product, ((log, logs),), level, xp, yield_count, KNIFE, ANIM_FLETCH)


LOG_CUTTING = (
    # ── Normal logs (1511) ──────────────────────────────────────
    _log(52, 1511, 1, 5.0, yield_count=15),    # arrow shafts ×15
    _log(50, 1511, 5, 10.0),     # shortbow (u)
    _log(48, 1511, 10, 10.0),     # longbow (u)
    _log(9440, 1511, 9, 6.0),     # xbow stock (wood)
    # ── Oak logs (1521) ─────────────────────────────────────────
    _log(52, 1521, 15, 10.0, yield_count=30),     # arrow shafts ×30
    _log(54, 1521, 20, 16.5),      # oak shortbow (u)
    _log(56, 1521, 25, 25.0),      # oak longbow (u)
    _log(9442, 1521, 24, 16.0),      # xbow stock (oak)
    _log(22251, 1521, 27, 50.0, logs=2),      # oak shield
    # ── Willow logs (1519) ──────────────────────────────────────
    _log(52, 1519, 30, 15.0, yield_count=45),
    _log(60, 1519, 35, 33.3),      # willow shortbow (u)
    _log(58, 1519, 40, 41.5),      # willow longbow (u)
    _log(9444, 1519, 39, 22.0),      # xbow stock (willow)
    _log(22254, 1519, 42, 83.0, logs=2),      # willow shield
    # ── Maple logs (1517) ───────────────────────────────────────
    _log(52, 1517, 45, 20.0, yield_count=60),
    _log(64, 1517, 50, 50.0),      # maple shortbow (u)
    _log(62, 1517, 55, 58.3),      # maple longbow (u)
    _log(9448, 1517, 54, 32.0),      # xbow stock (maple)
    _log(22257, 1517, 57, 116.5, logs=2),     # maple shield
    # ── Teak logs (6333) — xbow stock only ──────────────────────
    _log(9446, 6333, 46, 27.0),      # xbow stock (teak)
    # ── Mahogany logs (6332) — xbow stock only ──────────────────
    _log(9450, 6332, 61, 41.0),      # xbow stock (mahogany)
    # ── Yew logs (1515) ─────────────────────────────────────────
    _log(52, 1515, 60, 25.0, yield_count=75),
    _log(68, 1515, 65, 67.5),      # yew shortbow (u)
    _log(66, 1515, 70, 75.0),      # yew longbow (u)
    _log(9452, 1515, 69, 50.0),      # xbow stock (yew)
    _log(22260, 1515, 72, 150.0, logs=2),     # yew shield
    # ── Magic logs (1513) ───────────────────────────────────────
    _log(52, 1513, 75, 30.0, yield_count=90),
    _log(72, 1513, 80, 83.3),      # magic shortbow (u)
    _log(70, 1513, 85, 91.5),      # magic longbow (u)
    _log(21952, 1513, 78, 70.0),      # xbow stock (magic)
    _log(22263, 1513, 87, 183.0, logs=2),     # magic shield
    # ── Redwood logs (19669) ────────────────────────────────────
    _log(52, 19669, 90, 35.0, yield_count=105),     # arrow shafts ×105
    _log(22266, 19669, 92, 216.0, logs=2),    # redwood shield
)

# ────────────────────────────────────────────────────────────────────
# 2. Bow / crossbow stringing
# ────────────────────────────────────────────────────────────────────

BOW_STRINGING = (
    # ── Bows (bow_string 1777) ──────────────────────────────────
    # Sym: stringing_shortbow 6678 .. stringing_magic_longbow 6689
    FletchingRecipe(841, ((50, 1), (1777, 1)), 5, 5.0, anim=6678),   # shortbow
    FletchingRecipe(839, ((48, 1), (1777, 1)), 10, 10.0, anim=6684),   # longbow
    FletchingRecipe(843, ((54, 1), (1777, 1)), 20, 16.5, anim=6679),   # oak shortbow
    FletchingRecipe(845, ((56, 1), (1777, 1)), 25, 25.0, anim=6685),   # oak longbow
    FletchingRecipe(849, ((60, 1), (1777, 1)), 35, 33.3, anim=6680),   # willow shortbow
    FletchingRecipe(847, ((58, 1), (1777, 1)), 40, 41.5, anim=6686),   # willow longbow
    FletchingRecipe(853, ((64, 1), (1777, 1)), 50, 50.0, anim=6681),   # maple shortbow
    FletchingRecipe(851, ((62, 1), (1777, 1)), 55, 58.3, anim=6687),   # maple longbow
    FletchingRecipe(857, ((68, 1), (1777, 1)), 65, 67.5, anim=6682),   # yew shortbow
    FletchingRecipe(855, ((66, 1), (1777, 1)), 70, 75.0, anim=6688),   # yew longbow
    FletchingRecipe(861, ((72, 1), (1777, 1)), 80, 83.3, anim=6683),   # magic shortbow
    FletchingRecipe(859, ((70, 1), (1777, 1)), 85, 91.5, anim=6689),   # magic longbow
    # ── Crossbows (xbow_string 9438) ────────────────────────────
    # Sym: xbows_stringing_crossbow_bronze 6671 .. _dragon 7961
    FletchingRecipe(9174, ((9454, 1), (9438, 1)), 9, 6.0, anim=6671),   # bronze crossbow
    FletchingRecipe(9176, ((9456, 1), (9438, 1)), 24, 16.0, anim=6672),   # blurite crossbow
    FletchingRecipe(9177, ((9457, 1), (9438, 1)), 39, 22.0, anim=6673),   # iron crossbow
    FletchingRecipe(9179, ((9459, 1), (9438, 1)), 46, 27.0, anim=6674),   # steel crossbow
    FletchingRecipe(9181, ((9461, 1), (9438, 1)), 54, 32.0, anim=6675),   # mithril crossbow
    FletchingRecipe(9183, ((9463, 1), (9438, 1)), 61, 41.0, anim=6676),   # adamant crossbow
    FletchingRecipe(9185, ((9465, 1), (9438, 1)), 69, 50.0, anim=6677),   # rune crossbow
    FletchingRecipe(21902, ((21921, 1), (9438, 1)), 78, 70.0, anim=7961),  # dragon crossbow
)


# ────────────────────────────────────────────────────────────────────
# 3. Crossbow assembly — stock + limbs → unstrung crossbow
# ────────────────────────────────────────────────────────────────────

XBOW_ASSEMBLY = (
    FletchingRecipe(9454, ((9440, 1), (9420, 1)), 9, 12.0),  # bronze
    FletchingRecipe(9456, ((9442, 1), (9422, 1)), 24, 32.0),  # blurite
    FletchingRecipe(9457, ((9444, 1), (9423, 1)), 39, 44.0),  # iron
    FletchingRecipe(9459, ((9446, 1), (9425, 1)), 46, 54.0),  # steel
    FletchingRecipe(9461, ((9448, 1), (9427, 1)), 54, 64.0),  # mithril
    FletchingRecipe(9463, ((9450, 1), (9429, 1)), 61, 82.0),  # adamant
    FletchingRecipe(9465, ((9452, 1), (9431, 1)), 69, 100.0),  # rune
    FletchingRecipe(21921, ((21952, 1), (21918, 1)), 78, 135.0, tool=HAMMER),  # dragon
)


# ────────────────────────────────────────────────────────────────────
# 4. Ammunition
# ────────────────────────────────────────────────────────────────────

# ── 4a. Standard arrows (type ARROW, sets=15, timed) ────────────

ARROWS = (
    FletchingRecipe(53, ((52, 1), (314, 1)), 1, 1.0, ammo_type=AmmoType.ARROW),    # headless
    FletchingRecipe(882, ((39, 1), (53, 1)), 1, 1.333, ammo_type=AmmoType.ARROW),  # bronze
    FletchingRecipe(884, ((40, 1), (53, 1)), 15, 2.5, ammo_type=AmmoType.ARROW),    # iron
    FletchingRecipe(886, ((41, 1), (53, 1)), 30, 5.0, ammo_type=AmmoType.ARROW),    # steel
    FletchingRecipe(888, ((42, 1), (53, 1)), 45, 7.5, ammo_type=AmmoType.ARROW),    # mithril
    FletchingRecipe(890, ((43, 1), (53, 1)), 60, 10.0, ammo_type=AmmoType.ARROW),    # adamant
    FletchingRecipe(4160, ((11874, 1), (53, 1)), 52, 10.0, ammo_type=AmmoType.ARROW),    # broad
    FletchingRecipe(892, ((44, 1), (53, 1)), 75, 12.5, ammo_type=AmmoType.ARROW),    # rune
    FletchingRecipe(21326, ((21350, 1), (53, 1)), 82, 13.5, ammo_type=AmmoType.ARROW),    # amethyst
    FletchingRecipe(11212, ((11237, 1), (53, 1)), 90, 15.0, ammo_type=AmmoType.ARROW),    # dragon
)

# ── 4b. Bolts — feathered (type BOLT, sets=10, instant) ─────────

BOLTS = (
    FletchingRecipe(877, ((9375, 1), (314, 1)), 9, 0.5, ammo_type=AmmoType.BOLT),   # bronze
    FletchingRecipe(9139, ((9376, 1), (314, 1)), 24, 1.0, ammo_type=AmmoType.BOLT),   # blurite
    FletchingRecipe(9140, ((9377, 1), (314, 1)), 39, 1.5, ammo_type=AmmoType.BOLT),   # iron
    FletchingRecipe(9145, ((9382, 1), (314, 1)), 43, 2.5, ammo_type=AmmoType.BOLT),   # silver
    FletchingRecipe(9141, ((9378, 1), (314, 1)), 46, 3.5, ammo_type=AmmoType.BOLT),   # steel
    FletchingRecipe(881, ((47, 1), (314, 1)), 51, 9.5, ammo_type=AmmoType.BOLT),   # barbed
    FletchingRecipe(9142, ((9379, 1), (314, 1)), 54, 5.0, ammo_type=AmmoType.BOLT),   # mithril
    FletchingRecipe(11875, ((11876, 1), (314, 1)), 55, 3.0, ammo_type=AmmoType.BOLT),   # broad
    FletchingRecipe(9143, ((9380, 1), (314, 1)), 61, 7.0, ammo_type=AmmoType.BOLT),   # adamantite
    FletchingRecipe(9144, ((9381, 1), (314, 1)), 69, 10.0, ammo_type=AmmoType.BOLT),   # runite
    FletchingRecipe(21905, ((21930, 1), (314, 1)), 84, 12.0, ammo_type=AmmoType.BOLT),   # dragon
)

# ── 4c. Tipped bolts (type TIPPED_BOLT, sets=10, instant) ───────
# tip + base bolt → tipped bolt

TIPPED_BOLTS = (
    FletchingRecipe(879, ((45, 1), (877, 1)), 11, 1.6, ammo_type=AmmoType.TIPPED_BOLT),   # opal
    FletchingRecipe(9335, ((9187, 1), (9139, 1)), 26, 2.4, ammo_type=AmmoType.TIPPED_BOLT),   # jade
    FletchingRecipe(880, ((46, 1), (9140, 1)), 41, 3.2, ammo_type=AmmoType.TIPPED_BOLT),   # pearl
    FletchingRecipe(9336, ((9188, 1), (9141, 1)), 48, 3.9, ammo_type=AmmoType.TIPPED_BOLT),   # red topaz
    FletchingRecipe(9337, ((9189, 1), (9142, 1)), 56, 4.7, ammo_type=AmmoType.TIPPED_BOLT),   # sapphire
    FletchingRecipe(9338, ((9190, 1), (9142, 1)), 58, 5.5, ammo_type=AmmoType.TIPPED_BOLT),   # emerald
    FletchingRecipe(9339, ((9191, 1), (9143, 1)), 63, 6.3, ammo_type=AmmoType.TIPPED_BOLT),   # ruby
    FletchingRecipe(9340, ((9192, 1), (9143, 1)), 65, 7.0, ammo_type=AmmoType.TIPPED_BOLT),   # diamond
    FletchingRecipe(9341, ((9193, 1), (9144, 1)), 71, 8.2, ammo_type=AmmoType.TIPPED_BOLT),   # dragonstone
    FletchingRecipe(9342, ((9194, 1), (9144, 1)), 73, 9.4, ammo_type=AmmoType.TIPPED_BOLT),   # onyx
    FletchingRecipe(21316, ((21338, 1), (11875, 1)), 76, 10.6, ammo_type=AmmoType.TIPPED_BOLT), # amethyst broad
)

# ── 4d. Dragon tipped bolts (same as 4c but base = dragon bolt) ─

DRAGON_TIPPED_BOLTS = (
    FletchingRecipe(21955, ((45, 1), (21905, 1)), 11, 1.6, ammo_type=AmmoType.TIPPED_BOLT),  # opal dragon
    FletchingRecipe(21957, ((9187, 1), (21905, 1)), 26, 1.6, ammo_type=AmmoType.TIPPED_BOLT),  # jade dragon
    FletchingRecipe(21959, ((46, 1), (21905, 1)), 41, 3.2, ammo_type=AmmoType.TIPPED_BOLT),  # pearl dragon
    FletchingRecipe(21961, ((9188, 1), (21905, 1)), 48, 3.9, ammo_type=AmmoType.TIPPED_BOLT),  # topaz dragon
    FletchingRecipe(21963, ((9189, 1), (21905, 1)), 56, 4.7, ammo_type=AmmoType.TIPPED_BOLT),  # sapphire dragon
    FletchingRecipe(21965, ((9190, 1), (21905, 1)), 58, 5.5, ammo_type=AmmoType.TIPPED_BOLT),  # emerald dragon
    FletchingRecipe(21967, ((9191, 1), (21905, 1)), 63, 6.3, ammo_type=AmmoType.TIPPED_BOLT),  # ruby dragon
    FletchingRecipe(21969, ((9192, 1), (21905, 1)), 65, 7.0, ammo_type=AmmoType.TIPPED_BOLT),  # diamond dragon
    FletchingRecipe(21971, ((9193, 1), (21905, 1)), 71, 9.4, ammo_type=AmmoType.TIPPED_BOLT),  # dragonstone dragon
    FletchingRecipe(21973, ((9194, 1), (21905, 1)), 73, 10.6, ammo_type=AmmoType.TIPPED_BOLT), # onyx dragon
)

# ── 4e. Darts (type DART, sets=10, instant) ─────────────────────

DARTS = (
    FletchingRecipe(806, ((819, 1), (314, 1)), 10, 1.8, ammo_type=AmmoType.DART),   # bronze
    FletchingRecipe(807, ((820, 1), (314, 1)), 22, 3.8, ammo_type=AmmoType.DART),   # iron
    FletchingRecipe(808, ((821, 1), (314, 1)), 37, 7.5, ammo_type=AmmoType.DART),   # steel
    FletchingRecipe(809, ((822, 1), (314, 1)), 52, 11.2, ammo_type=AmmoType.DART),   # mithril
    FletchingRecipe(810, ((823, 1), (314, 1)), 67, 15.0, ammo_type=AmmoType.DART),   # adamant
    FletchingRecipe(811, ((824, 1), (314, 1)), 81, 18.8, ammo_type=AmmoType.DART),   # rune
    FletchingRecipe(25849, ((25853, 1), (314, 1)), 90, 21.0, ammo_type=AmmoType.DART),  # amethyst
    FletchingRecipe(11230, ((11232, 1), (314, 1)), 95, 25.0, ammo_type=AmmoType.DART),  # dragon
)

# ── 4f. Javelins (type JAVELIN, sets=15, timed) ────────────────

JAVELINS = (
    FletchingRecipe(825, ((19570, 1), (19584, 1)), 3, 1.0, ammo_type=AmmoType.JAVELIN),   # bronze
    FletchingRecipe(826, ((19572, 1), (19584, 1)), 17, 2.0, ammo_type=AmmoType.JAVELIN),   # iron
    FletchingRecipe(827, ((19574, 1), (19584, 1)), 32, 5.0, ammo_type=AmmoType.JAVELIN),   # steel
    FletchingRecipe(828, ((19576, 1), (19584, 1)), 47, 8.0, ammo_type=AmmoType.JAVELIN),   # mithril
    FletchingRecipe(829, ((19578, 1), (19584, 1)), 62, 10.0, ammo_type=AmmoType.JAVELIN),   # adamant
    FletchingRecipe(830, ((19580, 1), (19584, 1)), 77, 12.4, ammo_type=AmmoType.JAVELIN),   # rune
    FletchingRecipe(21318, ((21352, 1), (19584, 1)), 84, 13.5, ammo_type=AmmoType.JAVELIN),   # amethyst
    FletchingRecipe(19484, ((19582, 1), (19584, 1)), 92, 15.0, ammo_type=AmmoType.JAVELIN),   # dragon
)

# Broad ammo obj ids — these require the "Broader fletching" slayer
# unlock. The check is in the plugin (fletching.py), not here.
BROAD_AMMO_IDS = frozenset((4160, 11875, 21316))


# ────────────────────────────────────────────────────────────────────
# 5. Bolt tip cutting — chisel + gem → bolt tips
# ────────────────────────────────────────────────────────────────────

BOLT_TIP_CUTTING = (
    FletchingRecipe(45, ((1609, 1),), 11, 1.6, 12, CHISEL, 890),  # opal
    FletchingRecipe(9187, ((1611, 1),), 26, 2.4, 12, CHISEL, 891),  # jade
    FletchingRecipe(46, ((411, 1),), 41, 4.0, 6, CHISEL, 890),  # pearl (smalloysterpearls)
    FletchingRecipe(9188, ((1613, 1),), 48, 4.0, 12, CHISEL, 892),  # red topaz
    FletchingRecipe(9189, ((1607, 1),), 56, 4.0, 12, CHISEL, 888),  # sapphire
    FletchingRecipe(9190, ((1605, 1),), 58, 5.5, 12, CHISEL, 889),  # emerald
    FletchingRecipe(9191, ((1603, 1),), 63, 6.0, 12, CHISEL, 887),  # ruby
    FletchingRecipe(9192, ((1601, 1),), 65, 7.5, 12, CHISEL, 886),  # diamond
    FletchingRecipe(9193, ((1615, 1),), 71, 8.2, 12, CHISEL, 885),  # dragonstone
    FletchingRecipe(9194, ((6573, 1),), 73, 33.6, 24, CHISEL, 2717),  # onyx
)


# ────────────────────────────────────────────────────────────────────
# 6. Celastrus bark → battlestaff
# ────────────────────────────────────────────────────────────────────

CELASTRUS_BARK  = 22935   # celastrus_wood
BATTLESTAFF     = 1391    # battlestaff
CELASTRUS = FletchingRecipe(BATTLESTAFF, ((CELASTRUS_BARK, 1),), 40, 80.0, tool=KNIFE, anim=ANIM_FLETCH)


# ────────────────────────────────────────────────────────────────────
# 7. Ogre / brutal ammunition + composite ogre bow
# ────────────────────────────────────────────────────────────────────
# Ported from OpenRune: OgreAmmunitionFletching, CompOgreBow*.java
# FletchingTables and FletchingRecipe.xpFor price the minimum yield of two.
# A single roll sets both the output and XP for the craft.

ACHEY_LOGS      = 2862    # achey_tree_logs
WOLF_BONES      = 2859    # wolf_bones
OGRE_SHAFT      = 2864    # ogre_arrow_shaft
FLIGHTED_OGRE   = 2865    # ogre_headless_arrow  (cache: "Flighted ogre arrow")
WOLFBONE_TIPS   = 2861    # wolfbone_arrowheads
OGRE_ARROW      = 2866    # ogre_arrow
UNSTRUNG_COMP   = 4825    # unstrung_zogre_bow
COMP_OGRE_BOW   = 4827    # zogre_bow

OGRE_SHAFTS = FletchingRecipe(OGRE_SHAFT, ((ACHEY_LOGS, 1),), 5, 3.2, 2, KNIFE, ANIM_FLETCH, output_max=6)
WOLFBONE_CUTTING = FletchingRecipe(WOLFBONE_TIPS, ((WOLF_BONES, 1),), 5, 5.0, 2, CHISEL, ANIM_FLETCH, output_max=6)
COMP_ASSEMBLY = FletchingRecipe(UNSTRUNG_COMP, ((ACHEY_LOGS, 1), (WOLF_BONES, 1)), 30, 45.0, anim=ANIM_FLETCH)
COMP_STRINGING = FletchingRecipe(COMP_OGRE_BOW, ((UNSTRUNG_COMP, 1), (BOW_STRING, 1)), 30, 45.0, anim=6685)

# Ogre arrow + brutal arrow recipes (timed sets of six).
# Flighted ogre arrows use 4 feathers per shaft (not 1).
OGRE_AMMO = (
    # flighted ogre arrow: ogre shaft + 4× feather
    FletchingRecipe(2865, ((2864, 1), (314, 4)), 5, 0.9, ammo_type=AmmoType.OGRE_ARROW),
    # ogre arrow: flighted + wolfbone tips
    FletchingRecipe(2866, ((2865, 1), (2861, 1)), 5, 1.0, ammo_type=AmmoType.OGRE_ARROW),
    # brutal arrows: flighted + nails
    FletchingRecipe(4773, ((2865, 1), (4819, 1)), 7, 1.4, ammo_type=AmmoType.OGRE_ARROW),    # bronze
    FletchingRecipe(4778, ((2865, 1), (4820, 1)), 18, 2.6, ammo_type=AmmoType.OGRE_ARROW),    # iron
    FletchingRecipe(4783, ((2865, 1), (1539, 1)), 33, 5.1, ammo_type=AmmoType.OGRE_ARROW),    # steel (1539 = nails)
    FletchingRecipe(4788, ((2865, 1), (4821, 1)), 38, 6.5, ammo_type=AmmoType.OGRE_ARROW),    # black
    FletchingRecipe(4793, ((2865, 1), (4822, 1)), 49, 7.5, ammo_type=AmmoType.OGRE_ARROW),    # mithril
    FletchingRecipe(4798, ((2865, 1), (4823, 1)), 62, 10.2, ammo_type=AmmoType.OGRE_ARROW),   # adamant
    FletchingRecipe(4803, ((2865, 1), (4824, 1)), 77, 12.5, ammo_type=AmmoType.OGRE_ARROW),   # rune
)

ALL_AMMO = ARROWS + BOLTS + TIPPED_BOLTS + DRAGON_TIPPED_BOLTS + DARTS + JAVELINS + OGRE_AMMO


# ────────────────────────────────────────────────────────────────────
# 8. Broad ammo — slayer reward gate
# ────────────────────────────────────────────────────────────────────
# varbit 3208 (slayer_ammo_unlocked): bit 7 of varp 1076
# (slayer_rewards_unlocks).  0 = locked, 1 = unlocked.

VARBIT_BROADER_FLETCHING = refs.varbits.slayer_ammo_unlocked
